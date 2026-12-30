"""Offline feed-to-caption checks. No network, paid review or sending."""
from contextlib import redirect_stdout
from datetime import datetime, timedelta, timezone
from io import StringIO
import re
from unittest import TestCase
from unittest.mock import Mock, patch
from urllib.error import HTTPError, URLError

import doorinews_editor as editor
import news_financial_disclosures as kinds
import news_policy_events as events
import news_quality as quality
from news_source_cleanup import fetch_source_page
from news_telegram import delivery_keys
from news_publication import prepare_publication


FX = ('美 달러, 올해 6.1% 상승…연준 긴축에 강세 지속 전망',
      '연준의 정책에 관련된 여러 해석이 나왔다. 블룸버그 달러 현물지수는 올해 6.1% 상승했다. '
      '연준의 추가 금리 인상 가능성과 RSI를 언급하는 분석도 있다.',
      '블룸버그 달러 현물지수가 올해 들어 6.1% 상승함')
PATENT = ('Ethereum cited in Mastercard blockchain patent',
          'A blockchain patent granted to Mastercard cites Ethereum as an example for confidential smart contracts.',
          '마스터카드의 블록체인 특허가 기밀 스마트 계약의 예시로 이더리움을 언급함')
RULE = ('Brazil imposes 48-hour hold on crypto transfers to foreign wallets',
        'Brazil’s central bank issued a new rule effective March 5. Providers must hold crypto transfers '
        'over $12,000 to foreign platforms and self-custody wallets for 48 hours.',
        '브라질 중앙은행이 3월 5일부터 해외 사업자와 개인 지갑으로 보내는 1만2000달러 초과 암호화폐 이체에 48시간 대기 규정을 적용함')


def article(case):
    stamp = datetime.now(timezone.utc).isoformat()
    return dict(title=case[0], article_text=case[1], url='https://example.org/articles/a',
                pub=stamp, page_published_at=stamp, desc='')


def caption(story, text):
    with patch.object(editor, '_rewrite_summary', return_value=text), redirect_stdout(StringIO()):
        return editor.build_message(story)


