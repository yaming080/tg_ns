import re
import unittest
from contextlib import redirect_stdout
from datetime import datetime, timedelta, timezone
from io import StringIO
from unittest.mock import patch

import doorinews_editor as ed
import news_exchange_events as industry
import news_policy_events as events
from news_quality import valid_caption

WHEN = max(datetime.now(timezone.utc), industry.ENABLED_AT + timedelta(minutes=1)).isoformat()
OLD = industry.ENABLED_AT.isoformat()
RULE = '가나, 내년 디지털자산 사업자 허가제 도입'
MOVE = '바이낸스, 내년 1월부터 부탄 소재 법인에 이용자 이전'
MINING = '日 도쿄전력, 비트코인 채굴 자회사 매각…설립 4년 만'
FROZEN = '바이비트, 코인베이스 해킹 관련 자금 60만달러 동결'
CASES = {
    RULE: (industry.LICENSING, '가나 중앙은행은 내년 디지털자산 사업자 허가제 도입을 추진한다고 밝혔다.'),
    MOVE: (industry.TRANSFER, '바이낸스가 약관에서 일부 이용자의 계약 주체를 부탄 법인으로 변경한다고 공지했다.'),
    MINING: (industry.MINING, '도쿄전력이 비트코인 채굴 자회사 애자일에너지X의 지분 전량을 매각했다고 발표했다.'),
    FROZEN: (industry.FREEZE, '조사자는 바이비트가 코인베이스 해킹 자금 60만달러를 동결했다고 밝혔다. '
             '해커와 연관된 지갑에서 거래소로 입금된 내역도 있다고 설명했다.'),
}


def article(title, **kwargs):
    return dict(dict(title=title, pub=WHEN, url='https://bloomingbit.io/feed/news/example'), **kwargs)


def enriched(title, **kwargs):
    return dict(article(title, article_text=CASES[title][1], _source_kind='article_body',
                        page_published_at=WHEN), **kwargs)


