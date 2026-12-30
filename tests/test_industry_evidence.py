import re
import unittest
from contextlib import redirect_stdout
from datetime import datetime, timedelta, timezone
from io import StringIO
from unittest.mock import Mock, patch

import doorinews_editor as editor
import news_industry_evidence as industry
import news_policy_events as events
import news_quality as quality
from news_publication import prepare_publication


SIZE = '글로벌 RWA 시장 400억弗 돌파…1년새 두 배 가까이 성장'
VIEW = 'Scaramucci explains how Bitcoin adjusts to changes in mining'
OUTLOOK = 'Solana co-founder shares predictions for 2027: no Fed rate cuts and $1 trillion for stablecoins'
SECOND = 'Solana co-founder predicts no Fed pivot in 2027, maintains $1 trillion stablecoin forecast'
BODY = {
    SIZE: '올해 실물연계자산(RWA) 시장이 성장했다. 크립토랭크에 따르면 연말 기준 RWA 시장 규모는 429억달러로 집계됐다.',
    VIEW: 'Bitcoin mining is changing. Miners that stay online benefit, according to SkyBridge founder Anthony Scaramucci.',
    OUTLOOK: 'Solana co-founder Anatoly Yakovenko does not expect the Federal Reserve to cut rates. '
             'His $1 trillion forecast for stablecoins remains in place.',
}
TEXT = {
    SIZE: '크립토랭크 집계에 따르면 실물연계자산(RWA) 시장 규모가 올해 429억 달러를 기록함',
    VIEW: '스카이브릿지캐피털 창업자 앤서니 스카라무치, 비트코인 채굴 난이도 조정의 효과를 설명함',
    OUTLOOK: '솔라나 공동창업자 아나톨리 야코벤코, 연준의 금리 인하 가능성을 낮게 평가함\n\n'
             '스테이블코인 시장 규모가 1조 달러가 될 것이라는 전망을 유지함',
}


class IndustryEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime.now(timezone.utc)
        self.enterContext(patch.object(industry, 'ENABLED_AT', self.now - timedelta(minutes=20)))
        self.enterContext(redirect_stdout(StringIO()))

    def row(self, title, **fields):
        return dict({'title': title, 'url': 'https://crypto.news/sample/', 'pub': self.now.isoformat()}, **fields)

    def full(self, title, body=None, **fields):
        return self.row(title, article_text=BODY[title] if body is None else body,
                        **dict({'_source_kind': 'article_body'}, **fields))

    def render(self, title, text):
        with patch.object(editor, '_rewrite_summary', return_value=text):
            return editor.build_message(self.full(title))

    def test_sources_and_bilingual_variants(self):
        other = (
            ('토큰화 국채 시장 규모 올 들어 150억 달러 돌파', industry.SIZE,
             '올해 토큰화 국채 시장 규모가 150억 달러를 넘어섰다고 집계 기관이 발표했다.'),
            ('Tokenized private credit market grew to $9B this year', industry.SIZE,
             'According to a research report, the tokenized private credit market grew to $9 billion this year.'),
            ('Global RWA market grows 89% in a year', industry.SIZE,
             'According to CryptoRank, the global RWA market grew to $42.9 billion in a year.'),
            ('토큰화 펀드 시장 올해 2배 성장', industry.SIZE,
             '운용사 집계에 따르면 올해 토큰화 펀드 시장 규모는 8억 달러를 기록했다.'),
            ('Armstrong explains Bitcoin custody changes', industry.EXPLANATION,
             'Brian Armstrong explained why custody is changing for Bitcoin holders.'),
            ('아르도이노, 스테이블코인 결제 확대 배경 설명', industry.EXPLANATION,
             '파올로 아르도이노는 스테이블코인 결제 시스템의 도입 이유를 설명했다.'),
            ('Citi projects stablecoin market could reach $3 trillion by 2030', industry.OUTLOOK,
             'Citi research projects that the stablecoin market could reach $3 trillion by 2030.'),
            ('Tether CEO expects the stablecoin market to reach $2T by 2030', industry.OUTLOOK,
             'Tether CEO Paolo Ardoino expects the stablecoin market to reach $2 trillion by 2030.'),
            (SECOND, industry.OUTLOOK, 'Solana co-founder Anatoly Yakovenko maintains a $1 trillion stablecoin forecast.'),
        )
        for title, kind, body in (*zip(BODY, (industry.SIZE, industry.EXPLANATION, industry.OUTLOOK), BODY.values()), *other):
            with self.subTest(title=title):
                self.assertEqual(quality.primary_policy_event(self.row(title)), kind)
                self.assertIn(industry.NOTES[kind], editor._scope_guidance(title))
                self.assertTrue(editor.matches_keywords(self.row(title), [], [], []))
                row = self.full(title, body)
                self.assertTrue(editor.matches_keywords(row, [], [], []), editor._is_hard_blocked(row))
                self.assertTrue(quality.limited_rollout(row))

    def test_real_source_and_same_actor_or_sector_are_required(self):
        for title in BODY:
            for row in (self.full(title, ''), self.full(title, title),
                        self.full(title, _source_kind='rss_description'), self.full(title, _source_kind='title_only'),
                        self.full(title, 'A report on other industrial sectors was issued.')):
                self.assertTrue(editor._is_hard_blocked(row)[0])
        for title, bad in (
            (VIEW, 'Scaramucci explained Bitcoin mining difficulty.'),
            (VIEW, 'Brian Armstrong explained Bitcoin mining difficulty.'),
            (VIEW, 'Anthony Scaramucci explained Ethereum staking and network security.'),
            (VIEW, 'Anthony Scaramucci spoke at a concert. Another guest explained Bitcoin mining.'),
            (VIEW, 'A reporter says Anthony Scaramucci visited a film festival. Bitcoin mining fees are increasing.'),
            (VIEW, 'Anthony Scaramucci never said that Bitcoin mining was guaranteed.'),
            (SIZE, '크립토랭크에 따르면 내년 RWA 시장은 429억 달러로 커질 전망이다.'),
            (SIZE, '지난해 집계 결과 토큰화 주식 시장 규모가 500억 달러를 기록했다.'),
            (OUTLOOK, 'Solana co-founder expects a $1 trillion stablecoin market.'),
            (OUTLOOK, 'Solana co-founder Anatoly Yakovenko forecasts a $2 trillion stablecoin market.'),
            (OUTLOOK, 'Solana co-founder Anatoly Yakovenko forecasts $1 trillion for AI. Stablecoins were not discussed.'),
            (OUTLOOK, 'Tether CEO Paolo Ardoino expects the stablecoin market to hit $1 trillion.'),
        ):
            with self.subTest(body=bad):
                self.assertTrue(editor._is_hard_blocked(self.full(title, bad))[0])

    def test_market_calls_and_unrelated_affiliations_do_not_qualify(self):
        for title in (
            'Bitcoin analyst says stablecoin sector could reach $1 trillion',
            'Solana co-founder predicts no Fed pivot by next year',
            'Solana co-founder predicts SOL at $400 plus a $1T stablecoin market',
            'Citi forecasts 1 billion stablecoin users',
            'Scaramucci explains Bitcoin price action', 'Ardoino calls Bitcoin a buy',
            'Armstrong explains XRP hack shutdown', '비트코인 채굴자, 가격 상승 전망',
            'RWA market share jumps 40% to $2B', 'RWA market hits $40B in trading volume',
            'Ethereum’s Buterin warns of monopoly among AI labs',
            'Solana co-founder expects 70% odds of Fed cuts, $1T stablecoin market',
            '토큰화 채권 거래량 100억달러 돌파', '토큰화 펀드 시장 내년 300억 원 전망',
            '협찬 토큰화 채권 시장 12억달러 돌파', '미확인 RWA 시장 30억달러 돌파',
        ):
            with self.subTest(title=title):
                self.assertFalse(industry.scope(title))

    def test_blocked_publishers_and_timing_apply_to_all_three(self):
        old = industry.ENABLED_AT.isoformat()
        for title in BODY:
            for fields in ({'pub': old}, {'page_published_at': old}, {'pub': 'bad'}, {'pub': ''},
                           {'pub': (self.now + timedelta(hours=1)).isoformat()},
                           {'url': 'https://blockmedia.co.kr/test'}, {'desc': '코인데스크코리아 보도에 따르면'}):
                with self.subTest(title=title, fields=fields):
                    self.assertTrue(editor._is_hard_blocked(self.full(title, **fields))[0])
            with patch.object(industry, 'ENABLED_AT', self.now - timedelta(hours=6)):
                self.assertTrue(quality.policy_event_intake_reason(
                    self.row(title, pub=(self.now - timedelta(hours=3)).isoformat())))
            with patch.object(industry, 'ENABLED_AT', self.now - timedelta(days=2)):
                self.assertFalse(quality.limited_rollout(self.row(title)))

    def test_caption_source_amount_and_attribution(self):
        for title, text in (
            (SIZE, TEXT[SIZE].replace('429억', '500억')),
            (SIZE, TEXT[SIZE].replace('기록함', '기록할 전망')),
            (VIEW, TEXT[VIEW].replace('앤서니 스카라무치', '브라이언 암스트롱')),
            (VIEW, TEXT[VIEW].replace('비트코인', '이더리움')),
            (OUTLOOK, '솔라나 공동창업자 아나톨리 야코벤코, 스테이블코인 시장 1조 달러 돌파 발표'),
            (OUTLOOK, TEXT[OUTLOOK] + ' 비트코인 가격도 급등할 전망'),
            (OUTLOOK, TEXT[OUTLOOK] + ' 연준 금리 인하 확률은 60%'),
        ):
            with self.subTest(text=text):
                self.assertFalse(self.render(title, text))
        self.assertTrue(editor._summary_is_market_only('연준 금리 인하 가능성'))

    def test_body_has_clickable_tags_and_fixed_footer_once(self):
        for title, expected in ((SIZE, '#실물연계자산'), (VIEW, '#앤서니스카라무치'), (OUTLOOK, '#아나톨리야코벤코')):
            with self.subTest(title=title):
                message = self.render(title, TEXT[title])
                self.assertTrue(quality.valid_caption(message), message)
                body = message.partition('🌐')[0]
                self.assertIn(expected, body)
                self.assertNotRegex(body, r'#(?:비트코인|BTC)|\w#|#은\b')
                self.assertTrue(message.endswith(' '.join(editor.FIXED_FOOTER_TAGS)))
                tags = re.findall(r'#\w+', message.casefold())
                self.assertEqual(len(tags), len(set(tags)))
        with patch.object(editor, '_manual_translation_map', return_value={'은': '은'}):
            caption = self.render(SIZE, TEXT[SIZE] + '\n\n• 사모대출은 두 번째로 큰 비중을 차지함')
            self.assertIn('#사모대출', caption)
            self.assertNotRegex(caption, r'#은\b')

    def test_reprints_match_across_languages_and_material_changes_remain_reviewable(self):
        for first, repeat, different in (
            (SIZE, 'Global RWA market reaches $42.9 billion', '토큰화 채권 시장 올해 429억달러 돌파'),
            (VIEW, '스카라무치, 비트코인 채굴 난이도 조정 설명', '암스트롱, 비트코인 채굴 난이도 조정 설명'),
            (OUTLOOK, SECOND, SECOND.replace('$1 trillion', '$2 trillion')),
            (OUTLOOK, '야코벤코, 스테이블코인 시장 1조달러 전망', SECOND.replace('2027', '2028')),
        ):
            with self.subTest(title=first):
                posted = {'a': dict(title=first, summary=TEXT[first], ts=self.now.isoformat())}
                channel = {'b': dict(title=TEXT[first].splitlines()[0], summary=TEXT[first], ts=self.now.isoformat())}
                self.assertTrue(events.repeated_announcement(self.row(repeat), posted))
                self.assertTrue(events.repeated_announcement(self.row(repeat), {}, channel))
                self.assertFalse(events.repeated_announcement(self.row(different), posted))
                posted['a']['ts'] = (self.now - timedelta(hours=73)).isoformat()
                self.assertFalse(events.repeated_announcement(self.row(repeat), posted))

    def test_no_publication_without_image_or_after_duplicate_review(self):
        for title, text in TEXT.items():
            with patch.object(editor, '_rewrite_summary', return_value=text):
                for decision in ('duplicate', 'new'):
                    selector = Mock(return_value=(None, []))
                    out = prepare_publication(self.full(title), editor.build_message, None, 'mock',
                                              selector=selector, event_review=lambda _: {'status': decision})
                    self.assertEqual(out['status'], 'held')
                    if title == OUTLOOK:
                        # A Solana hashtag vetoes even an otherwise attributable
                        # view before either paid comparison or image selection.
                        self.assertIn('포트폴리오 외 SOL', out['reason'])
                        selector.assert_not_called()
                    else:
                        self.assertEqual(selector.call_count, int(decision == 'new'))
