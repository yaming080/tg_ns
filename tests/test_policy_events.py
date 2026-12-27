import re
import unittest
from contextlib import redirect_stdout
from datetime import datetime, timedelta, timezone
from io import StringIO
from unittest.mock import Mock, patch

import doorinews_editor as ed
import news_policy_events as events
import news_quality as quality
import news_sources as sources
from news_images import select_image

PUBLISHED = max(datetime.now(timezone.utc), events.ENABLED_AT + timedelta(minutes=4))
TIME = PUBLISHED.isoformat()
LAW = 'Emmer Revives Blockchain Bill to Protect Noncustodial Crypto Developers'
INDEX = '日 도쿄 근원물가 3.1% 상승…18개월 만에 최고치·추가 금리 인상 가능성↑'
PAY = 'South Korea sets a 2027 target for stablecoin payments as hospitals test them'
VOTE = 'Cardano opens constitutional vote on 15 network settings ahead of Dijkstra upgrade'
KOREAN_VOTE = '에이다, 대규모 업그레이드 앞두고 거버넌스 개편 추진'
CLOSE = '21Shares, ProShares pull eight crypto ETFs from US market'
NOTICE = 'WalletConnect reports data breach and warns users about phishing'
GUARANTEE = '[머니브리핑] 새해부터 1주택자 전세대출 조인다⋯실거주 이력 따져야'
RETRACT = "Fidelity's Timmer Admits He Got Bitcoin's Bear Market Wrong"

ITEMS = {
    LAW: (events.BILL, 'Rep. Tom Emmer plans to reintroduce a blockchain bill in Congress. '
          'It protects developers who never hold customer assets. Earlier coverage mentioned the CLARITY Act.'),
    INDEX: (events.PRICES, '도쿄의 신선식품 제외 근원 소비자물가지수는 전년 동월 대비 3.1% 상승했다. 금리 인상 가능성도 제기됐다.'),
    PAY: (events.PAYMENTS, 'The South Korean government plans to revise its foreign exchange law '
          'for cross-border stablecoin payments in 2027. A bank tested hospital payments.'),
    VOTE: (events.VOTE, 'Cardano opened voting on a constitutional amendment ahead of the Dijkstra upgrade.'),
    KOREAN_VOTE: (events.VOTE, '카르다노가 다익스트라 업그레이드를 앞두고 거버넌스 개정안을 제출하고 투표를 요청했다.'),
    CLOSE: (events.CLOSURE, 'ProShares and 21Shares will close eight crypto ETFs. Trading ends on January 4. '
            'In other news spot Bitcoin ETFs recorded inflows last month.'),
    NOTICE: (events.NOTICE, 'WalletConnect disclosed a data breach affecting personal details of Pay users.'),
    GUARANTEE: (events.GUARANTEE, '금융위원회가 1월 1일부터 실거주 이력이 없는 1주택자의 전세대출 보증 제한을 확대한다.'),
    RETRACT: (events.CORRECTION, 'Fidelity strategist Timmer said he got the Bitcoin bear market bottom wrong.'),
}


def article(title, **kwargs):
    return dict({'title': title, 'url': 'https://crypto.news/news-example/', 'pub': TIME}, **kwargs)


def enriched(title, **kwargs):
    return article(title, **dict({'article_text': ITEMS[title][1], 'page_published_at': TIME,
                                 '_source_kind': 'article_body'}, **kwargs))