class FinancialDisclosures(TestCase):
    def setUp(self):
        start = patch.object(kinds, 'ENABLED_AT', datetime.now(timezone.utc) - timedelta(minutes=10))
        start.start()
        self.addCleanup(start.stop)

    def test_body_and_photo_policy_apply_beyond_sample_titles(self):
        for case, kind in ((FX, kinds.FX), (PATENT, kinds.PATENT), (RULE, kinds.HOLD)):
            with self.subTest(kind=kind):
                item = article(case)
                feed = {k: v for k, v in item.items() if k != 'article_text'}
                with redirect_stdout(StringIO()):
                    self.assertTrue(editor.matches_keywords(feed, [], [], []))
                self.assertEqual(quality.primary_policy_event(item), kind)
                self.assertIn(kinds.NOTES[kind], events.guidance(case[0]))
                self.assertFalse(editor._is_hard_blocked(item)[0])
                self.assertTrue(quality.limited_rollout(item))
                self.assertTrue(quality.policy_event_intake_reason(dict(item, _source_kind='rss_description')))
                self.assertTrue(quality.policy_event_intake_reason(dict(item, article_text='관련 없는 단락')))
                old = (kinds.ENABLED_AT-timedelta(seconds=2)).isoformat()
                for key in ('pub', 'page_published_at'):
                    self.assertTrue(quality.policy_event_intake_reason(dict(item, **{key:old})))
                result = caption(item, case[2])
                self.assertTrue(result, item.get('_preparation_reason'))
                self.assertTrue(quality.valid_caption(result))
                self.assertTrue(delivery_keys(item))
                review = prepare_publication(item, lambda _: result, None, 'offline',
                                             selector=lambda *args: (None, []))
                self.assertEqual(review['status'], 'held')
                self.assertIn('이미지', review['reason'])
                self.assertTrue(result.endswith(' '.join(editor.FIXED_FOOTER_TAGS)))
                self.assertIn(len(re.findall(r'#\w+', result.partition('🌐')[0])), range(3, 7))
                self.assertFalse(quality.publication_scope_reason(item, result))
                self.assertTrue(quality.publication_scope_reason(item, result + ' #SOL'))
                self.assertTrue(editor._is_hard_blocked(dict(item, source='블록미디어'))[0])
                self.assertTrue(editor._is_hard_blocked(dict(item, title='Solana '+case[0]))[0])

    def test_reject_expanded_claims_or_changed_conditions(self):
        for case, old, new in (
            (FX, '6.1%', '6.2%'), (FX, '상승', '하락'), (FX, '상승함', '상승할 전망'),
            (FX, '달러 현물지수', '달러인덱스'), (FX, '상승함', '상승해 연말 최고치 확정'),
            (PATENT, '이더리움', '스텔라'), (PATENT, '마스터카드', '비자'),
            (PATENT, '언급함', '언급하며 결제망 도입을 예고함'),
            (RULE, '48시간', '72시간'), (RULE, '초과', '이상'), (RULE, '3월 5일', '4월 5일'),
            (RULE, '1만2000', '2만'), (RULE, '와 개인 지갑', ''), (RULE, '브라질', '일본'),
        ):
            with self.subTest(new=new):
                self.assertFalse(caption(article(case), case[2].replace(old, new)))

    def test_no_daily_moves_or_unverified_patents(self):
        for title in ('연준 발언에 美 달러 오늘 5% 상승', '연준 긴축에 美 달러 올해 5% 상승할 전망',
                      '연준, 달러 현물지수 올해 5% 상승 전망',
                      '금리 하락에 달러 지수 주간 5% 하락', 'Visa rumored to use Ripple',
                      'Crypto transfer delayed 24 hours by whale', '사토시 비트코인 보유량 집계 차이'):
            self.assertFalse(kinds.scope(title))
        for case, body in ((PATENT, 'A national bank cited Ripple in a granted blockchain patent for smart contracts.'),
                           (RULE, RULE[1].replace('48 hours', '7 hours')), (FX, FX[1].replace('6.1%', '5%'))):
            self.assertTrue(quality.policy_event_intake_reason(dict(article(case), article_text=body)))

    def test_cross_source_same_announcement_only(self):
        for case in (FX, RULE):
            item = article(case)
            post = {'before':dict(title=case[2], summary=case[2], ts=item['pub'])}
            self.assertTrue(events.repeated_announcement(item, {}, post, case[2]))
            self.assertFalse(events.repeated_announcement(dict(item, title=case[0]+' 변경'), {}, post, case[2]))
        item = article(('Sberbank issues ruble stablecoin on Ethereum', '', ''))
        post = {'before':dict(title='스베르방크, 이더리움에서 루블화 스테이블코인 발행', ts=item['pub'])}
        self.assertTrue(events.repeated_announcement(item, {}, post))
        self.assertFalse(events.repeated_announcement(dict(item, title=item['title']+' redemption plans'), {}, post))

    def test_unrelated_background_and_later_stages(self):
        case = ('Ripple mentioned in Visa and Stanford blockchain patent',
                'A patent granted to Visa and Stanford names Ripple as an example '
                'for private smart contracts. Additional disclosures concern other companies.',
                '비자와 스탠퍼드대의 특허가 기밀 스마트 계약의 예시로 리플을 언급함')
        item = article(case)
        prior = {'team':dict(title='#비자 와 #스탠퍼드 의 #특허 에 기밀 스마트 계약 사례로 #리플 언급',
                             ts=item['pub'])}
        self.assertTrue(events.repeated_announcement(item, {}, prior, case[2]))
        for suffix in (' 특허 출원', ' 특허 등록', ' 제휴', ' 추가 공시'):
            self.assertFalse(events.repeated_announcement(dict(item, title=item['title']+suffix),
                                                          {}, prior, case[2]))
        self.assertFalse(caption(item, case[2].replace('리플', '스텔라')))
        self.assertFalse(caption(item, case[2]+' 비트코인 매수 추천'))
        self.assertFalse(quality.policy_event_intake_reason(
            dict(article(RULE), title='브라질, 3월 5일부터 해외 암호화폐 이체 제동')))
        self.assertTrue(quality.policy_event_intake_reason(
            dict(article(RULE), title='일본, 3월 5일부터 해외 암호화폐 이체 제동')))
        self.assertTrue(quality.policy_event_intake_reason(
            dict(article(FX), article_text=FX[1].replace('6.1% 상승했다', '6.1% 상승 전망'))))

    def test_transient_origin_failure_only(self):
        item = article(PATENT)
        sleep = Mock()
        fetch = Mock(side_effect=[URLError(TimeoutError()), 'actual article'])
        self.assertEqual(fetch_source_page(item['url'], item, fetch, sleep), 'actual article')
        self.assertEqual(fetch.call_count, 2)
        sleep.assert_called_once_with(1)
        for status, after, limit in ((403, '1', 1), (429, '1', 1), (503, '180', 1), (502, '2', 2)):
            fetch = Mock(side_effect=HTTPError(item['url'], status, '', {'Retry-After':after}, None))
            self.assertFalse(fetch_source_page(item['url'], item, fetch, Mock()))
            self.assertEqual(fetch.call_count, limit)
            self.assertEqual(item['_source_fetch_error'], f'HTTPError {status}')
