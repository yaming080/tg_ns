import ast
from contextlib import redirect_stdout
from datetime import datetime, timezone
from io import BytesIO, StringIO
import json
import os
from pathlib import Path
import socket
import unittest
from unittest.mock import Mock, patch
from urllib.error import HTTPError, URLError

import news_doori_x as channel
import news_images as images
import news_telegram as tg


URL = 'https://example.org/article'
CAPTION = '#기관 이 A &amp; B와 협력함\n\n🌐 <a href="https://example.org/article">출처</a>'
PICTURE = images.ReviewedImage('https://example.org/report.jpg', b'approved-image', 'image/jpeg', 640, 360, 'ok')
PRIOR = {'channel/1': {'title': 'Earlier', 'url': 'https://example.org/earlier'}}
SENT = {**PRIOR, 'channel/2': {'url': URL+'?utm_medium=tg', 'summary': '#기관 이 A & B와 협력함'}}


def item():
    return dict(title='Article', url=URL, pub=datetime.now(timezone.utc).isoformat())


def error(code, wait=None, raw=None, headers=None):
    data = dict(ok=False, error_code=code, description='not-for-logs')
    if wait is not None:
        data['parameters'] = {'retry_after': wait}
    return HTTPError('https://api.telegram.org/not-for-logs', code, 'not-for-logs', headers or {},
                     BytesIO(raw if raw is not None else json.dumps(data).encode()))


def success():
    return BytesIO(b'{"ok":true,"result":{"message_id":5}}')


