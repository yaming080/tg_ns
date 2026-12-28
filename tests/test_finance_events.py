"""Manual, offline checks for finance news. No dated fixtures or outbound calls."""
from contextlib import redirect_stdout
from datetime import datetime, timedelta, timezone
from io import StringIO
import re
from unittest import TestCase
from unittest.mock import patch

import doorinews_editor as editor
import news_finance_events as finance
import news_policy_events as events
import news_quality as quality
import news_sources as feeds
from news_publisher_policy import excluded_story
from news_telegram import delivery_keys


CASES = {
    finance.RESUME: (
        '고팍스, 가상자산 입출금·매도 주문 재개',
        '고팍스는 일부 가상자산의 입출금과 매도 주문을 오늘 재개했다고 밝혔다.',
        '고팍스가 일부 가상자산 입출금과 매매 서비스를 재개함', '#고팍스'),
    finance.SERVICE: (
        'NH농협은행, 국내외 가상자산 통합 조회 서비스 출시',
        'NH농협은행이 국내외 거래소 가상자산을 한눈에 보는 조회 기능을 도입했다.',
        'NH농협은행이 NH올원뱅크에 가상자산과 연도별 손익을 한눈에 확인하는 기능을 도입함', '#NH농협은행'),
    finance.DEAL: (
        'Nomura to sell crypto subsidiary Laser Digital to Marex',
        'Nomura plans to sell its crypto subsidiary Laser Digital to Marex, the paper reported.',
        '일본 노무라홀딩스가 가상자산 자회사 레이저디지털을 마렉스에 매각할 방침이라고 현지 언론이 보도', '#노무라홀딩스'),
    finance.TAX: (
        'UK clarifies when 0.5% transfer tax applies to tokenized funds',
        'HMRC updated tax guidance for tokenized fund shares. Income and capital gains remain taxable.',
        '영국 국세청이 토큰화 펀드 지분 이전 시 거래세 면제 조건을 명확히 밝힘', '#토큰화'),
    finance.FX: (
        '외환당국, 국민연금과 외환 스와프 1년 연장',
        '한국은행은 국민연금과의 650억 달러 한도 외환스와프 계약을 1년 연장했다고 밝혔다.',
        '한국은행이 국민연금과 650억 달러 한도의 외환스와프 계약을 1년 연장함', '#국민연금'),
    finance.SECURITY: (
        '금융권, 양자컴퓨터 해킹 막는 새 암호 기술 도입',
        '금융위원회가 인터넷뱅킹과 카드 결제에 양자내성암호를 단계적으로 도입하겠다고 발표했다.',
        '금융위원회가 인터넷뱅킹·카드결제 시스템에 양자내성암호를 단계적으로 도입할 계획', '#금융위원회'),
    finance.POLICY: (
        '한은 “상당 기간 물가상승률 2% 웃돌 것”',
        '한국은행은 물가가 목표를 웃돌 것으로 보고 통화정책 운용 방향을 발표했다.',
        '한국은행은 물가상승률이 상당 기간 목표치 2%를 웃돌 것으로 전망함', '#한국은행'),
    finance.RELEASE: (
        'Ethereum developers release eight client updates ahead of network upgrade',
        'Eight Ethereum client teams released software for the upcoming Glamsterdam upgrade.',
        '이더리움 글램스터담 업그레이드를 앞두고 8개 개발팀이 클라이언트 업데이트를 배포함', '#이더리움'),
}


