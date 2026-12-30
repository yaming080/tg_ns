"""Only synthetic sources and summaries. No live sends or real-time article fixtures."""
from contextlib import redirect_stdout
from datetime import datetime, timedelta, timezone
from io import StringIO
import re
from unittest import TestCase
from unittest.mock import patch

import doorinews_editor as editor
import news_exchange_oversight as oversight
import news_policy_events as events
import news_quality as quality
from news_confirmed_events import FRAUD
from news_publication import prepare_publication


TAX = (
    'EU, 거래소 이용자 납세정보 수집 의무화…미제출시 출금 제한 가능성',
    'EU의 DAC8에 따라 암호화폐 거래소는 고객의 세법상 거주지 정보를 수집해야 한다. '
    '최초 요청 후 최소 60일이 지나고 두 차례 추가 안내에도 정보를 제출하지 않으면 거래가 제한된다.',
    '유럽연합의 DAC8에 따라 암호화폐 거래소는 고객의 세법상 거주지 정보를 수집해야 함\n\n'
    '최초 요청 후 최소 60일이 지나고 두 차례 추가 안내에도 정보를 제출하지 않으면 거래가 제한될 수 있음')
PACT = (
    'Vietnam signs inter-agency agreement on crypto oversight with three regulators',
    'Three Vietnamese government agencies signed an agreement on oversight of licensed crypto trading. '
    'The deadline affects exchange operators. On another matter, SBI Holdings met an investment firm.',
    '베트남 정부기관들이 가상자산 거래 감독에 관한 협약을 체결함')
MERGER = (
    'KFTC blocks Naver Financial takeover of Upbit operator Dunamu',
    'The Korea Fair Trade Commission prohibited Naver Financial from acquiring Dunamu. '
    'Several markets fell inside the safe harbor based on their combined shares.',
    '공정거래위원회가 네이버파이낸셜과 업비트 운영사 두나무의 기업결합을 불허함')
REPORT = (
    'India crypto finance panel backs 18+ floor and annual audits',
    'India’s Finance Committee presented its report on crypto services on 29 December. '
    'Keep blockchain education distinct from investment promotion. The committee recommends no accounts '
    'for anyone under 18. Conduct a cyber-security audit every year. The report addresses losses.',
    '인도 의회 재정위원회가 가상자산 거래소의 18세 미만 계정 개설 제한과 매년 보안 감사를 권고함')
ALERT = (
    'Kaspersky warns of a fake Android VPN app targeting crypto wallets',
    'Kaspersky discovered a malicious Android VPN app that can steal cryptocurrency wallet information.',
    '카스퍼스키가 안드로이드용 가짜 VPN 앱으로 암호화폐 지갑 정보가 탈취될 위험을 경고함')
CASES = ((TAX, oversight.TAX), (PACT, oversight.PACT), (MERGER, oversight.ORDER),
         (REPORT, oversight.REPORT), (ALERT, FRAUD))


def make(case):
    stamp = datetime.now(timezone.utc).isoformat()
    return dict(title=case[0], article_text=case[1], pub=stamp, page_published_at=stamp,
                _source_kind='article_body', url='https://example.org/news', desc='')


def formatted(story, summary):
    with patch.object(editor, '_rewrite_summary', return_value=summary), redirect_stdout(StringIO()):
        return editor.build_message(story)


