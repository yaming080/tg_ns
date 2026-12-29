"""New publisher feeds: first successful fetch is a silent baseline."""
from datetime import datetime, timezone, timedelta
from email.utils import parsedate_to_datetime
from html import unescape
import re
from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode
import xml.etree.ElementTree as ET

import news_domestic_press as press
import news_korea_economy as korea
import news_dec26_scope as institution
import news_policy_events as events

# Only dated, genuinely new articles can enter the shared review queue.
ADDED_FEEDS = (
    ('디크립트', 'https://decrypt.co/feed'),
    ('크립토슬레이트', 'https://cryptoslate.com/feed/'),
    ('비트코인매거진', 'https://bitcoinmagazine.com/feed'),
)
# Tested RSS configuration is separate from public-channel activation.
# CryptoSlate's personal reading feed is paused for redistribution.
PAUSED_FEEDS = frozenset({'https://cryptoslate.com/feed/'})
ACTIVE_ADDITIONS = tuple(feed for feed in ADDED_FEEDS if feed[1] not in PAUSED_FEEDS)
DOMESTIC_URLS = frozenset(url for _, url in press.FEEDS)
ADDED_URLS = frozenset(url for _, url in ADDED_FEEDS) | DOMESTIC_URLS
STARTUP_HOURS = 24
STARTUP_FRESHNESS = timedelta(hours=2)


def domestic_economy(title):
    return (bool(korea.scope(title)) or institution.scope(title) == institution.BOND
            or events.digital.domestic(title)
            or events.scope(title) == events.GUARANTEE
            or (events.scope(title) == events.verified.MONEY
                and events.verified.has(events.verified.BANKS['한국은행'], title)))


def _press_candidate(title):
    # All-section domestic feeds still admit only explicitly selected topics.
    return domestic_economy(title) or bool(events.world.scope(title) or events.finance.scope(title)
                                           or events.security.scope(title) or events.updates.scope(title))


def rollout_candidates(stories, feed_url, state, now):
    if feed_url not in ADDED_URLS or not stories:
        return stories
    activated = timestamp(state['source_baselines'][feed_url]['activated_at'])
    ramp_end = activated + timedelta(hours=STARTUP_HOURS)
    host = urlsplit(feed_url).hostname
    result = []
    for story in stories:
        if feed_url in DOMESTIC_URLS and (not _press_candidate(story['title']) or
                                         now - timestamp(story['pub']) > STARTUP_FRESHNESS):
            continue
        parsed = urlsplit(story['url'])
        if parsed.hostname not in (host, 'www.' + host):
            continue
        if re.search(r'/(?:videos?|podcasts?|press-releases?|sponsored|promoted|price-prediction|reviews?|guides?|learn|education|opinion|sponsor|partner-content)(?:/|$)', parsed.path, re.I):
            continue
        if story.get('_non_news') or re.search(r'\b(?:sponsored|price prediction|price analysis|technical analysis|price watch|presale|giveaway|press release)\b', story['title'], re.I):
            continue
        pub = timestamp(story['pub'])
        # Expiry is tied to publication, so old first-day candidates never
        # reappear en masse when the 24-hour launch window ends.
        ramp = pub <= ramp_end
        if ramp and (now > ramp_end or now - pub > STARTUP_FRESHNESS):
            continue
        result.append(dict(story, _new_publisher=host, _feed_cutoff=activated.isoformat(), _feed_ramp=ramp))
    return result