class FinancialAnnouncements(TestCase):
    def setUp(self):
        self.now = datetime.now(timezone.utc)
        self.start = self.now - timedelta(minutes=55)
        window = patch.object(finance, 'ENABLED_AT', self.start)
        window.start()
        self.addCleanup(window.stop)

    def story(self, title, **more):
        return dict({'title': title, 'pub': self.now.isoformat(), 'url': 'https://example.org/finance'}, **more)

    def test_intake_source_review_tags_and_fixed_footer(self):
        for kind, (title, evidence, summary, tag) in CASES.items():
            with self.subTest(title=title), redirect_stdout(StringIO()):
                row = self.story(title)
                self.assertEqual(quality.primary_policy_event(row), kind)
                self.assertTrue(feeds._press_candidate(title))
                self.assertTrue(editor.matches_keywords(row, [], [], []))
                self.assertIn(finance.NOTES[kind], editor._scope_guidance(title))
                self.assertTrue(quality.limited_rollout(row))
                self.assertFalse(editor._is_hard_blocked(row)[0])
                self.assertTrue(quality.policy_event_intake_reason(dict(row, article_text=title)))
                self.assertTrue(quality.policy_event_intake_reason(dict(row, article_text=evidence, _source_kind='rss_description')))
                row.update(article_text=evidence, page_published_at=row['pub'])
                self.assertEqual(editor._is_hard_blocked(row), (False, ''))
                with patch.object(editor, '_rewrite_summary', return_value=summary):
                    cap = editor.build_message(row)
                self.assertTrue(quality.valid_caption(cap), (cap, row.get('_preparation_reason')))
                body = cap.partition('🌐')[0]
                self.assertIn(tag, body)
                self.assertNotRegex(body, r'#(?:BTC|비트코인)|\w#|#[\w]+[·•]|[·•]#|암호화폐과\b')
                self.assertTrue(cap.endswith(' '.join(editor.FIXED_FOOTER_TAGS)))
                tags = re.findall(r'#\w+', cap.casefold())
                self.assertEqual(len(tags), len(set(tags)))

    def test_subjects_are_not_limited_to_prior_articles(self):
        for kind, title in (
            (finance.RESUME, '업비트, 일부 가상자산 입출금 재개'),
            (finance.SERVICE, '신한은행, 국내외 가상자산 통합 조회 서비스 출시'),
            (finance.DEAL, 'Fidelity agrees to sell digital asset custody subsidiary to another bank'),
            (finance.TAX, '캐나다 국세청, 토큰화 채권 거래세 면제 조건 명확화'),
            (finance.FX, '한국은행, 중앙은행 간 통화스와프 1년 연장'),
            (finance.SECURITY, '금융당국, 은행권 다중인증 의무화 추진'),
            (finance.POLICY, '한국은행, 내년 통화정책 운용 방향 발표'),
            (finance.RELEASE, 'Solana releases Agave validator software v3.2.1'),
        ):
            with self.subTest(title=title):
                self.assertEqual(finance.scope(title), kind)
                self.assertTrue(quality.channel_scope_reason(self.story(title)))

    def test_earlier_reports_and_unrelated_material_stay_out(self):
        before = (self.start - timedelta(seconds=5)).isoformat()
        for title, _, _, _ in CASES.values():
            with self.subTest(title=title):
                self.assertTrue(quality.policy_event_intake_reason(self.story(title, pub=before)))
                self.assertTrue(quality.policy_event_intake_reason(self.story(title, page_published_at=before)))
                self.assertTrue(quality.policy_event_intake_reason(self.story(title, article_text='비트코인 시세 해설.')))
                self.assertTrue(excluded_story(self.story(title, url='https://www.blockmedia.co.kr/archives/123456')))
        for title in (
            '한국은행 금리 인하 전망에 은행주 급등', '업비트 입출금 재개 가능성', '고팍스 입출금 재개 연기',
            '외환당국, 국민연금과 통화스와프 연장 무산', '한국은행 물가상승률 발표 후 주가 하락',
            '시중은행, 신규 지갑 출시 기념 코인 에어드롭', 'Coinbase adds token listing to its crypto wallet',
            'Nomura considers sale of digital asset subsidiary', 'Ethereum client update could boost price',
            'Ethereum validator software release postponed', 'UK crypto tax guidance: how to save money',
            '금융당국, 양자내성암호 상장 심사 도입', '한국은행 연구원의 개인 금리 전망',
        ):
            with self.subTest(title=title):
                self.assertFalse(finance.scope(title))
        title, evidence, *_ = CASES[finance.TAX]
        self.assertTrue(editor._is_hard_blocked(self.story(title, article_text=evidence + ' 주가가 급등했다.'))[0])

    def test_other_outlets_and_real_market_signals(self):
        title, body, *_ = CASES[finance.FX]
        for extra, blocked in (
            ('외환시장 변동성 확대 시 시장 안정에 기여할 것이라고 설명했다.', False),
            ('가상자산 변동성 확대에 매매가 집중되고 있다.', True),
            ('외환스와프는 연준의 금리 인상 등으로 불안이 커진 2022년 처음 시작됐다.', False),
            ('연준의 추가 금리 인상이 예상된다.', True),
        ):
            self.assertEqual(editor._is_hard_blocked(self.story(title, article_text=body + ' ' + extra))[0], blocked)
        alternate = 'Binance-owned GOPAX resumes limited service after hack threat'
        self.assertEqual(finance.scope(alternate), finance.RESUME)
        self.assertFalse(finance.evidence_reason(finance.RESUME, alternate,
                         'GOPAX resumed withdrawals for some customers after a security review.'))
        self.assertTrue(finance.evidence_reason(finance.RESUME, alternate,
                        'Binance resumed withdrawals for all customers.'))
        self.assertTrue(finance.evidence_reason(finance.RELEASE, CASES[finance.RELEASE][0],
                        'Ethereum developers will release client updates next month.'))
        guidance = 'HMRC says SDRT relief requires notification to the fund and a register update.'
        self.assertTrue(finance.caption_reason(finance.TAX, CASES[finance.TAX][0], guidance,
                        '영국이 토큰화 펀드 거래세 면제 조건 공개'))

    def test_source_mismatch_and_overstatement(self):
        for kind, other, wrong in (
            (finance.RESUME, '업비트가 일부 가상자산 입출금과 매도 주문을 재개했다.', '고팍스가 전 종목 거래를 전면 재개함'),
            (finance.SERVICE, '다른 은행이 가상자산 조회 기능을 출시했다.', 'NH농협은행에서 가상자산 조회와 직접 매수가 가능함'),
            (finance.DEAL, 'Nomura sold its crypto business OtherCo.', '노무라가 레이저디지털 매각 완료'),
            (finance.TAX, 'US IRS clarifies tax guidance for tokenized funds.', '영국의 토큰화 펀드 거래세가 모두 면제됨'),
            (finance.FX, '한국은행이 다른 중앙은행과 통화스와프를 연장했다.', '한국은행이 외환스와프로 국민연금에 650억 달러를 지급함'),
            (finance.SECURITY, '민간기업이 은행권의 보안 솔루션을 시연했다.', '금융위가 거래소 상장 심사를 변경함'),
            (finance.POLICY, '전문가들은 소비자 물가를 예상했다.', '한국은행은 물가를 고려해 금리 인상을 확정함'),
            (finance.RELEASE, 'Solana released new client software.', '이더리움 메인넷 업그레이드를 완료함'),
        ):
            with self.subTest(kind=kind):
                title, body, *_ = CASES[kind]
                self.assertTrue(finance.evidence_reason(kind, title, other))
                self.assertTrue(finance.caption_reason(kind, title, body, wrong))

    def test_company_names_only_need_verified_business_context(self):
        kind = finance.DEAL
        title = 'Nomura Agrees to Sell Laser Digital to Marex'
        detail = 'Nomura agrees to sell its crypto subsidiary Laser Digital to Marex.'
        self.assertEqual(quality.primary_policy_event(self.story(title)), kind)
        self.assertFalse(editor._is_hard_blocked(self.story(title, article_text=detail))[0])
        for missing in ('Nomura agreed to sell Laser Digital to Marex.',
                        'Nomura agrees to sell a digital asset subsidiary named OtherCo.',
                        'Nomura denies the sale of crypto subsidiary Laser Digital.'):
            self.assertTrue(quality.policy_event_intake_reason(self.story(title, article_text=missing)))
        first = self.story(CASES[kind][0])
        self.assertTrue(events.repeated_announcement(self.story(title), {'existing': dict(first, ts=first['pub'])}))
        self.assertTrue(delivery_keys(first) & delivery_keys(self.story(title)))
        for other in ('Fidelity buys BitGo', '신한은행, 두나무 지분 일부 인수', '노무라, 레이저디지털 지분 전량 매각'):
            self.assertEqual(finance.scope(other), kind)
        for excluded in ('Nomura sells shares through Laser Digital', 'Fidelity sells BitGo tokens', 'Fidelity sells BitGo custody services',
                         'Fidelity considers acquisition of Fireblocks', '노무라, 레이저디지털 매각 검토',
                         '신한은행, 두나무 연계 대출 상품 매각', 'Nomura buys a technology company'):
            self.assertFalse(finance.scope(excluded))

    def test_resume_subset_cannot_suppress_a_real_new_stage(self):
        title = CASES[finance.RESUME][0]
        broad = dict(self.story(title), ts=self.now.isoformat())
        for t in ('고팍스, 해킹 위협 이후 입출금 부분 재개',
                  'Binance-owned GOPAX resumes limited service after hack threat',
                  'GOPAX partially resumes crypto services after 17-day halt',
                  'GOPAX partially resumes crypto deposits and withdrawals after 17-day halt',
                  '고팍스, 일부 가상자산 입출금 재개…매매 서비스는 추후 안내'):
            with self.subTest(t=t):
                self.assertTrue(events.repeated_announcement(self.story(t), {}, {'channel': broad}))
                narrow = dict(self.story(t), ts=self.now.isoformat())
                self.assertFalse(events.repeated_announcement(self.story(title), {'older': narrow}))
        for t in ('고팍스, 가상자산 입출금 전면 재개', '고팍스, 비트코인 입출금 재개',
                  '업비트, 일부 가상자산 입출금 재개', '고팍스, 입출금 추가 재개'):
            self.assertFalse(events.repeated_announcement(self.story(t), {'older': broad}))
        old = dict(broad, ts=(self.now - timedelta(hours=73)).isoformat())
        self.assertFalse(events.repeated_announcement(self.story('고팍스, 일부 가상자산 입출금 재개'), {'old': old}))

    def test_same_development_other_outlet_and_delivery_hold(self):
        for kind, other in (
            (finance.SERVICE, 'NH NongHyup Bank launches crypto portfolio tracker'),
            (finance.DEAL, '노무라, 가상자산 자회사 레이저디지털 매각'),
            (finance.TAX, '영국 국세청, 토큰화 펀드 0.5% 거래세 면제 조건 명확화'),
            (finance.FX, '외환당국·국민연금, 외환스와프 연장'),
            (finance.SECURITY, '금융위, 금융권 양자내성암호 단계적 전환 추진'),
            (finance.POLICY, '한은 “상당 기간 고물가 지속…물가·성장 고려해 금리 결정”'),
        ):
            with self.subTest(kind=kind):
                first = self.story(CASES[kind][0])
                second = self.story(other, url='https://example.net/new')
                self.assertTrue(events.repeated_announcement(first, {}, {'other': dict(second, ts=second['pub'])}))
                self.assertTrue(delivery_keys(first) & delivery_keys(second))
        title, _, summary, _ = CASES[finance.RELEASE]
        self.assertIsNotNone(finance.announcement(title, summary))
        self.assertEqual(finance.announcement(title, summary), finance.announcement(summary))
        for a, b in (
            ('업비트, 일부 가상자산 입출금 재개', '고팍스, 일부 가상자산 입출금 재개'),
            ('업비트, 일부 가상자산 입출금 재개', '업비트, 가상자산 입출금·매도 주문 재개'),
            ('신한은행, 가상자산 통합 조회 서비스 도입', 'NH농협은행, 가상자산 통합 조회 서비스 도입'),
            ('Solana releases Agave validator software v3.2.1', 'Solana releases Agave validator software v3.2.2'),
            ('노무라, 가상자산 자회사 레이저디지털 매각', '노무라, 가상자산 자회사 레이저디지털 매각 완료'),
        ):
            with self.subTest(a=a, b=b):
                self.assertIsNotNone(finance.announcement(a))
                self.assertNotEqual(finance.announcement(a), finance.announcement(b))
