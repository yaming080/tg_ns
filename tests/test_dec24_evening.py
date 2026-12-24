"""Offline checks for the five evening runs. No API or channel delivery."""
from contextlib import redirect_stdout
from datetime import datetime, timezone
from io import StringIO
from unittest import TestCase
from unittest.mock import Mock, patch

import doorinews_editor as editor
import news_doori_x as channel
from news_dec24_scope import EVENING_ENABLED_AT, evening_scope
from news_event_review import review_event
from news_publication import prepare_publication


SETTLEMENT = 'Bank of Japan tests blockchain settlements with MUFG, Mizuho, SMBC, Nomura'
FUND = 'Ondo Finance and Mizuho affiliate to explore tokenization of Japanese ETFs'
DIVISION = 'KB금융, AI플랫폼·디지털자산 조직 신설…7개 사업부문 중심 재편'
COURT = 'South Korean court sentences Queenbee Coin operator to six years over $22 million fraud'
CASES = (
    SETTLEMENT, FUND, DIVISION, COURT,
    'Ondo Finance and $554 billion Mizuho-backed asset manager explore Japanese ETF tokenization',
    '우리은행, 블록체인 기반 은행 간 정산 시험',
    '미즈호 계열사, 일본 상장지수펀드 토큰화 검토',
    'KB금융, 7개 사업부문 총괄 체제 도입⋯AI플랫폼·디지털자산 조직 신설',
    '법원, 가상자산 투자 사기 운영자에 징역 5년 선고',
    '레닷페이, 두바이 가상자산 사업 예비 승인…중개·대출 진출 추진',
    '佛 부르소뱅크, 가상자산 주문 중개 허가…은행 통한 투자 문턱 낮춘다',
    '필리핀, 가상자산 규제 빈틈 막는다…중앙은행·SEC 공동 감독 체계 마련',
    '바이비트, 중남미서 코인으로 전기·수도요금 낸다…공과금 결제 도입',
    'Bybit Expands Crypto Payments to Utility Bills in Latin America',
    '바이낸스, 대만 KGI금융과 맞손…스테이블코인·RWA 사업 협력 검토',
    'Ukraine Signs Crypto Tax Law: 23% on Net Gains From July 2027',
    'Treasury Finalizes GENIUS Act Rule With 12-Month Safe Harbor and a 200% Issuance Cap',
    'US Treasury finalizes rules for state oversight of stablecoins',
)


def article(title, **extra):
    item = dict(title=title, url='https://example.org/report',
                pub=datetime.now(timezone.utc).isoformat())
    return dict(item, **extra)


class EveningTest(TestCase):
    def test_existing_admission_keeps_its_original_cutoff(self):
        story = article('자산운용사, 상장지수펀드 토큰화 실증 추진',
                        pub=EVENING_ENABLED_AT.isoformat())
        # Both patterns match. The earlier category still owns this headline.
        self.assertTrue(evening_scope(story['title']))
        self.assertNotEqual(editor.channel_scope_reason(story), evening_scope(story['title']))
        self.assertEqual(editor.institutional_intake_reason(story), '')

    def test_only_fresh_reports_reach_review(self):
        for title in CASES:
            with self.subTest(title=title), redirect_stdout(StringIO()):
                self.assertTrue(evening_scope(title))
                self.assertTrue(editor.matches_keywords(article(title), [], [], []))
                self.assertFalse(editor._is_hard_blocked(article(title, article_text=title))[0])
                self.assertIn('예비 승인과 최종 인가', editor._scope_guidance(title))
                for stamp in ('', '2026-12-24T22:12:00', EVENING_ENABLED_AT.isoformat()):
                    self.assertFalse(editor.matches_keywords(article(title, pub=stamp), [], [], []))

    def test_exclusions_still_apply_at_intake_and_source_review(self):
        for title in (
            'KB금융, AI플랫폼 조직 신설', '법원, 일반 사기 피고인 징역 1년 선고',
            '은행권 블록체인 정산 시험 가능성', 'Bank could test blockchain settlements',
            'Bank tests blockchain payments using Sui', FUND + ' | ONDO price prediction',
            'SUI launches ETF tokenization pilot with Mizuho', '바이비트 공과금 결제 수수료 무료 이벤트',
            'Bank tests XRP blockchain settlements after XRPL vulnerability disclosure',
            '가상자산 수탁사 예비 승인 신청', '주식 시세 변동', '법원, 코인 사기 징역 선고 연기',
        ):
            with self.subTest(title=title), redirect_stdout(StringIO()):
                self.assertFalse(editor.matches_keywords(article(title), [], [], []))
        for domain in ('dstreet.io', 'coindeskkorea.com', 'decenter.kr', 'joind.io',
                       'blockmedia.co.kr', 'theblockpost.com'):
            self.assertTrue(editor._is_hard_blocked(article(FUND, url='https://'+domain+'/a'))[0])
        for text in ('블록미디어 보도 인용', 'Sponsored content', 'Sign up with referral code TODAY',
                     'Technical analysis and price prediction'):
            self.assertTrue(editor._is_hard_blocked(article(FUND, article_text=text))[0])

    def test_caption_does_not_imply_central_bank_or_duplicate_btc(self):
        for title, caption, tags in (
            (SETTLEMENT, '일본은행이 미즈호와 블록체인 결제 실증에 착수함', ('#일본은행', '#미즈호', '#블록체인')),
            (FUND, '온도파이낸스·미즈호 계열사가 일본 ETF 토큰화를 검토함', ('#온도파이낸스 · #미즈호', '#ETF', '#토큰화')),
            (DIVISION, 'KB금융이 디지털자산 전담 조직을 신설함', ('#KB금융', '#디지털자산')),
            (COURT, '법원이 코인 사기 혐의로 징역 6년을 선고함', ('#법원', '#사기', '#징역')),
        ):
            body, chosen = editor._inject_inline_tags(caption + '\n• #비트코인 및 #BTC', article(title))
            for tag in tags:
                self.assertIn(tag, body)
            footer = editor._build_footer_tags(article(title), chosen)
            for tag in editor.FIXED_FOOTER_TAGS:
                self.assertNotIn(tag, body)
                self.assertEqual(footer.count(tag), 1)
        body, _ = editor._inject_inline_tags('일본 은행 4곳이 블록체인 결제 시험에 참여함', article(SETTLEMENT))
        self.assertNotIn('#일본은행', body)

    def test_duplicate_supplement_and_image_failures_still_hold(self):
        story = article(FUND)
        prior = {'channel/1': dict(title='기존 보도', url=story['url']+'?utm_source=feed')}
        self.assertTrue(channel.already_linked(story, {}, prior))
        api = Mock()
        self.assertEqual(review_event(story, '미즈호 계열사 ETF 토큰화 검토', prior, api)['status'], 'duplicate')
        api.assert_not_called()
        with patch.object(editor, '_rewrite_summary', return_value='온도파이낸스와 미즈호 계열사가 일본 ETF 토큰화를 검토함'):
            for verdict in ('supplement', 'duplicate', 'hold', 'new'):
                choose = Mock(return_value=(None, []))
                decision = Mock(return_value=dict(status=verdict))
                result = prepare_publication(story, editor.build_message, api, 'mock', choose, decision)
                decision.assert_called_once()
                self.assertEqual(result['status'], 'held')
                self.assertEqual(choose.call_count, int(verdict == 'new'))
