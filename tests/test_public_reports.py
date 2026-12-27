"""Local-only checks. No publication credentials, network, or operational test job."""
from contextlib import redirect_stdout
from datetime import datetime, timedelta, timezone
from io import StringIO
import re
import unittest
from unittest.mock import Mock, patch

import doorinews_editor as editor
import news_public_reports as reports
import news_policy_events as events
import news_quality as quality
from news_publication import prepare_publication
from news_source_cleanup import extract_article_text


CASES = {
    reports.USAGE: (
        'XRP Ledger sees more RLUSD payments as total value falls',
        'The RLUSD monitor recorded 150,000 payments this week. The number of payments rose 50%. '
        'The amount sent fell 2%.',
        'XRP레저에서 RLUSD 주간 결제 건수가 전주보다 50% 증가함\n\n• 결제 총액은 2% 감소함'),
    reports.SAFETY: (
        'Google blocks Gemini from misusing encryption',
        'Google DeepMind is introducing protections in Gemini to prevent misuse of encryption.',
        '구글 딥마인드가 제미나이에 암호 기술 악용을 막는 보안 조치를 도입함'),
    reports.REGISTER: (
        '미카 등록 시스템에 오류 발견',
        '유럽증권시장감독청의 미카 등록 시스템에서 백서 링크 오류가 확인됐다.',
        '유럽연합의 미카 등록 시스템에서 백서 링크 오류 확인'),
    reports.AML: (
        '소액해외송금 업계 첫 AML 검사 결과 공개',
        '금융감독원은 소액해외송금업 자금세탁방지 검사 결과 고객 확인 절차 보완을 요구했다. 과태료가 없는 행정지도다.',
        '금융감독원, 소액 해외송금 업체의 자금세탁방지 현장검사에서 고객 확인 절차 보완 요구'),
    reports.DEBT: (
        'US national debt nears $41 trillion',
        'According to the U.S. Treasury, national debt reached $40.8 trillion in Q4 2026.',
        '미국 재무부 발표에 따르면 4분기 연방정부 부채가 40.8조 달러를 기록함'),
}


class PublicReportsTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime.now(timezone.utc)
        self.enterContext(patch.object(reports, 'ENABLED_AT', self.now - timedelta(minutes=20)))
        self.enterContext(redirect_stdout(StringIO()))

    def row(self, kind, **kwargs):
        title, body, _ = CASES[kind]
        return dict({'title': title, 'pub': self.now.isoformat(), 'article_text': body,
                     'url': 'https://crypto.news/news-item/', '_source_kind': 'article_body'}, **kwargs)

    def test_reviewed_types_and_variants(self):
        variants = [
            (reports.USAGE, 'USDC monthly payment volume grew 32%',
             'The issuer reported that USDC payment volume grew 32% this month to 12 million USDC.'),
            (reports.USAGE, '스테이블코인 결제 건수 전년 대비 20% 증가',
             '결제사 집계에 따르면 스테이블코인 결제 건수는 전년 대비 20% 증가했다.'),
            (reports.SAFETY, 'Microsoft adds phishing protection to Windows',
             'Microsoft deployed security protections against phishing in Windows.'),
            (reports.SAFETY, '애플, 아이폰에 피싱 차단 기능 도입',
             '애플은 아이폰에 피싱 방지 기능을 도입했다고 발표했다.'),
            (reports.REGISTER, 'Tracker finds faulty links in MiCA white papers',
             'An independent tracker found broken white paper links in the EU MiCA register.'),
            (reports.AML, 'FSS orders banks to improve controls after AML inspections',
             'The FSS ordered banks to make changes after its AML inspection found deficiencies.'),
            (reports.DEBT, '프랑스 공공부채 3조 유로 돌파',
             '프랑스 통계청에 따르면 올해 3분기 공공부채는 3조 유로를 넘어섰다.'),
        ]
        for kind, title, body in ([(k, t, b) for k, (t, b, _) in CASES.items()] + variants):
            with self.subTest(title=title):
                row = self.row(kind, title=title, article_text=body)
                self.assertEqual(quality.primary_policy_event(row), kind)
                self.assertIn(reports.NOTES[kind], editor._scope_guidance(title))
                self.assertTrue(editor.matches_keywords(row, [], [], []), editor._is_hard_blocked(row))
                self.assertTrue(quality.limited_rollout(row))
                del row['article_text'], row['_source_kind']
                self.assertTrue(editor.matches_keywords(row, [], [], []))

    def test_original_date_and_evidence_are_mandatory(self):
        old = (reports.ENABLED_AT - timedelta(minutes=1)).isoformat()
        for kind in CASES:
            for fields in ({'pub': old}, {'page_published_at': old}, {'pub': ''},
                           {'_source_kind': 'rss_description'}, {'_source_kind': 'title_only'},
                           {'article_text': ''}, {'article_text': 'An unrelated company issued a report.'},
                           {'url': 'https://www.blockmedia.co.kr/fake-news/'}):
                with self.subTest(kind=kind, fields=fields):
                    self.assertTrue(editor._is_hard_blocked(self.row(kind, **fields))[0])
        for kind, bad in (
            (reports.USAGE, 'Weekly USDC payments reached 10 million, the monitor reported.'),
            (reports.USAGE, 'A forecast says RLUSD payments could reach 10 million this week.'),
            (reports.SAFETY, 'Apple introduced new security protections for iPhone.'),
            (reports.REGISTER, 'An exchange advertises its new MiCA white paper editor.'),
            (reports.AML, 'An anonymous trader alleges AML violations at a bank.'),
            (reports.DEBT, 'A trader predicts US national debt could reach $41 trillion next year.'),
        ):
            with self.subTest(kind=kind):
                self.assertTrue(editor._is_hard_blocked(self.row(kind, article_text=bad))[0])

    def test_market_promotion_and_unverified_opinions_are_not_news(self):
        for title in (
            'USDT weekly exchange inflows rise 50%', 'RLUSD payments fuel XRP price rally',
            'USDC payments could hit $4B next year', 'Sponsored: new USDC payments hit record',
            '구글, 제미나이에 암호화폐 시세 기능 출시', '마이크로소프트, 윈도우 피싱 차단 기능 도입 검토 중',
            '금감원, 은행에 자금세탁방지 검사 개선 요구한 적 없어',
            '테더 거래량 최고치 경신', '구글 주가 차트 분석', '미카 백서 작성 도구 출시',
            '금감원, 내년 자금세탁방지 검사 계획 검토', '미국 연방정부 부채 45조 달러 전망',
            'US national debt ceiling debate', 'US company debt hits $3 trillion',
        ):
            with self.subTest(title=title):
                self.assertFalse(reports.scope(title))

    def test_caption_boundary_and_meaning(self):
        for kind, (_, _, text) in CASES.items():
            with self.subTest(kind=kind), patch.object(editor, '_rewrite_summary', return_value=text):
                cap = editor.build_message(self.row(kind))
                self.assertTrue(cap and quality.valid_caption(cap), cap)
                body = cap.partition('🌐')[0]
                tags = re.findall(r'#\w+', cap.casefold())
                self.assertGreaterEqual(body.count('#'), 2)
                if kind == reports.USAGE:
                    self.assertIn('#XRP레저', body)
                self.assertEqual(len(tags), len(set(tags)))
                self.assertNotRegex(body, r'#(?:비트코인|BTC)|\w#|#[\w]+[·•]|[·•]#')
                self.assertTrue(cap.endswith(' '.join(editor.FIXED_FOOTER_TAGS)))
        for kind, bad in (
            (reports.USAGE, 'RLUSD 주간 결제 건수 50% 증가, 사용자 증가 확정'),
            (reports.USAGE, 'RLUSD 주간 결제 건수 50% 증가, 결제 총액 2% 증가'),
            (reports.SAFETY, '구글 제미나이 거래소의 보안 조치 도입'),
            (reports.REGISTER, '미카 등록 백서 링크 오류로 무허가 사업자 확인'),
            (reports.AML, '금융감독원, 자금세탁방지 검사 결과 과태료 부과'),
            (reports.DEBT, '미국 재무부, 올해 연방정부 부채 41조 달러 돌파로 사상 최고'),
        ):
            with self.subTest(text=bad), patch.object(editor, '_rewrite_summary', return_value=bad):
                self.assertFalse(editor.build_message(self.row(kind)))

    def test_reprints_and_distinct_actions(self):
        for kind, repeat, different in (
            (reports.REGISTER, 'EU MiCA register shows cracks', 'Cardano launches MiCA white paper editor'),
            (reports.AML, '금감원, 소액해외송금업 첫 AML 검사 결과 공개', '금감원, 은행 AML 검사 결과 공개'),
            (reports.SAFETY, '구글, 제미나이 암호 기술 악용 차단', '구글, 크롬 암호 기술 악용 차단'),
            (reports.DEBT, '미국 국가부채 41조 달러 근접', '미국 국가부채 42조 달러 근접'),
            (reports.USAGE, 'RLUSD 주간 결제 건수 50% 증가', 'USDC 주간 결제 건수 50% 증가'),
            (reports.USAGE, 'RLUSD 주간 결제 건수 50% 증가', 'RLUSD 주간 결제 건수 50% 감소'),
        ):
            with self.subTest(kind=kind):
                title, _, text = CASES[kind]
                posted = {'x':dict(title=title, summary=text, ts=self.now.isoformat())}
                self.assertTrue(events.repeated_announcement(self.row(kind, title=repeat), posted))
                self.assertTrue(events.repeated_announcement(self.row(kind, title=repeat), {}, posted))
                self.assertFalse(events.repeated_announcement(self.row(kind, title=different), posted))
                posted['x']['ts'] = (self.now-timedelta(hours=73)).isoformat()
                self.assertFalse(events.repeated_announcement(self.row(kind, title=repeat), posted))

    def test_publication_checks_still_required(self):
        for kind, (_, _, text) in CASES.items():
            with patch.object(editor, '_rewrite_summary', return_value=text):
                for status in ('duplicate','new'):
                    selector = Mock(return_value=(None, []))
                    result = prepare_publication(self.row(kind), editor.build_message, None, 'mock',
                                                 selector=selector, event_review=lambda _: {'status':status})
                    self.assertEqual(result['status'], 'held')
                    self.assertEqual(selector.call_count, int(status=='new'))

    def test_bitcoinist_article_body_must_match_and_exclude_cards(self):
        url = 'https://bitcoinist.com/current/'
        body = 'The monitor reported 50,000 USDC payments this week. ' * 5
        page = (f'<link rel="canonical" href="{url}"><h1 class="jeg_post_title">USDC payments</h1>'
                f'<div class="entry-content no-share"><div class="content-inner"><div><p>{body}</p></div>'
                '<div class="jeg_ad"><p>An unrelated advertisement over twenty characters.</p></div>'
                '<article><p>Unrelated recommendation inside the article.</p></article></div></div>'
                '<article><p>Other standalone news story recommendation.</p></article>')
        self.assertEqual(extract_article_text(page, url, 'USDC payments'), body.strip())
        self.assertFalse(extract_article_text(page, url, 'Other article'))
        self.assertFalse(extract_article_text(page, url+'wrong/', 'USDC payments'))