class ExchangeEventTests(unittest.TestCase):
    def test_real_headline_patterns_and_full_evidence(self):
        for title, (kind, _) in CASES.items():
            with self.subTest(title=title), redirect_stdout(StringIO()):
                self.assertEqual(events.scope(title), kind)
                self.assertTrue(ed.matches_keywords(article(title), [], [], []))
                self.assertEqual(ed._is_hard_blocked(enriched(title)), (False, ''))
                self.assertIn(events.NOTES[kind], ed._scope_guidance(title))

    def test_english_and_other_subjects(self):
        for title, kind in (
            ('Ghana introduces licensing rules for digital asset providers', industry.LICENSING),
            ('다른 정부, 가상자산 사업자 등록제 시행', industry.LICENSING),
            ('Binance moves users to Bhutan entity in January', industry.TRANSFER),
            ('크라켄, 고객 계약 법인 변경', industry.TRANSFER),
            ('TEPCO sells Bitcoin mining subsidiary', industry.MINING),
            ('Rival exchange Bybit helps freeze Coinbase exploit funds, investigator says', industry.FREEZE),
        ):
            with self.subTest(title=title):
                self.assertEqual(events.scope(title), kind)

    def test_no_backlog_missing_source_or_banned_material(self):
        for title in CASES:
            with self.subTest(title=title):
                for row in (article(title, pub=OLD), article(title, pub=''), enriched(title, page_published_at=OLD),
                            enriched(title, _source_kind='rss_description'), enriched(title, _source_kind='title_only'),
                            enriched(title, article_text='근거가 없는 글'), enriched(title, article_text=title),
                            enriched(title, url='https://www.blockmedia.co.kr/news/3'),
                            enriched(title, article_text=CASES[title][1]+' 디센터 인용'),
                            enriched(title, article_text=CASES[title][1]+' Sponsored content')):
                    self.assertTrue(ed._is_hard_blocked(row)[0], row)

    def test_non_events_and_speculation(self):
        for title in ('일본 채굴 자회사, 비트코인 보유량 발표', '비트코인 채굴 자회사 매각설',
                      '일본 채굴 자회사가 보유 비트코인 매각', 'TEPCO mining subsidiary sells 50 BTC',
                      '바이낸스 이용자 자산 이전', '바이낸스, 부탄 법인 허가 취득',
                      '가나, 금광 사업자 허가제 도입', '코인베이스 해킹 피해액 60만달러',
                      '바이비트 해킹 피해자 자금 동결 요청', '해킹 관련 지갑에 자금 이동',
                      'TEPCO Bitcoin mining subsidiary sale rumor', 'Bybit could freeze Coinbase hack funds',
                      '비트코인 채굴 자회사 매각 후 주가 급등', '바이낸스 계약 법인 변경 가입 추천'):
            with self.subTest(title=title):
                self.assertFalse(events.scope(title))

    def test_uncertain_wallet_transfer_is_not_a_freeze(self):
        for body in (
            '바이비트가 코인베이스 해킹 관련 자금 60만달러 동결을 요청했다고 밝혔다.',
            '업비트가 코인베이스 해킹 관련 자금 60만달러를 동결했다고 밝혔다.',
            '바이비트가 코인베이스 해킹 관련 자금을 동결했다고 밝혔다.',
            '바이비트가 코인베이스 해킹 관련 자금 60만달러를 동결했다.',
            '바이비트는 코인베이스 해킹 자금 60만달러를 동결한 적이 없다고 밝혔다.',
        ):
            self.assertTrue(ed._is_hard_blocked(enriched(FROZEN, article_text=body))[0])
        with patch.object(ed, '_rewrite_summary', return_value='바이비트가 해커 관련 지갑에서 입금된 자금을 추적함'):
            self.assertFalse(ed.build_message(enriched(FROZEN)))
        self.assertTrue(ed._is_hard_blocked(article('코인베이스 관련 지갑으로 자금 입금'))[0])

    def test_actual_tags_and_footer(self):
        for title, body, tags in (
            (RULE, '가나 중앙은행이 내년 디지털자산 사업자 허가제 도입을 추진함', ('#가나', '#디지털자산', '#허가제')),
            (MOVE, '바이낸스가 일부 이용자의 계약 주체를 부탄 법인으로 변경함', ('#바이낸스 가', '#부탄')),
            (MINING, '도쿄전력이 #비트코인 채굴 자회사 애자일에너지X 지분을 매각함', ('#도쿄전력 이', '#채굴', '#자회사', '애자일에너지X')),
            (FROZEN, '바이비트가 코인베이스 해킹 자금 60만달러를 동결했다고 조사자가 밝힘', ('#바이비트 가', '#코인베이스')),
        ):
            with self.subTest(title=title), patch.object(ed, '_rewrite_summary', return_value=body):
                caption = ed.build_message(enriched(title))
                self.assertTrue(valid_caption(caption))
                main = caption.partition('🌐')[0]
                for tag in tags:
                    self.assertIn(tag, main)
                self.assertNotRegex(main, r'#(?:BTC|비트코인|X)\b')
                self.assertTrue(caption.endswith(' '.join(ed.FIXED_FOOTER_TAGS)))
                labels = re.findall(r'#\w+', caption.casefold())
                self.assertEqual(len(labels), len(set(labels)))

    def test_channel_and_state_reposts_vs_new_steps(self):
        for title, translated in (
            (RULE, 'Ghana to introduce licensing for digital asset providers in 2027'),
            (MOVE, '#바이낸스 가 1월부터 이용자 계약을 #부탄 법인으로 이전'),
            (MINING, 'TEPCO sells Bitcoin mining subsidiary'),
            (FROZEN, 'Bybit freezes $600K in Coinbase hack funds'),
        ):
            prior = {'a': {'title': translated, 'ts': WHEN}}
            self.assertTrue(events.repeated_announcement(article(title), prior), title)
            self.assertTrue(events.repeated_announcement(article(title), {}, prior), title)
        no_amount = article('Rival exchange Bybit helps freeze Coinbase exploit funds, investigator says')
        team = {'channel/2': {'title': '#바이비트, #코인베이스 #해킹 관련 자금 60만달러 #동결.', 'ts': WHEN}}
        self.assertFalse(events.repeated_announcement(no_amount, {}, team))
        self.assertTrue(events.repeated_announcement(no_amount, {}, team, '조사자에 따르면 약 60만달러 동결'))
        self.assertFalse(events.repeated_announcement(no_amount, {}, team, '추가 동결 규모는 70만달러'))
        self.assertFalse(events.repeated_announcement(article('바이낸스 부탄 사업 신규 승인'), {'a': article(MOVE, ts=WHEN)}))
        for title in ('바이낸스 부탄 사업 신규 승인', '바이비트, 코인베이스 해킹 자금 60만달러 추가 동결',
                      '코인베이스 해킹 발생', '바이비트, 코인베이스 해킹 자금 60만달러 반환 완료'):
            self.assertFalse(events.repeated_announcement(article(title), {'a': article(FROZEN, ts=WHEN)}))