def new_source_reason(story):
    """Don't let an edited timestamp revive a pre-activation page."""
    if not story.get('_new_publisher'):
        return ''
    if story.get('_source_kind') in ('title_only', 'rss_description'):
        return '신규 매체 원문 미확보'
    value = story.get('page_published_at')
    if story['_new_publisher'] in press.HOSTS:
        if not _press_candidate(story.get('title', '')):
            return '국내 매체 허용 주제 밖'
        if story.get('article_text') and not value:
            return '국내 매체 기사 원발행 시각 미확인'
    if value:
        pub = timestamp(story.get('pub') or '')
        page_time = timestamp(value)
        if not page_time and story['_new_publisher'] == 'decrypt.co' and pub:
            # Decrypt's og timestamp can omit Z. Only reconcile an exact RSS UTC match.
            if value == pub.astimezone(timezone.utc).strftime('%Y-%m-%dT%H:%M:%S'):
                page_time = pub
        cutoff = timestamp(story.get('_feed_cutoff') or '')
        if (story['_new_publisher'] in press.HOSTS and page_time and pub
                and abs(page_time - pub) > timedelta(hours=2)):
            return '국내 매체 기사 발행 시각 불일치'
        if not cutoff or not page_time or page_time <= cutoff:
            return '신규 매체 기존 기사 또는 원문 날짜 불명확'
    return ''


def order_candidates(items):
    # Preserve stable source order, then consider recent additions.
    stable = [s for s in items if not s.get('_feed_ramp')]
    ramp = sorted((s for s in items if s.get('_feed_ramp')), key=lambda s: timestamp(s['pub']), reverse=True)
    return stable + ramp


NEW_FEEDS = (
    ('뉴시스 금융', 'https://www.newsis.com/RSS/bank.xml'),
    ('뉴시스 경제', 'https://www.newsis.com/RSS/economy.xml'),
    ('더블록', 'https://www.theblock.co/rss.xml'),
    ('크립토브리핑', 'https://cryptobriefing.com/feed/'),
    ('코인게이프', 'https://coingape.com/feed/'),
    ('블루밍비트', 'https://bloomingbit.io/rss.xml'),
    ('타임스테이블로이드', 'https://timestabloid.com/feed/'),
    ('비트코인닷컴', 'https://news.bitcoin.com/feed/'),
    ('블록체인리포터', 'https://blockchainreporter.net/feed/'),
    ('이투데이', 'https://rss.etoday.co.kr/eto/etoday_news_all.xml'),
    ('한국경제 경제', 'https://www.hankyung.com/feed/economy'),
) + ACTIVE_ADDITIONS + press.FEEDS


def timestamp(value):
    try:
        try:
            dt = parsedate_to_datetime(value)
        except (TypeError, ValueError):
            dt = datetime.fromisoformat(value.replace('Z', '+00:00'))
        return dt.astimezone(timezone.utc) if dt.tzinfo else None
    except (ValueError, TypeError, AttributeError, OverflowError):
        return None


def url_key(value):
    parts = urlsplit(value.strip())
    if parts.scheme not in ('https', 'http') or not parts.netloc:
        return ''
    query = [(k, v) for k, v in parse_qsl(parts.query) if not k.lower().startswith('utm_')]
    return urlunsplit((parts.scheme.lower(), parts.netloc.lower(), parts.path.rstrip('/'), urlencode(query), ''))


def parse_feed(text):
    root = ET.fromstring(text)
    if root.tag != 'rss':
        raise ValueError('RSS 형식 아님')
    stories = []
    # Read the whole feed, not only the six newest items. Otherwise older
    # entries could rotate into the next response and look like new stories.
    for item in root.findall('./channel/item'):
        title = unescape((item.findtext('title') or '').strip())
        link = (item.findtext('link') or '').strip()
        if not title or not url_key(link):
            continue
        desc = re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', unescape(item.findtext('description') or ''))).strip()
        image = ''
        for child in item:
            if child.tag.endswith(('}content', '}thumbnail')) or (child.tag == 'enclosure' and child.attrib.get('type', '').startswith('image/')):
                candidate = child.attrib.get('url', '')
                if candidate.startswith(('https://', 'http://')):
                    image = candidate
                    break
        stories.append({'title': title, 'url': link, 'desc': desc,
                        'pub': (item.findtext('pubDate') or '').strip(), 'image_url': image})
        if any(re.fullmatch(r'press releases?|sponsored(?: content)?|advertorial|paid post|price watch|technical analysis|partner content|opinion|videos?|podcasts?', (c.text or '').strip(), re.I)
               for c in item.findall('category')):
            stories[-1]['_non_news'] = True
    return stories