class PolicyEventTests(unittest.TestCase):
    def test_title_and_article_replay(self):
        for title, (kind, _) in ITEMS.items():
            with self.subTest(title=title), redirect_stdout(StringIO()):
                self.assertEqual(events.scope(title), kind)
                self.assertEqual(quality.channel_scope_reason(article(title)), kind)
                self.assertTrue(ed.matches_keywords(article(title), [], [], []))
                self.assertEqual(ed._is_hard_blocked(enriched(title)), (False, ''))
                self.assertIn(events.NOTES[kind], ed._scope_guidance(title))

    def test_translated_and_new_subjects(self):
        for title, kind in (
            ('美 상원의원, 가상자산 개발자 보호 법안 재발의 추진', events.BILL),
            ('Senators refile digital asset custody bill in Congress', events.BILL),
            ('미국 11월 소비자물가 전년 대비 2.7% 상승…금리 전망은 엇갈려', events.PRICES),
            ('미국 CPI 전년 대비 2.6% 상승, 예상치 밑돌아', events.PRICES),
            ('일본 도쿄 근원물가, 전년 동월 대비 3.1% 올라…기준금리 인상 가능성', events.PRICES),
            ('Japan core CPI rose 2.5% year-on-year in November', events.PRICES),
            ('정부, 국경 간 스테이블코인 거래 제도화 추진', events.PAYMENTS),
            ('은행, 외국인 환자 스테이블코인 진료비 결제 실증', events.PAYMENTS),
            ('이더리움, 프로토콜 수수료 개정안 투표 시작', events.VOTE),
            ('XRPL validators begin vote on network fee amendment', events.VOTE),
            ('피델리티, 비트코인 ETF 거래 종료 공시', events.CLOSURE),
            ('메타마스크, 이용자 개인정보 유출 확인', events.NOTICE),
        ):
            with self.subTest(title=title):
                self.assertEqual(events.scope(title), kind)

    def test_no_replay_or_source_shortcut(self):
        for title in ITEMS:
            with self.subTest(title=title):
                for attr in ('pub', 'page_published_at'):
                    for when in (events.ENABLED_AT.isoformat(), '2026-12-25T18:00:00+04:00', '2026-12-26T09:38:00'):
                        self.assertTrue(ed._is_hard_blocked(enriched(title, **{attr: when}))[0])
                self.assertTrue(ed._is_hard_blocked(article(title, pub=''))[0])
                for changes in (dict(_source_kind='rss_description'), dict(_source_kind='title_only'),
                                dict(article_text=title), dict(article_text=''), dict(article_text='전혀 다른 내용')):
                    self.assertTrue(ed._is_hard_blocked(enriched(title, **changes))[0])

    def test_fact_must_support_headline(self):
        for title, text in (
            (LAW, 'A blogger asked Congress to consider a blockchain bill.'),
            (INDEX, '도쿄의 근원 소비자물가는 지난해보다 3.1% 상승할 것으로 예상됐다.'),
            (INDEX, '도쿄의 근원 소비자물가는 전년 대비 2.8% 상승했다.'),
            (INDEX, '미국의 근원 소비자물가는 전년 대비 3.1% 상승했다.'),
            (INDEX, '도쿄 근원 소비자물가는 전년 대비 2.6% 상승했다. 일본은행의 기준금리는 3.1%다.'),
            (PAY, 'A commentator thinks stablecoin payments should be commonplace in private hospitals.'),
            (VOTE, 'Cardano governance changes are pending ahead of a possible upgrade.'),
            (CLOSE, 'ProShares filed a new ETF after a week of outflows.'),
            (NOTICE, 'A blogger complains about phishing.'),
            (GUARANTEE, '개별 은행의 전세대출 금리 조건을 비교한다.'),
            (RETRACT, 'A new Fidelity outlook for Bitcoin is available.'),
        ):
            with self.subTest(title=title, body=text):
                self.assertTrue(ed._is_hard_blocked(enriched(title, article_text=text))[0])

    def test_forecasts_trade_flows_promos_are_not_new_categories(self):
        for title in (
            '도쿄 근원물가 3.1% 상승 전망', '미국 1월 CPI 발표 앞두고 비트코인 가격 급등',
            '일본 도쿄 근원물가 3.1% 상승했을 듯', '미국 CPI 3.1% 상승 유력',
            'ProShares Bitcoin ETF closes Friday in the red',
            'Tokyo core CPI expected to rise 3.1%', '일본 물가 상승에 3.1% 금리 인상 가능성',
            '日 도쿄 근원물가 발표 앞두고 국채 금리 3.1% 상승', '미국 CPI 2.8% 예상, 코스피 반등',
            '블록체인 개발자 보호법 재발의 루머', 'Crypto bill could return to Congress',
            'Cardano may vote on governance upgrade', 'ADA price prediction ahead of Dijkstra governance vote',
            '커뮤니티 인기투표 1위 코인', '비대상 코인의 거버넌스 개정 투표 시작',
            'Stablecoin payments pilot giveaway', '스테이블코인 결제 관련주 급등',
            'ProShares Bitcoin ETFs close week with outflows', '21Shares pulls in $1M in weekly Bitcoin ETF inflows',
            '피델리티, 비트코인 ETF 순유출 증가', 'Fidelity predicts a Bitcoin bottom',
            '전세대출 금리 비교', '은행 특판, 전세대출 보증 한도 변경', '일반 지갑 탈취 루머',
        ):
            with self.subTest(title=title):
                self.assertFalse(events.scope(title))

    def test_domestic_sources_do_not_expand_to_international_or_coin_news(self):
        self.assertTrue(sources.domestic_economy(GUARANTEE))
        for title in (LAW, INDEX, PAY, VOTE, CLOSE, NOTICE, RETRACT):
            self.assertFalse(sources.domestic_economy(title))

    def test_prohibited_sources_disclosures_and_missing_images(self):
        for title in ITEMS:
            with self.subTest(title=title):
                for url in ('https://www.blockmedia.co.kr/a', 'https://decenter.kr/x'):
                    self.assertIn('금지', ed._is_hard_blocked(article(title, url=url))[1])
                for added in (' 코인데스크코리아 인용', ' 디센터 기사', ' Sponsored content'):
                    self.assertTrue(ed._is_hard_blocked(enriched(title, article_text=ITEMS[title][1]+added))[0])
        review = Mock(side_effect=AssertionError('no image should reach the paid reviewer'))
        image, _ = select_image(article(INDEX), '물가 발표', None, None, fetch=lambda *a: b'', review=review)
        self.assertIsNone(image)
        review.assert_not_called()

    def test_actual_caption_and_tag_boundaries(self):
        for title, body, tags in (
            (LAW, '미국 톰 에머 하원의원이 블록체인 개발자 보호 법안을 재발의할 계획',
             ('#미국', '#톰에머', '#블록체인')),
            (INDEX, '일본 도쿄의 근원소비자물가지수가 전년 대비 3.1% 상승함',
             ('#일본', '#도쿄 의', '#근원소비자물가지수 가')),
            (PAY, '한국 정부가 스테이블코인 해외송금과 무역대금 결제를 위해 외국환거래법 개정을 추진함',
             ('#한국', '#스테이블코인', '#해외송금 과', '#외국환거래법')),
            (VOTE, '카르다노가 다익스트라 업그레이드 전 거버넌스 개정안 투표를 시작함',
             ('#카르다노 가', '#다익스트라', '#거버넌스')),
            (NOTICE, '월렛커넥트가 개인정보 유출을 확인하고 피싱 주의를 당부함',
             ('#월렛커넥트 가', '#개인정보', '#피싱')),
            (RETRACT, '피델리티 주리엔 팀머가 #비트코인 약세장 저점 판단이 틀렸다고 인정함',
             ('#피델리티', '#주리엔팀머 가')),
        ):
            with self.subTest(title=title), patch.object(ed, '_rewrite_summary', return_value=body):
                caption = ed.build_message(enriched(title))
                self.assertTrue(quality.valid_caption(caption))
                main = caption.partition('🌐')[0]
                for tag in tags:
                    self.assertIn(tag, main)
                self.assertNotIn('클래리티', caption)
                self.assertNotIn('#BTC', main)
                self.assertNotIn('#비트코인', main)
                self.assertTrue(caption.endswith(' '.join(ed.FIXED_FOOTER_TAGS)))
                links = re.findall(r'#\w+', caption.casefold())
                self.assertEqual(len(links), len(set(links)))

    def test_no_duplicate_review_or_repeat_on_translation(self):
        for title, old in (
            (LAW, '#톰에머, 차기 의회에서 #블록체인 법안 재발의 계획'),
            (INDEX, '도쿄 12월 근원소비자물가 전년 동월 대비 3.1% 상승'),
            (PAY, '#한국 정부, 스테이블코인 국경 간 결제 제도화 추진'),
            (VOTE, '카르다노 다익스트라 거버넌스 개정안 투표 개시'),
            ('바이낸스 월렛, 100만달러 규모 이용자 보호 프로그램 출시…브리지 해킹 피해 보전',
             '바이낸스, 크로스체인 해킹 피해 지원 나선다…100만달러 투입'),
            ('HMRC Crypto Tax Deadline: UK Exchanges Need a Self-Certificate for Every Pre-Existing User by Dec. 31',
             '영국, 가상자산 세무정보 미제출 시 거래·출금 제한 가능…31일 마감'),
        ):
            with self.subTest(title=title), patch.object(ed, '_call_openai', side_effect=AssertionError('unneeded paid review')):
                prior = {'channel/1': dict(title=old, ts=TIME, url='https://other.example/1')}
                story = article(title, _channel_history=prior)
                self.assertTrue(events.repeated_announcement(story, {}, prior))
                self.assertEqual(ed.review_article_event(story, '뉴스 본문', {})['status'], 'duplicate')
        # A vague headline becomes a known repeat only after the summary identifies the upgrade.
        prior = {'first': dict(title=VOTE, ts=TIME, url='https://example.org/first')}
        self.assertFalse(events.repeated_announcement(article(KOREAN_VOTE), prior))
        self.assertTrue(events.repeated_announcement(article(KOREAN_VOTE), prior,
                                                     summary='카르다노 다익스트라 거버넌스 개정안 투표 시작'))

    def test_different_decision_or_period_requires_separate_review(self):
        for title, old in (
            (PAY, 'South Korea’s Kbank partners with SBI Holdings for stablecoin remittance system'),
            (INDEX, '일본 도쿄 근원물가 2.8% 상승'),
            (INDEX, '일본 전국 근원물가 3.1% 상승'),
            (LAW, 'Emmer reintroduces blockchain bill in House'),
            (VOTE, 'Cardano approves Dijkstra constitutional amendment'),
            (VOTE, 'Cardano upgrade: voting opens on a different project'),
            ('영국, 가상자산 세무정보 제출 마감 1월 31일로 연장', '영국 세무정보 12월 31일 마감'),
        ):
            with self.subTest(title=title):
                self.assertFalse(events.repeated_announcement(article(title), {'x': dict(title=old, ts=TIME)}))

    def test_policy_pilot_and_index_cannot_substitute_other_evidence(self):
        for title, text in (
            (PAY, 'A bank tested stablecoin payments with hospital patients.'),
            (PAY, 'The government plans to revise rules for stablecoin payments.'),
            ('미국 12월 근원 소비자물가 3.1% 상승', '일본 근원 소비자물가는 전년 대비 3.1% 상승했다.'),
            (INDEX, '도쿄 근원물가는 전년 대비 3.1% 하락했다.'),
            (INDEX, '도쿄 근원물가는 전년 대비 2.9% 상승했다. 소비자물가지수는 3.1% 상승했다.'),
            (INDEX, '도쿄 근원 소비자물가는 전년에 비해 3.1% 상승할 것으로 보인다.'),
        ):
            with self.subTest(title=title):
                self.assertTrue(events.evidence_reason(events.scope(title), article(title, article_text=text)))

    def test_other_events_and_updated_phases_are_not_collapsed(self):
        prior = {'x': dict(title=CLOSE, ts=TIME)}
        self.assertTrue(events.repeated_announcement(article('21Shares, ProShares to close eight US crypto ETFs in January 2027'), prior))
        self.assertFalse(events.repeated_announcement(article('21Shares, ProShares to close two Bitcoin ETFs'), prior))
        prior = {'x': dict(title=VOTE, ts=TIME)}
        self.assertFalse(events.repeated_announcement(article('Cardano opens Dijkstra mainnet activation vote'), prior))
        prior = {'x': dict(title=LAW, ts=TIME)}
        self.assertFalse(events.repeated_announcement(article(LAW, pub=(PUBLISHED + timedelta(days=4)).isoformat()), prior))

    def test_proof_failure_precedes_paid_call_and_cache(self):
        for title in (LAW, INDEX, PAY, VOTE):
            with self.subTest(title=title), patch.dict(ed._RUNTIME, {'get_best_source_text': lambda story: 'No match in the article body.'}), \
                    patch.object(ed, '_call_openai', side_effect=AssertionError('unsupported source')), \
                    patch('news_review_cache.content_result', side_effect=AssertionError('unsupported cache reuse')), \
                    redirect_stdout(StringIO()):
                self.assertEqual(ed.build_message(article(title)), '')

    def test_support_and_reporting_language_needs_real_action(self):
        samples = (
            ('바이낸스 월렛, 100만달러 규모 이용자 보호 프로그램 출시…브리지 해킹 피해 보전',
             '바이낸스 월렛은 해킹 피해 지원을 위해 100만달러 규모의 보호 프로그램을 마련했다.'),
            ('HMRC Crypto Tax Deadline: UK Exchanges Need a Self-Certificate for Every Pre-Existing User by Dec. 31',
             'HMRC tax reporting rules require exchanges to obtain a self-certificate for cryptoasset users by the deadline.'),
        )
        for title, body in samples:
            with self.subTest(title=title):
                self.assertEqual(ed._is_hard_blocked(article(title, article_text=body, _source_kind='article_body')), (False, ''))
                self.assertTrue(ed._is_hard_blocked(article(title, article_text='Same topic but no announcement.'))[0])

    def test_source_must_confirm_the_network_and_the_release_period(self):
        for title, body in (
            (VOTE, 'Ethereum opened a constitutional vote on protocol settings ahead of its upgrade.'),
            ('도쿄 12월 근원물가 전년 대비 3.1% 상승', '일본 도쿄의 11월 근원물가는 전년 대비 3.1% 상승했다.'),
            ('미국 소비자물가 전년 대비 3.1% 상승', '미국 소비자물가는 전월 대비 3.1% 상승했다.'),
            ('미국 소비자물가 전년 대비 3.1% 상승', '미국 소비자물가는 전년 대비 2.1% 상승해 기준금리 3.1%를 밑돌았다.'),
            ('미국 근원소비자물가 전년 대비 3.1% 상승',
             '미국 근원소비자물가는 전년 대비 2.9% 상승했다. 유로존 근원소비자물가는 전년 대비 3.1% 상승했다.'),
        ):
            with self.subTest(title=title, body=body):
                self.assertTrue(events.evidence_reason(events.scope(title), article(title, article_text=body)))

    def test_translation_and_reported_print_with_expectations(self):
        for title, body in (
            ('미국 CPI 2.6% 상승…예상치 하회', '미국 소비자 물가가 전년 대비 2.60% 상승해 예상치를 밑돌았다.'),
            ('Tokyo core CPI rises 2.8% in May', 'Tokyo core CPI rose 2.8% year-on-year in May.'),
            (VOTE, ITEMS[KOREAN_VOTE][1]),
            ('미 하원, 비수탁형 블록체인 개발자 보호법 재발의 추진', '미국 하원의원이 블록체인 개발자 보호법을 재발의할 계획이다.'),
            ('Emmer says he will reintroduce a crypto bill', ITEMS[LAW][1]),
        ):
            with self.subTest(title=title):
                kind = events.scope(title)
                self.assertTrue(kind)
                self.assertEqual(events.evidence_reason(kind, article(title, article_text=body)), '')

    def test_identical_percentages_are_not_enough_to_skip_a_new_release(self):
        previous = {'x': dict(title='일본 도쿄 11월 근원물가 전년 대비 3.1% 상승', ts=TIME)}
        for headline in ('도쿄 12월 근원물가 전년 대비 3.1% 상승', '도쿄 11월 근원물가 전년 대비 3.1% 하락'):
            self.assertFalse(events.repeated_announcement(article(headline), previous))
        self.assertTrue(events.repeated_announcement(article('Tokyo core CPI up 3.10% in November'), previous))
