import re
import unittest
from contextlib import redirect_stdout
from datetime import datetime, timezone
from io import StringIO
from unittest.mock import Mock, patch

import doorinews_editor as ed
import news_policy_events as events
import news_team_reports as reports
from news_publication import prepare_publication
from news_quality import valid_caption


NOW = datetime.now(timezone.utc).isoformat()
OLD = reports.ENABLED_AT.isoformat()
WALLET = '탠젬, 양자 내성 상황서 이더리움 거래 성공'
EQUITIES = '토큰화 주식 시장, 올해 6배 성장'
VIEW = '스트라이브 CEO "지금이 비트코인 역대 최고의 매수 기회"'
EN_VIEW = 'Bitcoin buying opportunity could be one of the best in history, says Strive CEO'
CASES = {
    WALLET: (reports.WALLET, '탠젬은 카드형 지갑에 양자내성암호를 적용해 이더리움 메인넷에서 거래를 완료했다.'),
    EQUITIES: (reports.EQUITIES, '코인게코 집계에 따르면 토큰화 주식 시가총액은 올해 5억 달러에서 30억 달러로 성장했다.'),
    VIEW: (reports.REACTION, '스트라이브의 매트 콜 최고경영자(CEO)는 지난 18일 인터뷰에서 금리 인상이 끝나면 '
           '비트코인 장기 매수 기회가 될 수 있다고 밝혔다. 200주 이동평균선도 언급했다.'),
    EN_VIEW: (reports.REACTION, 'Strive CEO Matt Cole said in an interview that Bitcoin could be a buying opportunity '
              'for long-term investors if rates stabilize. He discussed its moving average in passing.'),
}


def story(title, **kw):
    return dict(dict(title=title, pub=NOW, url='https://crypto.news/article/'), **kw)


def full(title, body=None, **kw):
    return dict(story(title, article_text=body if body is not None else CASES[title][1],
                      page_published_at=NOW, _source_kind='article_body'), **kw)


