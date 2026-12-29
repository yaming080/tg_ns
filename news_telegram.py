"""Bounded delivery of the exact approved photo and caption."""
import errno
import json
import re
import socket
import time
import urllib.error
import urllib.request

from news_event_review import caption_body
from news_sources import url_key
from news_review_cache import fingerprint
import news_world_policy as world
import news_finance_events as finance
import news_security_reports as security
import news_official_updates as updates
from news_resume import publication_time

MAX_ATTEMPTS = 3
MAX_WAIT = 60
HOLDS = 'telegram_uncertain_v1'
COOLDOWN = 'telegram_retry_after_utc'


def cooling_down(state):
    return time.time() < state.get(COOLDOWN, 0)


def _source(story):
    from news_doori_x import post_url
    value = story.get('url') or ''
    # Preserve article IDs in queries. Tracking-only variants share a key.
    return post_url(value) or url_key(value)


def delivery_keys(story, signature=''):
    # A hold is not a publication. Store only digests, never an unsent caption.
    keys = [('url', _source(story)),
            ('title', ' '.join((story.get('title') or '').casefold().split()))]
    if signature and len(signature.split('|')) >= 3:
        keys.append(('signature', signature))
    event = world.announcement(story.get('title') or '')
    if event:
        # An uncertain outcome must hold reprints even with a different URL.
        keys.append(('world', event))
    financial = finance.announcement(story.get('title') or '')
    if financial:
        keys.append(('finance', financial))
    title = story.get('title') or ''
    when = publication_time(story)
    update = updates.announcement(title, story.get('desc') or '', when.year if when else None)
    if update:
        keys.append(('update', update))
    intro = (story.get('desc') or '') if security.scope(title) == security.TESTNET else ''
    finding = security.announcement(title, intro)
    if finding:
        keys.append(('security', finding))
    keys.extend(('x', str(i)) for i in story.get('_x_ids', []))
    return {fingerprint(pair) for pair in keys if pair[1]}


def held(state, keys):
    if HOLDS not in state:
        return False
    now = time.time()
    active = {k: expiry for k, expiry in state[HOLDS].items() if expiry > now}
    state[HOLDS] = active
    return not keys.isdisjoint(active)


class DeliveryGuard:
    def __init__(self, story, keys, state, posted, channel, refresh, save, log):
        self.story, self.keys, self.state = story, keys, state
        self.posted, self.channel, self.refresh = posted, channel, refresh
        self.save, self.log = save, log
        self.uncertain = False
        self.cooldown = 0

    def defer(self, seconds):
        if seconds:
            self.cooldown = seconds
            self.state[COOLDOWN] = time.time() + seconds
            self.save()

    def retry_allowed(self):
        from news_doori_x import channel_changed
        from news_quality import freshness_reason
        from news_resume import resume_exclusion_reason
        try:
            if not self.refresh:
                return False
            latest = self.refresh()
            reason = (channel_changed(self.story, self.posted, self.channel, latest)
                      or resume_exclusion_reason(self.story) or freshness_reason(self.story))
            if latest:
                self.channel.update(latest)
        except Exception as exc:
            reason = type(exc).__name__
        if reason:
            self.log('[텔레그램 재시도 보류] ' + reason)
        return not reason

    def reconcile(self, caption):
        """A lost acknowledgement is not a rejection. Never repeat that POST."""
        source = _source(self.story)
        body = ' '.join(caption_body(caption).split())
        before = set(self.channel)
        if self.refresh:
            for delay in (2, 5):
                time.sleep(delay)
                try:
                    latest = self.refresh()
                    matched = any(
                        key not in before and source and _source(row) == source
                        and body and ' '.join(row.get('summary', '').split()) == body
                        for key, row in latest.items())
                    self.channel.update(latest)
                    if matched:
                        self.log('[텔레그램 확인] 응답 유실 후 채널의 새 출처·본문 일치')
                        return True
                except Exception as exc:
                    self.log('[텔레그램 이력 확인 실패] ' + type(exc).__name__)
        self.uncertain = True
        self.state.setdefault(HOLDS, {}).update(dict.fromkeys(self.keys, int(time.time()) + 7 * 86400))
        self.save()
        self.log('[텔레그램 결과 불명] 중복 방지를 위해 동일 기사 자동 재전송 보류')
        return False


def _seconds(value):
    digits = str(value).strip()
    return int(digits) if re.fullmatch(r'[0-9]{1,9}', digits) else 0


def _attempt(request):
    """Classify Bot API refusals separately from transport errors after upload."""
    status = wait = 0
    try:
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                raw = response.read()
        except urllib.error.HTTPError as exc:
            status = exc.code
            wait = _seconds(exc.headers.get('Retry-After')) if exc.headers else 0
            with exc:
                raw = exc.read(65536)
        try:
            result = json.loads(raw)
        except (ValueError, TypeError):
            result = None
        if isinstance(result, dict):
            if not status and result.get('ok') is True:
                return 'sent', 0, 'ok'
            if result.get('ok') is False:
                code = _seconds(result.get('error_code')) or status
                params = result.get('parameters')
                if isinstance(params, dict):
                    wait = max(wait, _seconds(params.get('retry_after')))
                retry = code == 429 or 500 <= code < 600
                return ('retry' if retry else 'stop'), wait, f'API {code}'
        if status == 429:
            return 'retry', wait, 'HTTP 429'
        if 400 <= status < 500 and status != 408:
            return 'stop', 0, f'HTTP {status}'
        return 'unknown', 0, f'HTTP {status}' if status else 'invalid response'
    except Exception as exc:
        reason = exc.reason if isinstance(exc, urllib.error.URLError) else exc
        safe = isinstance(reason, (socket.gaierror, ConnectionRefusedError)) or (
            isinstance(reason, OSError) and reason.errno in (errno.ENETUNREACH, errno.EHOSTUNREACH))
        return ('retry' if safe else 'unknown'), 0, type(reason).__name__


def deliver(request, caption, logger, guard):
    waited = 0
    for attempt in range(1, MAX_ATTEMPTS + 1):
        outcome, wait, reason = _attempt(request)
        if outcome == 'sent':
            if attempt > 1:
                logger(f'[텔레그램 재시도 성공] {attempt}차')
            return True
        logger(f'[이미지전송실패] {attempt}차 {reason}')
        if outcome == 'unknown':
            return guard.reconcile(caption) if guard else False
        if outcome != 'retry' or not guard:
            return False
        delay = max(wait, 2 ** attempt)
        if attempt == MAX_ATTEMPTS or waited + delay > MAX_WAIT:
            guard.defer(wait or (delay if reason.endswith(' 429') else 0))
            logger('[텔레그램 재시도 종료] 횟수 또는 대기 한도')
            return False
        logger(f'[텔레그램 재시도] {delay}초 후 채널 재확인')
        time.sleep(delay)
        waited += delay
        if not guard.retry_allowed():
            return False
    return False
