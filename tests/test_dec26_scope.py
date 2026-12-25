import unittest
from contextlib import redirect_stdout
from datetime import datetime, timedelta, timezone
from io import StringIO
from unittest.mock import patch, Mock

import doorinews_editor as ed
import news_dec26_scope as inst
import news_doori_x as channel
import news_sources as sources
from news_event_review import review_event, valid_update_evidence
from news_images import select_image
from news_quality import channel_scope_reason

SBI = '디지털자산 영토 넓히는 SBI…베트남 거래소 지분 49% 확보 추진'
IRS = '美 코인 투자자, 내년부터 매도 시 취득 내역 거래소에 알려야'
STAKE_BODY = 'SBI홀딩스가 베트남 디지털자산 거래소 VIXEX 지분 49% 확보를 추진하며 FPT와 업무협약을 체결함'
TAX_BODY = '미국 국세청(IRS)이 디지털자산 매도 시 취득 내역을 거래소에 알리는 규정의 유예를 종료함'


def story(title, **kwargs):
    now = datetime.now(timezone.utc) - timedelta(seconds=1)
    return dict({'title': title, 'url': 'https://bloomingbit.io/feed/news/999001',
                 'pub': now.isoformat(), 'desc': ''}, **kwargs)


class InstitutionalIntakeTests(unittest.TestCase):
    def test_bilingual_variants_without_tickers(self):
        for title in (
            SBI, IRS, 'SBI Holdings and FPT explore 49% stake in Vietnam crypto exchange VIXEX',
            'Crypto Cost Basis in 2027: IRS Books-and-Records Relief Ends Dec. 31',
            'IRS lot relief ends, so US crypto sellers must name sold coins to brokers',
            '美 국세청, 가상자산 취득원가 산정 특례 연말 종료…비트코인 매도 시 유의',
            'UAE, 내년부터 가상자산 세무·거래정보 수집 의무화…2028년부터 국제 공유',
            '디지털자산 시장 활성화 나서는 日…파생상품 이자 비과세 추진',
            '바이낸스, 크로스체인 해킹 피해 지원 나선다…100만달러 투입',
            '이스라엘, 이란 연계 가상자산 지갑 53개 제재',
            'Singapore police, Tether recover $3.8M in stolen crypto in 6 hours',
            'US Treasury Gives State-Licensed Stablecoin Issuers Up to 12 Months Under GENIUS Act',
            '코인베이스, 해킹 피해 인정…"고객 자산은 안전"',
            "Ripple Joins BlackRock and Barclays on Ireland's New Digital Assets Advisory Group",
            '재경부, 내년 개인투자용 국채 3조원+α 수준 발행',
        ):
            with self.subTest(title=title), redirect_stdout(StringIO()):
                self.assertTrue(inst.scope(title))
                self.assertEqual(channel_scope_reason(story(title)), inst.scope(title))
                self.assertTrue(ed.matches_keywords(story(title), [], [], []))
                self.assertIn(inst.NOTES[inst.scope(title)], ed._scope_guidance(title))

    def test_source_evidence_and_caption(self):
        for title, body, tags in (
            (SBI, STAKE_BODY, ['#SBI홀딩스 가', '#베트남', '#VIXEX', '#FPT 와']),
            (IRS, TAX_BODY, ['#미국', '#국세청(#IRS)', '#거래소 에']),
        ):
            source = story(title, article_text=body, _source_kind='article_body')
            self.assertEqual(ed._is_hard_blocked(source), (False, ''))
            with patch.object(ed, '_rewrite_summary', return_value=body):
                caption = ed.build_message(source)
            for tag in tags:
                self.assertIn(tag, caption.split('🌐')[0])
            self.assertTrue(caption.endswith(' '.join(ed.FIXED_FOOTER_TAGS)))
            self.assertEqual(caption.count('#BTC'), 1)
            self.assertEqual(caption.count('#비트코인'), 1)
            for invalid in (dict(article_text='오늘의 뉴스입니다.'), dict(article_text=title),
                            dict(_source_kind='rss_description'), dict(_source_kind='title_only')):
                self.assertIn('원문', ed._is_hard_blocked(dict(source, **invalid))[1])

    def test_both_timestamps_and_missing_timezone(self):
        for title in (SBI, IRS):
            for key in ('pub', 'page_published_at'):
                for when in (inst.ENABLED_AT.isoformat(), '2026-12-25T17:37:18+04:00', '2026-12-25T20:00:00'):
                    self.assertTrue(ed._is_hard_blocked(story(title, **{key: when}))[0])
            self.assertTrue(ed._is_hard_blocked(story(title, pub=''))[0])

    def test_domestic_feeds_stay_economy_only(self):
        self.assertTrue(sources.domestic_economy('재경부, 내년 개인투자용 국채 3조원+α 수준 발행'))
        for title in (IRS, SBI, '재경부 개인투자용 국채 3조원 발행 앞두고 금리 전망',
                      '재경부 개인투자용 국채 3조원 발행, 청약 전략'):
            self.assertFalse(sources.domestic_economy(title))

    def test_no_general_market_or_rumor_exception(self):
        for headline in (
            SBI + ' 루머', SBI + ' 주가 급등', '지분 49% 인수 추진하는 부동산 거래소',
            '코인 투자자, 거래소에서 매도 급증', '미국 국세청 코인 투자자 절세법',
            'Coinbase may have lost funds in a hack', 'Binance Wallet launches $1 million giveaway',
            '거래소 보안 사고 연간 손실 통계', '비트코인 가격 상승에 따른 세금 전망',
            '재경부 국채 발행에 금리 상승', '경찰, 일반 지갑 도난 피해금 회수',
        ):
            self.assertFalse(inst.scope(headline), headline)
        for title in (SBI, IRS):
            self.assertIn('금지', ed._is_hard_blocked(story(title, url='https://www.blockmedia.co.kr/a'))[1])
            self.assertIn('금지', ed._is_hard_blocked(story(title, article_text='블록미디어에 따르면'))[1])

    def test_same_source_held_without_model_and_no_image_fallback(self):
        for title, caption in ((SBI, STAKE_BODY), (IRS, TAX_BODY)):
            candidate = story(title)
            history = {'old': dict(candidate, summary=caption)}
            self.assertTrue(channel.already_linked(candidate, {}, history))
            model = Mock(side_effect=AssertionError('unnecessary review'))
            self.assertEqual(review_event(candidate, caption, history, model)['status'], 'duplicate')
            image, _ = select_image(candidate, caption, None, None, fetch=lambda *args: b'', review=model)
            self.assertIsNone(image)
            model.assert_not_called()

    def test_update_requires_new_action_and_support(self):
        candidate = {'title': '기존 거래 서비스', 'summary': '은행이 법인 계좌로 거래 대상을 확대함'}
        result = {'independent_new_action': True, 'candidate_evidence': '법인 계좌로 거래 대상을 확대함'}
        self.assertTrue(valid_update_evidence(result, candidate))
        self.assertFalse(valid_update_evidence(dict(result, independent_new_action=False), candidate))
        self.assertFalse(valid_update_evidence(dict(result, candidate_evidence='일반 고객 대상 신규 거래 출시'), candidate))