class DeliveryTests(unittest.TestCase):
    def setUp(self):
        self.state = {'posted': {}}
        self.log, self.save = Mock(), Mock()
        self.refresh = Mock(return_value=dict(PRIOR))
        self.keys = tg.delivery_keys(item(), 'one|two|three')
        self.guard = tg.DeliveryGuard(item(), self.keys, self.state, self.state['posted'],
                                      dict(PRIOR), self.refresh, self.save, self.log)

    def send(self, *outcomes):
        with patch('urllib.request.urlopen', side_effect=outcomes) as http, \
                patch.object(tg.time, 'sleep') as sleep:
            self.http, self.sleep = http, sleep
            result = images.send_reviewed_photo('not-for-logs', 'channel', PICTURE, CAPTION, self.log, self.guard)
        self.assertNotIn('not-for-logs', str(self.log.call_args_list))
        return result

    def test_rate_limit_and_api_error_repeat_identical_approved_payload(self):
        self.assertTrue(self.send(error(429, 7), error(503), success()))
        self.assertEqual([c.args[0] for c in self.sleep.call_args_list], [7, 4])
        self.assertEqual(self.refresh.call_count, 2)
        self.assertEqual(self.http.call_count, 3)
        payloads = {c.args[0].data for c in self.http.call_args_list}
        self.assertEqual(len(payloads), 1)
        payload = payloads.pop()
        self.assertIn(PICTURE.data, payload)
        self.assertIn(CAPTION.encode(), payload)
        self.assertNotIn(tg.HOLDS, self.state)

    def test_connection_failure_before_upload_and_http_header(self):
        self.assertTrue(self.send(URLError(socket.gaierror('not-for-logs')),
                                  error(429, raw=b'limited', headers={'Retry-After': '8'}), success()))
        self.assertEqual([c.args[0] for c in self.sleep.call_args_list], [2, 8])

    def test_rejection_without_http_exception(self):
        self.assertTrue(self.send(BytesIO(b'{"ok":false,"error_code":500}'), success()))
        self.assertEqual(self.http.call_count, 2)

    def test_budget_is_bounded_and_long_server_wait_is_not_shortened(self):
        self.assertFalse(self.send(*[error(503) for _ in range(4)]))
        self.assertEqual(self.http.call_count, 3)
        self.assertFalse(self.send(error(429, 90)))
        self.assertEqual(self.guard.cooldown, 90)
        self.assertTrue(tg.cooling_down(self.state))
        with patch.object(tg.time, 'time', return_value=tg.time.time() + 91):
            self.assertFalse(tg.cooling_down(self.state))
        self.sleep.assert_not_called()
        self.assertNotIn(tg.HOLDS, self.state)

    def test_permanent_or_permission_errors_are_not_replayed(self):
        for code in (400, 401, 403, 413):
            self.assertFalse(self.send(error(code)))
            self.assertEqual(self.http.call_count, 1)
            self.sleep.assert_not_called()
        self.refresh.assert_not_called()
        self.assertNotIn(tg.HOLDS, self.state)

    def test_recheck_new_posts_edits_unavailable_history_and_team_duplicates(self):
        for latest in (SENT, {}, ValueError('not-for-logs'),
                       {'channel/1': dict(PRIOR['channel/1'], title='edited')},
                       {**PRIOR, 'channel/2': {'url': 'https://example.net/translated'}}):
            self.setUp()
            self.refresh.side_effect = [latest]
            self.assertFalse(self.send(error(429, 1)))
            self.assertEqual(self.http.call_count, 1)
            self.assertNotIn(tg.HOLDS, self.state)

    def test_different_article_ids_do_not_share_an_uncertain_url(self):
        keys = tg.delivery_keys({'url': URL + '?id=123'})
        self.assertTrue(keys.isdisjoint(tg.delivery_keys({'url': URL + '?id=456'})))

    def test_same_text_at_different_article_id_is_not_a_confirmation(self):
        self.guard.story['url'] = URL + '?id=123'
        self.refresh.return_value = {'channel/2': dict(SENT['channel/2'], url=URL+'?id=456')}
        self.assertFalse(self.send(TimeoutError()))
        self.assertTrue(self.guard.uncertain)
        self.assertEqual(self.http.call_count, 1)

    def test_lost_acknowledgement_found_by_url_and_full_body(self):
        self.refresh.side_effect = [dict(PRIOR), SENT]
        self.assertTrue(self.send(TimeoutError('not-for-logs')))
        self.assertEqual(self.http.call_count, 1)
        self.assertNotIn(tg.HOLDS, self.state)

    def test_ambiguous_response_does_not_repeat_or_falsely_claim_delivery(self):
        for result in (URLError(TimeoutError()), ConnectionResetError(), error(502, raw=b'gateway'),
                       BytesIO(b'not-for-logs'), BytesIO(b'{}')):
            self.setUp()
            self.refresh.side_effect = [ValueError('not-for-logs'),
                                        {'channel/2': {'url': URL, 'summary': 'Different team post'}}]
            self.assertFalse(self.send(result))
            self.assertEqual(self.http.call_count, 1)
            self.save.assert_called_once()
            self.assertEqual(self.state['posted'], {})
            restored = json.loads(json.dumps(self.state))
            self.assertNotIn(URL, str(restored))
            self.assertTrue(tg.held(restored, tg.delivery_keys(dict(item(), title='Changed', url=URL+'?utm_source=tg'))))
            self.assertTrue(tg.held(restored, tg.delivery_keys({'title': 'Other'}, 'one|two|three')))
            self.assertFalse(tg.held(restored, tg.delivery_keys({'title': 'Other'})))
            with patch.object(tg.time, 'time', return_value=tg.time.time() + 8 * 86400):
                self.assertFalse(tg.held(restored, self.keys))

    def test_live_loop_charges_one_review_and_records_one_confirmed_send_or_hold(self):
        path = Path(__file__).resolve().parents[1] / 'doorinews_bot.py'
        main = [n for n in ast.parse(path.read_text(encoding='utf8')).body
                if isinstance(n, ast.FunctionDef) and n.name == 'main'][-1]
        for responses, confirmed in (([error(429, 3), success()], True), ([TimeoutError()], False)):
            state = {'posted': {}}
            prepare = Mock(return_value=dict(status='ready', caption=CAPTION, image=PICTURE))
            update = Mock()
            ns = dict(log=Mock(), STATE_FILE='', load_state=lambda _: state, save_state=Mock(),
                      prune_posted_older_than=lambda p, days: p, FEEDS=[], collect_new_sources=lambda *_: [item()],
                      http_get=None, PORTFOLIO_COINS=[], ECON_KEYWORDS=[], KOREAN_KEYWORDS=[], matches_keywords=lambda *_: True,
                      normalize_for_duplicate=str, build_story_signature=lambda _: '', build_canonical_topic_key=lambda _: '',
                      is_canonical_duplicate=lambda *_: False, is_duplicate=lambda *_: False,
                      is_semantically_duplicate=lambda *_: False, INITIAL_RUN=False, POST_ENABLED=True,
                      prepare_publication=prepare, build_message=None, openai_client=None, OPENAI_MODEL='mock',
                      TELEGRAM_BOT_TOKEN='mock', TELEGRAM_CHANNEL_ID='mock', send_reviewed_photo=images.send_reviewed_photo,
                      update_posted=update, remember_context=Mock(), time=Mock())
            exec(compile(ast.Module(body=[main], type_ignores=[]), str(path), 'exec'), ns)
            with patch.dict(os.environ, {'DOORI_X_HISTORY': 'true', 'DOORI_X_ENABLED': 'false'}), \
                    patch.object(channel, 'channel_history', side_effect=lambda: dict(PRIOR)), \
                    patch('urllib.request.urlopen', side_effect=responses) as http, \
                    patch('news_review_cache.record_publication') as record, \
                    patch.object(tg.time, 'sleep'), redirect_stdout(StringIO()):
                ns['main']()
                if not confirmed:
                    ns['main']()
                self.assertEqual(http.call_count, len(responses))
                prepare.assert_called_once()
                self.assertEqual(record.call_count, int(confirmed))
                self.assertEqual(update.call_count, int(confirmed))
                self.assertEqual(tg.HOLDS in state, not confirmed)