def after_baseline(state, feed_url, stories, now=None):
    """Return only dated stories published after this source was activated.

    Empty/error responses never initialize a source. Baseline URLs persist
    separately from the rolling posted history, so edited dates cannot revive
    old baseline articles. This state is not a record of Telegram sends.
    """
    now = now or datetime.now(timezone.utc)
    if now.tzinfo is None:
        raise ValueError('timezone required')
    sources = state.setdefault('source_baselines', {})
    if not isinstance(sources, dict):
        raise ValueError('출처 기준 이력 손상')
    record = sources.get(feed_url)
    if record is None:
        if stories:
            sources[feed_url] = {'activated_at': now.isoformat(),
                                 'baseline_urls': sorted({url_key(s['url']) for s in stories})}
        return []
    if not isinstance(record, dict) or not isinstance(record.get('baseline_urls'), list):
        raise ValueError('출처 기준 이력 손상')
    cutoff = timestamp(record.get('activated_at'))
    if cutoff is None:
        raise ValueError('출처 시작 시각 손상')
    baseline = set(record['baseline_urls'])
    eligible = []
    seen = set()
    for story in stories:
        key = url_key(story['url'])
        published = timestamp(story.get('pub'))
        if key in baseline or key in seen or not published or not cutoff < published <= now:
            continue
        seen.add(key)
        eligible.append(story)
    return eligible


def collect_new_sources(state, fetch, save, log=print, now=None):
    collected = []
    for name, feed_url in NEW_FEEDS:
        try:
            try:
                if feed_url == press.KBS:
                    stories = press.kbs_articles(fetch, now or datetime.now(timezone.utc))
                else:
                    stories = parse_feed(fetch(feed_url))
                if feed_url in DOMESTIC_URLS:
                    stories = press.trusted_rows(stories, urlsplit(feed_url).hostname, timestamp)
            except Exception:
                if feed_url != 'https://coingape.com/feed/':
                    raise
                # Publisher's alternate RSS endpoint; same baseline, no proxy.
                stories = parse_feed(fetch('https://coingape.com/?feed=rss2'))
                log('코인게이프: 대체 공식 RSS 응답 사용')
        except Exception as exc:
            log(f'{name}: 수집 실패, 발송 없음 ({type(exc).__name__}, HTTP={getattr(exc, "code", "unknown")})')
            continue
        if not stories:
            if feed_url == 'https://cryptobriefing.com/feed/':
                log('::warning::크립토브리핑 RSS 기사 0건. News API 전환으로 자동 수집 보류. 다른 매체 계속')
            else:
                log(f'::warning::{name} RSS 기사 0건. 기존 수집 기준 유지')
            continue
        initialized = feed_url in state.get('source_baselines', {})
        observed = now or datetime.now(timezone.utc)
        # An all-sections index can contain hundreds of unrelated stories.
        # Initialize even on a quiet day, retaining only relevant URLs.
        if feed_url in DOMESTIC_URLS and not initialized:
            state.setdefault('source_baselines', {})[feed_url] = {
                'activated_at': observed.isoformat(),
                'baseline_urls': sorted({url_key(s['url']) for s in stories if _press_candidate(s['title'])})}
        candidates = after_baseline(state, feed_url, stories, observed)
        candidates = rollout_candidates(candidates, feed_url, state, observed)
        # Persist the cutoff before a candidate can enter the sending pipeline.
        # Storage/validation errors propagate and stop the run.
        save(state)
        log(f'{name}: {len(stories)}개 확인 / ' +
            (f'새 기사 {len(candidates)}개 심사' if initialized else '최초 기준 저장, 발송 없음'))
        collected.extend(candidates)
    return order_candidates(collected)