class ExchangeOversightTests(TestCase):
    def setUp(self):
        start = patch.object(oversight, 'ENABLED_AT', datetime.now(timezone.utc) - timedelta(minutes=10))
        start.start()
        self.addCleanup(start.stop)

    def test_fresh_article_to_caption_and_duplicate_guards(self):
        for case, kind in CASES:
            with self.subTest(kind=kind):
                row = make(case)
                feed = {k:row[k] for k in ('title', 'url', 'pub', 'desc')}
                self.assertEqual(quality.primary_policy_event(feed), kind)
                with redirect_stdout(StringIO()):
                    self.assertTrue(editor.matches_keywords(feed, [], [], []))
                self.assertEqual(editor._is_hard_blocked(row), (False, ''))
                self.assertTrue(quality.limited_rollout(row))
                self.assertTrue(quality.policy_event_intake_reason(dict(row, _source_kind='rss_description')))
                self.assertTrue(quality.policy_event_intake_reason(dict(row, article_text='unrelated article')))
                old = (oversight.ENABLED_AT - timedelta(seconds=1)).isoformat()
                for key in ('pub', 'page_published_at'):
                    self.assertTrue(quality.policy_event_intake_reason(dict(row, **{key: old})))
                result = formatted(row, case[2])
                self.assertTrue(result)
                self.assertTrue(quality.valid_caption(result))
                self.assertFalse(quality.publication_scope_reason(row, result))
                tags = re.findall(r'#\w+', result.partition('🌐')[0])
                self.assertTrue(3 <= len(tags) <= 6 and len(tags) == len(set(tags)))
                self.assertFalse({'#BTC', '#비트코인'} & set(tags))
                self.assertTrue(result.endswith(' '.join(editor.FIXED_FOOTER_TAGS)))
                self.assertTrue(quality.publication_scope_reason(row, result + ' #SOL'))
                self.assertTrue(editor._is_hard_blocked(dict(row, source='블록미디어'))[0])
                fail = prepare_publication(row, lambda _: result, None, 'dry', selector=lambda *_: (None, []))
                self.assertEqual(fail['status'], 'held')
                self.assertIn('이미지', fail['reason'])
                team = dict(m=dict(title=case[2].split('\n')[0], summary=case[2], ts=row['pub']))
                self.assertTrue(events.repeated_announcement(row, {}, team))
                self.assertTrue(events.repeated_announcement(row, team))

    def test_different_milestones_do_not_collide(self):
        for case, title in (
            (TAX, 'EU 가상자산 과세 정보 수집 첫해 종료, 개인지갑 이체도 보고 대상'),
            (TAX, 'EU, 거래소 이용자 납세정보 수집 의무화 기한 연장'),
            (PACT, 'Vietnam grants its first crypto exchange license'),
            (MERGER, '공정위의 네이버와 두나무 기업결합 불허 결정에 대한 항소'),
            (REPORT, '인도, 암호화폐 거래소 고객 보호기금 조성 요구'),
            (ALERT, '카스퍼스키가 아이폰용 가짜 VPN 앱의 암호화폐 지갑 탈취 위험을 경고함'),
        ):
            row = make(case)
            self.assertFalse(events.repeated_announcement(row, dict(m=dict(title=title, ts=row['pub']))))

    def test_team_tax_warning_blocks_even_without_a_coin_name(self):
        row = make(TAX)
        team = '#EU, #거래소 #이용자 #납세정보 수집 #의무화 - 미제출시 #출금 #제한 가능성'
        self.assertTrue(events.repeated_announcement(row, {}, dict(m=dict(title=team, ts=row['pub']))))

    def test_false_attribution_and_incomplete_support(self):
        for case, old, new in (
            (TAX, '암호화폐 거래소', '주식 거래소'), (TAX, 'DAC8', '은행 규정'),
            (PACT, 'signed', 'have not signed'), (PACT, 'Vietnamese', 'Australian'),
            (MERGER, 'Dunamu', 'Korbit'), (MERGER, 'prohibited', 'approved'),
            (REPORT, 'under 18', 'under 19'), (REPORT, 'every year', 'once'),
            (ALERT, 'Kaspersky', 'Avast'), (ALERT, 'Android', 'iOS'),
            (ALERT, 'VPN', 'calendar'), (ALERT, 'discovered', 'did not discover'),
        ):
            with self.subTest(replacement=new):
                row = dict(make(case), article_text=case[1].replace(old, new))
                self.assertTrue(quality.policy_event_intake_reason(row))

    def test_no_exaggerations_or_truncated_conditions(self):
        for case, old, new in (
            (TAX, '최소 60일', '30일'), (TAX, '두 차례 추가 안내에도', ''),
            (TAX, '거래가 제한될 수 있음', '즉시 동결됨'),
            (PACT, '체결함', '체결하고 영업 개시를 승인함'),
            (MERGER, '두나무', '빗썸'), (MERGER, '불허함', '승인함'),
            (REPORT, '18세', '19세'), (REPORT, '권고함', '의무화함'),
            (ALERT, '카스퍼스키', '이셋'), (ALERT, '안드로이드', '아이폰'),
            (ALERT, '탈취될 위험을 경고함', '탈취됐다고 경고함'),
        ):
            with self.subTest(replacement=new):
                self.assertFalse(formatted(make(case), case[2].replace(old, new)))

    def test_ambiguous_words_remain_blocking_in_actual_market_reports(self):
        for case, extra in ((PACT, 'Exchange reserves fell.'), (REPORT, 'Paid promotion.'),
                            (MERGER, 'Shares fell 12% in trading.')):
            with self.subTest(extra=extra):
                self.assertTrue(editor._is_hard_blocked(dict(make(case), article_text=case[1] + ' ' + extra))[0])
        for bad in ('공정위, 네이버·두나무 기업결합 불허에 주가 하락',
                    'EU 거래소 납세정보 수집 소식에 비트코인 가격 전망',
                    'Vietnam agencies plan to sign a crypto oversight agreement',
                    'India finance panel says crypto prices could rise'):
            self.assertFalse(oversight.scope(bad))

    def test_committee_is_not_a_panel_discussion(self):
        row = make(REPORT)
        self.assertFalse(quality.freshness_reason(row))
        old = (datetime.now(timezone.utc) - timedelta(days=135)).date().isoformat()
        for venue in ('a panel discussion', 'a panel', 'the event', 'an event'):
            clip = dict(row, title='A spokesperson discusses regulation',
                        article_text=f'At {venue} on {old}, an official said that crypto needed rules.')
            self.assertTrue(quality.freshness_reason(clip), venue)
        dated = dict(row, title='은행의 실시간 결제 논의', article_text=f'{old} 행사에서 은행 대표가 계획을 발표했다.')
        self.assertTrue(quality.freshness_reason(dated))
        recent = datetime.now(timezone.utc).date().isoformat()
        for lead in (f'The Senate Finance Panel said on {recent} that it would issue guidance.',
                     f'The Finance Panel presented its report on {recent}.'):
            self.assertFalse(quality.freshness_reason(dict(row, article_text=lead)))
