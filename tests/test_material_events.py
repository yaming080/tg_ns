"""Local-only fixtures. No network, publishing or model calls."""
from contextlib import redirect_stdout
from datetime import datetime, timedelta, timezone
from io import StringIO
import re
from unittest import TestCase
from unittest.mock import patch

import doorinews_editor as ed
import news_material_events as material
import news_policy_events as events
import news_quality as quality
import news_security_reports as security
from news_images import outside_coin_art
from news_source_cleanup import extract_article_text


# Vary the institution, measurement period and terms from the reviewed reports.
CASES = (
    (material.QUOTE, '업비트, 다음 달 7일 USDC 마켓 개설',
     '가상자산 거래소 업비트는 4월 7일 USDC 마켓을 오픈한다고 밝혔다. 별도로 주문 리워드 프로그램을 운영한다.',
     '업비트가 4월 7일 스테이블코인 USDC 마켓 개설 예정'),
    (material.BUDGET, '부산시, 디지털화폐 시범사업 예산 이월',
     '부산시가 지방의회 의결을 거쳐 디지털화폐 시범사업 예산 3억원을 다음 회계연도로 이월했다.',
     '부산시가 디지털화폐 시범사업 예산 3억원을 내년으로 이월함'),
    (material.KIOSK, 'US state sets crypto ATM removal deadline',
     'State law requires crypto ATM operators to remove machines from public stores by June 30.',
     '미국 주정부가 6월 30일까지 매장 내 암호화폐 ATM 철거 의무화'),
    (material.PROBE, '인도 당국, 크라켄 외환관리법 위반 혐의 조사',
     '인도 당국은 가상자산 거래소 크라켄을 외환관리법 위반 혐의로 조사한다고 발표했다.',
     '인도 당국이 가상자산 거래소 크라켄의 외환관리법 위반 여부를 조사 중'),
    (material.CAPACITY, '이더리움, 내년 블록 처리 용량 확대 로드맵 공개',
     '이더리움 개발진은 공식 로드맵에서 블록당 가스 한도를 10% 상향할 계획을 공개했다.',
     '이더리움 개발진이 로드맵을 공개하고 블록당 가스 한도를 10% 높일 계획이라고 밝힘'),
    (material.CUSTODY, '코인베이스, 보안 강화 위해 고객 자산 콜드월렛 이전',
     '코인베이스는 보안 목적으로 콜드월렛으로 내부 이전을 마쳤으며 고객 자금 유출은 없었다고 밝혔다.',
     '코인베이스가 보안 강화 목적으로 콜드월렛에 자산을 이전했으며 고객 자금 유출은 없었다고 밝힘'),
    (material.TAX, '정부 6월까지 누적 국세수입 220조원 기록',
     '기획재정부는 6월까지 누적 국세수입이 220조원이라고 발표했다. 토지 증여 거래량 증가가 영향을 미쳤다.',
     '기획재정부가 6월까지 누적 국세수입을 220조원으로 발표함'),
    (material.MALWARE, 'Android malware targets crypto wallets',
     'A security firm reported that Android malware targets crypto wallets. Investigators have identified a new campaign.',
     '보안업체가 안드로이드 기기의 암호화폐 지갑 정보를 노리는 악성코드를 발견했다고 밝힘'),
    (material.PMI, '일본 6월 제조업 PMI 51.7로 발표',
     '일본 통계청이 6월 제조업 PMI 51.7을 발표했다. 전월 대비 0.5포인트 올랐다.',
     '일본 통계청이 6월 제조업 구매관리자지수 51.7을 발표함'),
    (material.LENDING, '신한은행, 가계대출 한도 제한 완화',
     '신한은행은 6월 3일부터 가계대출 한도 제한을 완화한다. 신용대출 한도가 변경된다.',
     '신한은행이 6월 3일부터 가계대출과 신용대출 한도 제한을 완화함'),
    (material.HOLDERS, 'Tokenized stock holders grow to 3 million this year as market cap rises',
     'According to published data this year, 3 million wallets hold at least one token representing shares.',
     '토큰터미널 집계에 따르면 올해 토큰화 주식 보유 지갑 수가 300만 개로 늘어남'),
    (material.SUPPORT, '금융위, 저신용자 대출 금리 연 3.2%로 조정',
     '금융위원회는 4월부터 저신용자 지원 대출 금리를 3.2%로 변경한다. 기존 대상은 유지한다.',
     '금융위원회가 4월부터 저신용자 정책대출 금리를 연 3.2%로 변경함'),
    (material.GUIDANCE, '미국 정부, 양자내성암호 전환 지침 공개',
     '미국 정부가 금융기관의 양자내성암호 전환 권고 일정을 담은 지침을 공개했다.',
     '미국 정부가 금융기관의 양자내성암호 전환 지침을 발표함'),
    (material.STANDARD, '은행연합회, AI 에이전트 결제 공동기준 수립 추진',
     '은행연합회는 AI 에이전트 결제 공동기준을 마련하겠다고 발표했다. 실증은 내년부터 진행한다.',
     '은행연합회가 AI 에이전트 결제 공동 기준을 마련할 계획이라고 발표함'),
    (material.TRADE, '미국 대통령, 반도체 수출 통제 법률에 서명',
     '미국 대통령은 반도체 수출 통제 법률에 서명했다. 기존 계약은 시행을 유예했다.',
     '미국 대통령이 반도체 수출 통제 법률에 서명하고 기존 계약은 시행을 유예함'),
)