class TeamReportTests(unittest.TestCase):
    def test_original_headlines_and_body_reach_source_review(self):
        for title, (kind, _) in CASES.items():
            with self.subTest(title=title), redirect_stdout(StringIO()):
                self.assertEqual(events.scope(title), kind)
                self.assertTrue(ed.matches_keywords(story(title), [], [], []))
                self.assertEqual(ed._is_hard_blocked(full(title)), (False, ''))
                self.assertIn(reports.NOTES[kind], ed._scope_guidance(title))

    def test_other_brands_networks_periods_and_interviews(self):
        for title, body, kind in (
            ('Trezor completes a post-quantum Bitcoin transaction',
             'Trezor completed a post-quantum transaction with a wallet on Bitcoin mainnet.', reports.WALLET),
            ('Tokenized equities market grew 42% this year',
             'According to industry data, tokenized equities market cap grew from $1 billion to $1.42 billion this year.', reports.EQUITIES),
            ('토큰화된 미국 주식 시장, 2분기 23% 증가',
             '공식 통계에 따르면 토큰화된 미국 주식 시장 규모가 2분기 23% 증가한 31억 달러를 기록했다.', reports.EQUITIES),
            ('아담 백, 알트코인 비판…“복잡한 기술을 혁신으로 포장”',
             '아담 백은 인터뷰에서 알트코인 설계에 대한 우려를 밝혔다.', reports.REACTION),
            ('Coinbase CEO Brian Armstrong Says Decentralization Can Ease AI Fears',
             'Brian Armstrong said decentralization could ease concerns about AI.', reports.REACTION),
        ):
            with self.subTest(title=title):
                self.assertEqual(events.scope(title), kind)
                self.assertEqual(ed._is_hard_blocked(full(title, body)), (False, ''))

    def test_emerging_technology_and_industry_reactions(self):
        for title, body, kind in (
            ('비트코인 패스키 지갑, 첫 송금 성공',
             '새 패스키 지갑으로 비트코인 메인넷에서 첫 송금을 성공적으로 이뤄냈다.', reports.WALLET),
            ("저스틴 썬 '트론 기반 결제의 역할 중요'",
             '저스틴 선은 트론 기반 결제가 중요하다고 강조했다.', reports.REACTION),
            ('바이낸스 CEO, 스테이블코인 기준에 반응',
             '바이낸스의 리처드 텅 최고경영자는 스테이블코인 기준에 대한 지지를 밝혔다.', reports.REACTION),
            ('Ripple CEO responds to XRP custody decision',
             'Brad Garlinghouse, CEO of Ripple, said the XRP custody decision was welcome.', reports.REACTION),
            ('Jim Cramer comments on ETH adoption', 'Jim Cramer welcomed wider ETH adoption.', reports.REACTION),
        ):
            with self.subTest(title=title):
                self.assertEqual(events.scope(title), kind)
                self.assertFalse(reports.evidence_reason(kind, title, body))
                self.assertEqual(ed._is_hard_blocked(full(title, body)), (False, ''))

    def test_name_or_office_alone_is_not_proof_of_a_quote(self):
        self.assertFalse(reports.scope('Unknown CEO says Bitcoin strategy will change'))
        for title, body in (
            ('Jim Cramer comments on ETH adoption', 'Jim Cramer attended. An unrelated person said ETH adoption grew.'),
            ('일론 머스크, 비트코인 규제에 반응', '일론 머스크는 비트코인 업계에서 주목을 받았다.'),
            (VIEW, '업체 스트라이브 CEO는 장기 비트코인 매수 기회라는 의견을 밝혔다.'),
            (WALLET, '탠젬 지갑은 이더리움 메인넷 양자내성 거래를 완료한 적이 없다.'),
            (EQUITIES, '자료 조사에 따르면 토큰화 주식 시장 규모가 올해 6배 증가했다.'),
        ):
            with self.subTest(body=body):
                self.assertTrue(reports.evidence_reason(reports.scope(title), title, body))
        self.assertTrue(reports.caption_reason(reports.REACTION, VIEW, '스트라이브 CEO의 금리 우려, 비트코인 장기 매수 기회'))
        self.assertTrue(reports.caption_reason(reports.REACTION, VIEW, '스트라이브 CEO, 비트코인을 지금 사라고 강조함'))

    def test_speaker_identity_in_korean_and_english_tags(self):
        for name, alias, label, footer in (
            ('Jim Cramer', '짐 크레이머', '#짐크레이머', '#JimCramer'),
            ('Justin Sun', '저스틴 썬', '#저스틴선', '#JustinSun'),
            ('Brad Garlinghouse', '갈링하우스', '#브래드갈링하우스', '#BradGarlinghouse'),
            ('Elon Musk', '일론 머스크', '#일론머스크', '#ElonMusk'),
            ('Richard Teng', '리처드 텡', '#리처드텅', '#RichardTeng'),
            ('Matt Cole', '매트 콜', '#매트콜', '#MattCole'),
            ('Michael Saylor', '마이클 세일러', '#마이클세일러', '#MichaelSaylor'),
            ('Vitalik Buterin', '비탈릭 부테린', '#비탈릭부테린', '#VitalikButerin'),
        ):
            with self.subTest(name=name):
                title = name+' reacts to new Bitcoin custody rules'
                article = full(title, name+' said Bitcoin custody rules deserve attention.')
                self.assertEqual(events.scope(title), reports.REACTION)
                self.assertEqual(events.scope(alias+', 비트코인 수탁 정책에 반응'), reports.REACTION)
                self.assertEqual(ed._is_hard_blocked(article), (False, ''))
                with patch.object(ed, '_rewrite_summary', return_value=alias+', 비트코인 수탁 규정의 중요성을 강조함'):
                    cap = ed.build_message(article)
                self.assertIn(label, cap.partition('🌐')[0])
                self.assertIn(footer, cap.splitlines()[-1])

    def test_unknown_name_hype_or_irrelevant_mention_does_not_expand_scope(self):
        for title in (
            '익명 분석가 “비트코인 매수 기회”', '유명인 A씨가 비트코인을 지지',
            'Anonymous CEO says Bitcoin could be a buying opportunity', 'Unknown CEO calls Bitcoin a buy',
            "XRP Legend Hides Garlinghouse's Childhood PC in Art", 'Adam Back at a Bitcoin event',
            'Elon Musk comments on football', '저스틴 선, 일상 사진 공개',
            'Justin Sun praises Bitcoin wallet brand', '거래소 임원 비트코인 매수 추천',
            '스트라이브 CEO "비트코인 목표가 30만달러"', 'Jim Cramer says buy now for guaranteed returns on BTC',
            'Richard Teng warns about Bitcoin price chart', 'Brad Garlinghouse reacts to XRP whale movements',
            '리처드 텅 “비트코인 지금 사라”', '스트라이브 CEO, 비트코인 매수 추천',
            '엘론 머스크 사칭 비트코인 에어드롭', '비트코인 양자 위협 전망',
            '탠젬 지갑 보안 위협', 'Ethereum wallet plans post-quantum transaction',
            '토큰화 주식 시장 연간 4배 성장 전망', '토큰화 주식 시장 하루 거래량 20% 증가',
            '바이낸스 비스톡스 주가 올해 40% 증가', 'Bitcoin trading volume rose 60% this year',
        ):
            with self.subTest(title=title):
                self.assertFalse(reports.scope(title))

    def test_require_actual_matching_evidence(self):
        for title, body in (
            (WALLET, '탠젬 지갑은 이더리움 테스트넷에서만 양자내성 거래를 완료했다. 메인넷은 예정돼 있다.'),
            (WALLET, '지갑 업체가 비트코인 메인넷 양자내성 거래를 완료했다.'),
            (WALLET, '이더리움 메인넷 지갑의 양자내성 거래 성공을 기대한다.'),
            (EQUITIES, '토큰화 주식 시장은 올해 6배 성장해 30억 달러가 될 것으로 전망했다.'),
            (EQUITIES, '올해 개별 토큰화 주식 가격이 6배 증가했다고 밝혔다.'),
            (VIEW, '익명의 CEO는 인터뷰에서 장기 비트코인 매수 기회라는 평가를 내렸다.'),
            (VIEW, '스트라이브 CEO는 비트코인 장기 매수 기회라는 의견을 밝혔다.'),
            (VIEW, '스트라이브 매트 콜 CEO가 비트코인 매수 기회라고만 밝혔다.'),
            ('Jim Cramer reacts to Bitcoin regulation', 'Elon Musk said Bitcoin regulation should change.'),
        ):
            with self.subTest(body=body):
                self.assertTrue(ed._is_hard_blocked(full(title, body))[0])

    def test_scope_expansion_never_replays_old_articles_or_weak_or_banned_sources(self):
        for title, (_, text) in CASES.items():
            with self.subTest(title=title):
                for row in (story(title, pub=OLD), full(title, page_published_at=OLD),
                            full(title, _source_kind='rss_description'), full(title, _source_kind='title_only'),
                            full(title, url='https://www.blockmedia.co.kr/test'), full(title, text+' 디센터 인용'),
                            full(title, text+' Sponsored content')):
                    self.assertTrue(ed._is_hard_blocked(row)[0], row)

    def test_final_caption_guards_and_tags(self):
        for title, summary, tags in (
            (WALLET, '탠젬이 카드형 지갑에 양자내성암호를 적용해 이더리움 메인넷에서 거래를 완료함',
             ('#탠젬 이', '#카드형', '#지갑 에', '#양자내성암호 를', '#이더리움')),
            (EQUITIES, '코인게코에 따르면 토큰화 주식 시가총액이 올해 6배로 늘어남', ('#토큰화', '#주식', '#시가총액 이')),
            (VIEW, '스트라이브의 매트 콜 CEO가 금리 인상 종료 가능성을 들어 장기적으로 #비트코인 매수 기회가 될 수 있다고 평가함',
             ('#스트라이브 의', '#매트콜 CEO가', '비트코인 매수 기회')),
        ):
            with self.subTest(title=title), patch.object(ed, '_rewrite_summary', return_value=summary):
                cap = ed.build_message(full(title))
                main = cap.partition('🌐')[0]
                self.assertTrue(valid_caption(cap))
                for tag in tags:
                    self.assertIn(tag, main)
                self.assertNotRegex(main, r'#(?:BTC|비트코인|CEO)\b')
                self.assertTrue(cap.endswith(' '.join(ed.FIXED_FOOTER_TAGS)))
                labels = re.findall(r'#\w+', cap.lower())
                self.assertEqual(len(labels), len(set(labels)))
        for bad in ('비트코인은 매수 기회라고 평가함', '스트라이브 CEO가 비트코인 매수 기회라고 밝힘',
                    '스트라이브 CEO가 장기 매수 기회라며 지금 사라고 강조함',
                    '매트 콜은 장기 비트코인 이동평균선이 매수 기회라는 근거라고 말함'):
            with patch.object(ed, '_rewrite_summary', return_value=bad), redirect_stdout(StringIO()):
                self.assertEqual(ed.build_message(full(VIEW)), '')

    def test_specific_team_coverage_is_not_reclassified_by_person_name(self):
        for title in ('Bitcoin Sentiment Can Turn Quickly, British Strategy CEO Says',
                      '창펑자오 "블록체인 열기 식었지만…실사용 중심 성장의 시작일 수도"',
                      'Binance Founder CZ Backs BNB Chain’s New High-Speed Layer 1 Network'):
            self.assertTrue(ed.coverage_scope(story(title)))
            self.assertNotEqual(events.scope(title), reports.REACTION)

    def test_cross_source_reposts_and_updates(self):
        for first, second in (
            (VIEW, EN_VIEW), (WALLET, 'Tangem completes post-quantum Ethereum transaction'),
            (EQUITIES, 'Tokenized stock market grows 6x this year'),
        ):
            history = {'ch/1': {'title': first, 'ts': NOW, 'url': 'https://example.org/team'}}
            self.assertTrue(events.repeated_announcement(story(second), {}, history), second)
            with patch.object(ed, 'review_event', side_effect=AssertionError('repeat charged')):
                self.assertEqual(ed.review_article_event(story(second, _channel_history=history), '본문', {})['status'], 'duplicate')
        for first, second in ((VIEW, 'Strive CEO walks back historic Bitcoin buying opportunity claim'),
                              (VIEW, 'Jim Cramer says Bitcoin buying opportunity is the best ever'),
                              (WALLET, 'Tangem completes post-quantum Bitcoin transaction'),
                              (EQUITIES, 'Tokenized stocks market grows 8x this year')):
            self.assertFalse(events.repeated_announcement(story(second), {'a': {'title': first, 'ts': NOW}}))

    def test_no_image_and_duplicate_review_still_hold(self):
        summary = '스트라이브 CEO가 금리 인상이 끝나면 비트코인 장기 매수 기회가 될 수 있다고 평가함'
        with patch.object(ed, '_rewrite_summary', return_value=summary):
            for decision in ('duplicate', 'new'):
                select = Mock(return_value=(None, []))
                out = prepare_publication(full(VIEW), ed.build_message, None, 'mock', selector=select,
                                          event_review=lambda _: {'status': decision})
                self.assertEqual(out['status'], 'held')
                self.assertEqual(select.call_count, int(decision == 'new'))