class MaterialEvents(TestCase):
    def setUp(self):
        self.now = datetime.now(timezone.utc)
        self.enterContext(patch.object(material, 'ENABLED_AT', self.now - timedelta(minutes=5)))
        self.enterContext(redirect_stdout(StringIO()))

    def story(self, title, body):
        return dict(title=title, desc='', url='https://example.org/news', pub=self.now.isoformat(),
                    page_published_at=self.now.isoformat(), article_text=body, _source_kind='article_body')

    def test_full_pipeline(self):
        for kind, title, body, brief in CASES:
            with self.subTest(kind=kind):
                s = self.story(title, body)
                feed = {k: s[k] for k in ('title', 'url', 'pub', 'desc')}
                self.assertEqual(quality.primary_policy_event(feed), kind)
                self.assertTrue(ed.matches_keywords(feed, [], [], []))
                self.assertTrue(quality.limited_rollout(s))
                self.assertEqual(ed._is_hard_blocked(s), (False, ''))
                with patch.object(ed, '_rewrite_summary', return_value=brief):
                    cap = ed.build_message(s)
                self.assertTrue(cap, s.get('_preparation_reason'))
                self.assertTrue(quality.valid_caption(cap), cap)
                self.assertFalse(quality.publication_scope_reason(s, cap))
                inline = cap.partition('🌐')[0]
                self.assertTrue(2 <= len(re.findall(r'#\w+', inline)) <= 6, cap)
                self.assertNotRegex(inline, r'#(?:비트코인|BTC)\b|[\w·•]#|#\w+[·•]')
                self.assertTrue(cap.endswith(' '.join(ed.FIXED_FOOTER_TAGS)))
                tags = re.findall(r'#\w+', cap.lower())
                self.assertEqual(len(tags), len(set(tags)))

    def test_never_reopen_old_or_unverified_articles(self):
        for kind, title, body, _ in CASES:
            with self.subTest(kind=kind):
                s = self.story(title, body)
                for flag in ('pub', 'page_published_at'):
                    pre = (material.ENABLED_AT - timedelta(seconds=10)).isoformat()
                    self.assertTrue(quality.policy_event_intake_reason(dict(s, **{flag: pre})))
                for bad in (title, '시장에 대한 일반적인 배경과 전문가 논평만 있습니다.'):
                    self.assertTrue(quality.policy_event_intake_reason(dict(s, article_text=bad)))
                self.assertTrue(quality.policy_event_intake_reason(dict(s, _source_kind='rss_description')))
                self.assertTrue(ed._is_hard_blocked(dict(s, url='https://blockmedia.co.kr/news/1'))[0])
                self.assertTrue(ed._is_hard_blocked(dict(s, title='솔라나, ' + title))[0])
        self.assertTrue(outside_coin_art('https://example.org/solana-coin.webp'))

    def test_ineligible_topics(self):
        for title in ('신한은행 직장인 대출 금리 비교', '국민은행 주가 상승, 대출 조건 완화 전망',
                      '토큰화 주식 시세 전망', '뉴스레터, 국세수입 내년 전망',
                      '뉴욕증시, 제조업 PMI 발표 앞두고 하락', '저신용자 대출 신청 추천 이벤트',
                      '업비트, 신규 종목 테더마켓 상장', '빗썸 USDX/USDT 거래쌍 개설',
                      '개발자, 솔라나 가스 한도 확대 로드맵 공개', '토큰화 주식 보유자 4배 수익률',
                      '해외 거래소 순유출액 10억 달러 돌파', '국제 제재 검토', '트럼프 중국 자동차 금지법 서명 예정',
                      '연구소 보안 전문가, 아이폰 악성코드 위험 전망', '코인베이스, 누적 해킹 피해 증가'):
            with self.subTest(title=title):
                self.assertFalse(material.scope(title))

    def test_preserve_scope_numbers_and_conditions(self):
        for kind, title, body, brief in CASES:
            if kind == material.PMI:
                self.assertTrue(material.caption_reason(kind, title, body, brief.replace('51.7', '52.7')))
                self.assertTrue(quality.policy_event_intake_reason(self.story(title, body.replace('6월', '4월'))))
            if kind == material.HOLDERS:
                for bad in ('300만 명', '400만 개'):
                    self.assertTrue(material.caption_reason(kind, title, body, brief.replace('300만 개', bad)))
            if kind == material.TRADE:
                self.assertTrue(material.caption_reason(kind, title, body, brief.partition('하고')[0]))
            if kind == material.CUSTODY:
                self.assertTrue(material.caption_reason(kind, title, body, brief.replace('없었다', '있었다')))
            if kind == material.SUPPORT:
                source = body + ' 6개월 성실 상환 후 추가 대출이 가능하다.'
                self.assertTrue(material.caption_reason(kind, title, source, brief))
            if kind == material.STANDARD:
                self.assertTrue(material.caption_reason(kind, title, body, brief.replace('계획', '정식 시행')))
            if kind == material.MALWARE:
                self.assertTrue(quality.quantity_followup_reason(dict(title=title, desc='Another $5 million stolen')))
                self.assertFalse(quality.quantity_followup_reason(dict(title=title, desc='Stolen data bypasses another two-factor authentication check.')))

    def test_credit_score_and_income_belong_to_the_same_loan(self):
        title = '정부, 신용점수 하위 40% 긴급 대출 금리 연 3.5%로 변경'
        body = ('금융위가 내년부터 신용평점 하위 40%에 대한 대출 지원 조건을 변경한다. '
                '신용점수가 하위 40%이면서 연소득이 2800만원 이하인 사람이 대상이다. '
                '연 3.5%로 50만원을 빌리고 4개월간 성실하게 갚으면 50만원을 추가로 지원한다.')
        brief = ('금융위원회, 내년 신용점수 하위 40%, 연소득 2,800만 원 이하인 사람에게 연 3.5%로 정책대출 지원. '
                 '처음 50만원을 빌린 뒤 4개월 성실 상환하면 50만원 추가 대출 가능')
        self.assertEqual(material.scope(title), material.SUPPORT)
        def reason(caption):
            return material.caption_reason(material.SUPPORT, title, body, caption)
        self.assertFalse(reason(brief))
        self.assertFalse(reason(brief.replace('신용점수', '신용평점').replace('2,800만', '2천800만')))
        for wrong in ('', '연소득 3,800만원 이하', '연소득 2800만원 이상'):
            self.assertTrue(reason(brief.replace('연소득 2,800만 원 이하', wrong)))
        self.assertTrue(reason(brief.replace('4개월', '3개월')))
        self.assertTrue(reason(brief.replace('하위', '상위')))
        self.assertFalse(material._loan_conditions_missing(
            '긴급 대출은 신용 하위 40% 대상이다. 청년 저축은 연소득 2800만원 이하만 신청한다.',
            '긴급 대출은 신용평점 하위 40%가 대상임'))

    def test_same_day_and_currency_not_shared_subject(self):
        stamp = datetime(self.now.year, 12, 31, 3, tzinfo=timezone.utc)
        s = dict(title='업비트, 내달 8일 테더마켓 개설', pub=stamp.isoformat())
        channel = {'post': dict(title='#업비트, 새해 1월 8일 #USDT 마켓 오픈', ts=stamp.isoformat())}
        self.assertTrue(events.repeated_announcement(s, {}, channel))
        for title in ('업비트, 1월 9일 테더마켓 개설', '업비트, 1월 8일 USDC 마켓 개설',
                      '코인원, 1월 8일 USDT 마켓 개설', '업비트, 1월 8일 USDT 마켓 개설 완료'):
            self.assertFalse(events.repeated_announcement(dict(s, title=title), {}, channel))
        a = material.announcement('중국 8월 제조업 PMI 51.2로 발표', self.now.year)
        self.assertIsNotNone(a)
        self.assertEqual(a, material.announcement('中 8월 제조업 PMI 51.2', self.now.year))
        for title in ('중국 7월 제조업 PMI 51.2', '일본 8월 제조업 PMI 51.2',
                      '中 8월 제조업 PMI 51.1', '中 8월 제조업 PMI 51.2 수정치'):
            self.assertNotEqual(a, material.announcement(title, self.now.year))

    def test_actual_stage_required_in_source_and_caption(self):
        world = events.world
        title = '러ㆍ우크라, 36시간 휴전⋯포로 교환'
        body = '러시아와 우크라이나가 36시간 휴전에 돌입했다.'
        self.assertEqual(world.scope(title), world.CONFLICT)
        self.assertFalse(world.evidence_reason(world.CONFLICT, title, body))
        for bad in ('러시아와 우크라이나의 휴전 합의', '러·우, 휴전 시작 예정', '러·우, 36시간 휴전'):
            self.assertTrue(world.evidence_reason(world.CONFLICT, title, bad))
            self.assertTrue(world.caption_reason(world.CONFLICT, title, body, bad))
        self.assertNotEqual(world.announcement(title), world.announcement('러시아와 우크라이나, 휴전 합의'))

    def test_confirmed_devnet_no_mainnet_date(self):
        title = 'Ethereum launches new security devnet with 2,300 validators'
        body = ('Ethereum developers launched a security devnet with 2,300 validators. '
                'They have not confirmed mainnet activation dates. '
                'Ethereum developers launched beta-devnet-5 for security testing.')
        cap = '이더리움 보안 개발망 beta-devnet-5 가동, 검증자 2,300명 참여. 메인넷 적용 일정은 미정'
        self.assertFalse(security.caption_reason(security.TESTNET, title, body, cap))
        self.assertEqual(security.announcement(title, cap), (security.TESTNET, '이더리움', 'beta-devnet-5'))
        self.assertNotEqual(security.announcement(title, cap), security.announcement(
            title, cap.replace('devnet-5', 'devnet-6')))
        for bad in (cap.replace('미정', '확정'), cap.replace('2,300', '2,400'), cap.replace('devnet-5', 'devnet-6')):
            self.assertTrue(security.caption_reason(security.TESTNET, title, body, bad))

    def test_hankyung_container_not_related_news(self):
        url = 'https://www.hankyung.com/article/123'
        title = '은행권의 결제 계획'
        article = '은행연합회가 AI 에이전트 결제 공동기준을 마련하겠다고 밝혔다. ' * 6
        html = (f'<link rel="canonical" href="{url}"><h1 class="section__logo">경제</h1>'
                f'<h1 class="headline">{title}</h1><div id="articletxt" class="article-body">'
                f'{article}<br><figure>다른 인물</figure><aside>광고</aside>공동 실증 계획.</div>'
                '<p>관련된 다른 기사의 제목과 본문은 실제 증거가 아니다.</p>')
        result = extract_article_text(html, url, title)
        self.assertIn('공동 실증 계획', result)
        self.assertNotRegex(result, '다른|광고')
        self.assertFalse(extract_article_text(html, url + '4', title))
        self.assertFalse(extract_article_text(html, url, '다른 기사'))
        self.assertFalse(extract_article_text(html.replace(article, ''), url, title))
