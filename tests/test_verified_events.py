import ast
import os
import re
import unittest
from contextlib import redirect_stdout
from datetime import datetime, timedelta, timezone
from io import StringIO
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import doorinews_editor as ed
import news_policy_events as events
import news_quality as quality
import news_sources
import news_verified_events as v


PILOT = '한은, 내년 예금토큰 시범사업과 지급결제 인프라 고도화 추진'
PILOT_EN = 'Bank of Korea Sets February Deposit Token Pilot at Nine Banks'
LEADER = '허이 바이낸스 공동CEO “영구정지 계정, 대부분 고위험 주소와 연관”'
LEADER_EN = 'Binance’s He Yi explains why accounts are permanently banned'
MARKET = 'Coinbase Adds Prediction Markets to Its AI Agent Platform'
MINERS = 'Illegal crypto mining could land Russians in prison for up to 5 years'
COUNCIL = 'Russia’s Federation Council Backs Up to 5 Years’ Prison for Unregistered Miners'
FINDINGS = 'Paribu links crypto hack to AI that reduced months of analysis to minutes'
SERVER = 'Ripple’s David Schwartz built his own XRP Ledger server, now it handles 32,000 messages a second'
CASES = {
    PILOT: (v.MONEY, '한국은행이 예금토큰 시범사업과 지급결제 인프라 고도화 계획을 발표했다.'),
    PILOT_EN: (v.MONEY, 'The Bank of Korea announced a new deposit token pilot with nine banks.'),
    LEADER: (v.EXEC, '바이낸스 공동대표 허이는 고위험 주소와 연관된 계정을 영구 정지한다고 밝혔다.'),
    LEADER_EN: (v.EXEC, 'Binance co-CEO He Yi said high-risk activity can lead to permanent account bans.'),
    MARKET: (v.SERVICE, 'Coinbase added prediction markets to its AI agent platform.'),
    MINERS: (v.STATUTE, 'The Russian upper house approved a bill with prison penalties for illegal crypto mining.'),
    COUNCIL: (v.STATUTE, 'The Federation Council approved a crypto mining bill. The president’s signature is needed.'),
    FINDINGS: (v.FINDINGS, 'Crypto exchange Paribu published its investigation findings about the incident.'),
    SERVER: (v.SERVICE, 'David Schwartz said his personal XRPL server handles 32,000 messages a second.'),
}


class VerifiedEventTests(unittest.TestCase):
    def setUp(self):
        # The age of the fixtures must never depend on the date of this release.
        self.now = datetime.now(timezone.utc)
        self.boundary = self.now - timedelta(minutes=35)
        self.enterContext(patch.object(v, 'ENABLED_AT', self.boundary))
        self.enterContext(redirect_stdout(StringIO()))

    def row(self, title, **fields):
        return dict({'title': title, 'url': 'https://crypto.news/test/', 'pub': self.now.isoformat()}, **fields)

    def full(self, title, **fields):
        return self.row(title, **dict({'article_text': CASES[title][1], '_source_kind': 'article_body'}, **fields))

    def post(self, title, text):
        with patch.object(ed, '_rewrite_summary', return_value=text):
            return ed.build_message(self.full(title))

    def test_new_candidates_reach_article_review(self):
        for title, (kind, _) in CASES.items():
            with self.subTest(title=title):
                self.assertEqual(quality.channel_scope_reason(self.row(title)), kind)
                self.assertTrue(ed.matches_keywords(self.row(title), [], [], []))
                self.assertTrue(ed.matches_keywords(self.full(title), [], [], []))
                self.assertIn(v.NOTES[kind], ed._scope_guidance(title))

    def test_topic_and_action_generalize_to_other_sources(self):
        for title, kind, text in (
            ('일본은행, 디지털엔화 실증 계획 발표', v.MONEY, '일본은행은 디지털엔화 실증 계획을 발표했다.'),
            ('Kraken CEO explains new withdrawal limits', v.EXEC, 'The Kraken CEO explained the withdrawal limits.'),
            ('Kraken introduces a new payment wallet', v.SERVICE, 'Kraken introduced a new payment wallet.'),
            ('캐나다 상원, 미등록 암호화폐 채굴 처벌법 의결', v.STATUTE,
             '캐나다 상원은 무등록 암호화폐 채굴에 벌금을 적용하는 법안을 의결했다.'),
            ('업비트 거래소, 해킹 조사 결과 공개', v.FINDINGS, '업비트가 해킹 조사 결과를 발표했다.'),
        ):
            with self.subTest(title=title):
                self.assertEqual(v.scope(title), kind)
                self.assertEqual(v.evidence_reason(kind, title, text), '')
        self.assertTrue(news_sources.domestic_economy(PILOT))
        self.assertFalse(news_sources.domestic_economy('일본은행, 디지털엔화 실증 계획 발표'))

    def test_titles_feeds_and_side_mentions_are_not_evidence(self):
        for title in CASES:
            for fields in (dict(article_text=''), dict(article_text=title), dict(_source_kind='rss_description'),
                           dict(_source_kind='title_only'), dict(article_text='A science exhibition opens next week.')):
                with self.subTest(title=title, fields=fields):
                    self.assertTrue(ed._is_hard_blocked(self.full(title, **fields))[0])
        for title, body in (
            (PILOT, '일본은행이 예금토큰 실증 계획을 발표했다.'),
            (LEADER_EN, 'A customer said Binance had permanently banned his account.'),
            (LEADER, '허이는 바이낸스의 계정 영구정지 기준을 설명했다는 보도를 부인했다.'),
            (MARKET, 'Coinbase plans to launch prediction markets after approval.'),
            (MARKET, 'A vendor launched prediction markets on Coinbase Wallet.'),
            (MARKET, 'Coinbase added a new payment wallet. Another company offers prediction markets.'),
            (MINERS, 'An analyst warned of prison terms for unlicensed crypto mining.'),
            (COUNCIL, 'The lower house approved a new crypto mining bill.'),
            (FINDINGS, 'A trader speculates about the root cause of the Paribu hack.'),
            (SERVER, 'The XRP Ledger handles 32,000 messages per second, according to a commentator.'),
        ):
            with self.subTest(title=title, body=body):
                self.assertTrue(ed._is_hard_blocked(self.full(title, article_text=body))[0])

    def test_no_hype_listings_sales_rumors_or_general_market_data(self):
        for title in (
            'Coinbase price prediction for Bitcoin: will it reach $100,000?',
            'Coinbase adds new odds for Bitcoin price predictions on prediction markets',
            'Coinbase adds prediction market for BTC $200,000 by tomorrow',
            'US lawmakers say Bitcoin price will reach $500k after new crypto law passes',
            'Analyst suspects a hack: Paribu exchange root cause still unknown',
            '한국은행은 예금토큰 도입 발표를 하지 않았다',
            'Coinbase adds prediction markets with sponsored rewards',
            'Ripple to launch a wallet for betting', '외부 업체, 바이낸스 지갑에서 대출 상품 출시',
            'Coinbase adds token listing to its crypto wallet',
            'Pharos launches a private credit vault on Binance Wallet',
            '한국은행, 내년 물가와 성장 고려해 금리 결정', '한은 예금토큰 도입 가능성에 관련주 급등',
            '바이낸스 이용자, 계정 동결 불만 제기', '허이 바이낸스 대표 “코인 목표가 상승”',
            '상원, 가상자산 법안 통과 전망', 'Bitcoin whale sends coins to exchange',
            'Paribu hack: loss estimate rises', '거래소 해킹 손실액 증가',
            'Analyst says the XRP Ledger will run much faster next year',
        ):
            with self.subTest(title=title):
                self.assertFalse(v.scope(title))
                self.assertFalse(ed.matches_keywords(self.row(title), [], [], []))

    def test_report_uses_the_same_operators_surname_in_the_next_sentence(self):
        article = ('David Schwartz built his own XRP Ledger server, which handles 32,000 messages per second. '
                   'On Sunday, Schwartz reported that hundreds of servers connected to it.')
        self.assertFalse(v.evidence_reason(v.SERVICE, SERVER, article))
        for text in (article.replace('David Schwartz', 'Someone'),
                     article.replace('Schwartz reported', 'Buterin reported'),
                     article.replace('Schwartz reported', 'a commentator reported'),
                     article.replace('On Sunday,', 'Another unrelated story intervened. On Sunday,')):
            self.assertTrue(v.evidence_reason(v.SERVICE, SERVER, text))

    def test_six_prohibited_publishers_still_block_approved_topics_and_citations(self):
        for domain in ('dstreet.io', 'coindeskkorea.com', 'decenter.kr', 'joind.io',
                       'blockmedia.co.kr', 'theblockpost.com'):
            for extra in (dict(url=f'https://{domain}/news/123'),
                          dict(article_text=CASES[MARKET][1] + f' Source: https://{domain}/news/1')):
                with self.subTest(domain=domain, extra=extra):
                    self.assertIn('금지', ed._is_hard_blocked(self.full(MARKET, **extra))[1])

    def test_never_reopen_old_or_undated_feed_or_page(self):
        for title in CASES:
            for field in ('pub', 'page_published_at'):
                for when in (self.boundary.isoformat(), (self.boundary-timedelta(minutes=1)).isoformat(),
                             'invalid', self.now.replace(tzinfo=None).isoformat()):
                    with self.subTest(title=title, field=field, when=when):
                        self.assertTrue(ed._is_hard_blocked(self.full(title, **{field: when}))[0])
        self.assertTrue(ed._is_hard_blocked(self.row(MARKET, pub=''))[0])

    def test_ramp_and_expiry_do_not_reopen_skipped_stories(self):
        for title in CASES:
            with self.subTest(title=title):
                self.assertTrue(quality.limited_rollout(self.row(title)))
        self.assertFalse(quality.limited_rollout(self.row('탠젬, 양자 내성 상황서 이더리움 거래 성공')))
        self.assertTrue(quality.limited_rollout(self.row('다른 매체', _feed_ramp=True)))
        with patch.object(v, 'ENABLED_AT', self.now-timedelta(hours=5)):
            old = (self.now-timedelta(hours=3)).isoformat()
            self.assertTrue(quality.policy_event_intake_reason(self.row(MARKET, pub=old)))
            self.assertTrue(quality.policy_event_intake_reason(self.full(MARKET, page_published_at=old)))
        with patch.object(v, 'ENABLED_AT', self.now-timedelta(hours=25)):
            self.assertFalse(quality.limited_rollout(self.row(PILOT)))
            self.assertTrue(quality.policy_event_intake_reason(
                self.row(PILOT, pub=(self.now-timedelta(minutes=65)).isoformat())))
            self.assertFalse(quality.policy_event_intake_reason(self.full(PILOT)))

    def test_existing_routes_never_acquire_the_new_cutoff(self):
        title = 'Russia’s upper house approves crypto mining bill'
        self.assertEqual(v.scope(title), v.STATUTE)
        row = self.row(title, pub=self.boundary.isoformat())
        self.assertNotEqual(quality.channel_scope_reason(row), v.STATUTE)
        self.assertFalse(quality.limited_rollout(row))
        self.assertFalse(quality.policy_event_intake_reason(row))

    def test_dispatch_shares_one_slot_and_leaves_existing_news_alone(self):
        # Exercise the deployed loop with no live clients, persisted state or network.
        path = Path(ed.__file__).with_name('doorinews_bot.py')
        main = [node for node in ast.parse(path.read_text('utf8')).body
                if isinstance(node, ast.FunctionDef) and node.name == 'main'][-1]
        loop = compile(ast.Module(body=[main], type_ignores=[]), str(path), 'exec')
        existing = '탠젬, 양자 내성 상황서 이더리움 거래 성공'
        titles = [MARKET, LEADER, PILOT, MINERS, FINDINGS, existing]
        for uncertain in (False, True):
            with self.subTest(uncertain=uncertain):
                rows = [self.row(title, url=f'https://example.org/{i}',
                                 pub=(self.now-timedelta(minutes=i)).isoformat())
                        for i, title in enumerate(titles)]
                ready = dict(status='ready', image=object(), caption='mock', attempts=[])
                prepare = Mock(side_effect=[dict(status='held', reason='duplicate', attempts=[]), ready, ready])

                def deliver(token, destination, image, caption, log, guard):
                    guard.uncertain = uncertain and guard.story['title'] == LEADER
                    return not guard.uncertain

                send = Mock(side_effect=deliver)
                ns = dict(log=Mock(), STATE_FILE='', load_state=lambda _: {'posted': {}}, save_state=Mock(),
                          prune_posted_older_than=lambda p, days: p, FEEDS=[], collect_new_sources=lambda *_: rows,
                          http_get=None, PORTFOLIO_COINS=[], ECON_KEYWORDS=[], KOREAN_KEYWORDS=[],
                          matches_keywords=ed.matches_keywords, normalize_for_duplicate=str,
                          build_story_signature=ed.build_story_signature, build_canonical_topic_key=ed.build_canonical_topic_key,
                          is_canonical_duplicate=ed.is_canonical_duplicate, is_duplicate=lambda *_: False,
                          is_semantically_duplicate=ed.is_semantically_duplicate, INITIAL_RUN=False, POST_ENABLED=True,
                          prepare_publication=prepare, build_message=None, openai_client=None, OPENAI_MODEL='mock',
                          TELEGRAM_BOT_TOKEN='mock', TELEGRAM_CHANNEL_ID='mock', send_reviewed_photo=send,
                          update_posted=Mock(), remember_context=Mock(), time=SimpleNamespace(sleep=Mock()))
                exec(loop, ns)
                with patch.dict(os.environ, {'DOORI_X_ENABLED': 'false', 'DOORI_X_HISTORY': 'false'}):
                    ns['main']()
                self.assertEqual([c.args[0]['title'] for c in prepare.call_args_list], [MARKET, LEADER, existing])
                self.assertEqual([c.args[-1].story['title'] for c in send.call_args_list], [LEADER, existing])
                recorded = [c.args[0] for c in ns['update_posted'].call_args_list]
                self.assertEqual(recorded, [existing] if uncertain else [LEADER, existing])

    def test_same_announcement_cross_language_in_channel_or_history(self):
        for title, old, summary in (
            (PILOT_EN, PILOT, ''),
            (LEADER_EN, LEADER, ''),
            (MARKET, '코인베이스, AI 에이전트에 예측시장 기능 추가', ''),
            (MINERS, COUNCIL, '러시아 상원이 미등록 채굴에 징역형을 적용하는 법안을 통과시킴'),
            (FINDINGS, '파리부, AI로 수개월 걸릴 분석을 수분 만에 끝낸 해킹 조사 결과 공개', ''),
        ):
            with self.subTest(title=title):
                history = {'a': dict(title=old, ts=self.now.isoformat())}
                self.assertTrue(events.repeated_announcement(self.row(title), history, summary=summary))
                self.assertTrue(events.repeated_announcement(self.row(title), {}, history, summary=summary))

    def test_substantive_stage_changes_reach_final_event_comparison(self):
        for old, new in (
            ('러시아 하원, 불법 가상자산 채굴에 최대 징역 5년 법안 통과',
             '러시아 상원, 불법 가상자산 채굴에 최대 징역 5년 법안 통과'),
            ('Russia’s lower house approves crypto mining bill', 'Russia’s upper house approves crypto mining bill'),
            ('러시아 상원, 불법 채굴 처벌 법안 승인', '러시아 대통령, 불법 채굴 처벌 법안 서명'),
            ('한국은행, 예금토큰 실거래 시범사업 계획 발표', '한국은행, 예금토큰 실거래 시범사업 개시'),
            ('Coinbase to add a prediction market to AI agents', MARKET),
            ('파리부 거래소, 핫월렛 해킹 피해 발생', '파리부 거래소, 핫월렛 해킹 원인 조사 결과 공개'),
        ):
            with self.subTest(new=new):
                row = self.row(new)
                previous = ed.build_story_signature(self.row(old))
                self.assertFalse(events.repeated_announcement(row, {'a': dict(title=old, ts=self.now.isoformat())}))
                self.assertFalse(ed.is_canonical_duplicate(ed.build_story_signature(row), {previous}))
                self.assertFalse(ed.is_semantically_duplicate(row, [previous], [old]))
                self.assertTrue(ed.is_semantically_duplicate(row, [], [new]))

    def test_inline_tags_bullets_and_fixed_footer(self):
        for title, text, expected in (
            (PILOT, '한국은행이 예금토큰 시범사업을 확대할 계획이라고 밝힘', ('#한국은행', '#예금토큰')),
            (LEADER, '허이 바이낸스 공동대표가 계정 영구정지 기준을 설명함', ('#허이', '#바이낸스')),
            (MARKET, '코인베이스가 AI 에이전트에 예측시장 기능을 추가함\n\n•미국 내 이용자를 대상으로 함',
             ('#코인베이스', '#예측시장', '• #미국')),
            (COUNCIL, '러시아 상원이 미등록 비트코인 채굴에 징역형을 부과하는 법안을 승인함', ('#상원', '#채굴')),
            (FINDINGS, '파리부 거래소가 핫월렛 해킹 조사 결과를 발표함', ('#파리부', '#해킹')),
            (SERVER, '데이비드 슈워츠가 개인 XRPL 서버에서 초당 3만2000건의 메시지를 처리했다고 밝힘',
             ('#데이비드슈워츠', '#XRPL')),
        ):
            with self.subTest(title=title):
                caption = self.post(title, text)
                self.assertTrue(quality.valid_caption(caption), caption)
                body = caption.partition('🌐')[0]
                for tag in expected:
                    self.assertIn(tag, body)
                self.assertNotRegex(body, r'#(?:BTC|비트코인)|[•·]#')
                self.assertTrue(caption.endswith(' '.join(ed.FIXED_FOOTER_TAGS)))
                tags = re.findall(r'#\w+', caption)
                self.assertEqual(len(tags), len(set(tags)), tags)

    def test_no_unattributed_claims_hype_or_upgraded_stage(self):
        for title, text in (
            (PILOT, '한국은행이 예금토큰을 전면 도입함'),
            (LEADER, '바이낸스 계정이 영구정지됨'),
            (MARKET, '코인베이스가 예측시장을 추가해 비트코인 가격이 오를 전망'),
            (MARKET, '코인베이스 새 예측시장의 매수 기회를 강조함'),
            (COUNCIL, '러시아 하원이 미등록 채굴 법안을 통과시킴'),
            (COUNCIL, '러시아 상원이 불법 채굴 법안을 통과시켜 이미 시행됨'),
            (FINDINGS, '해커가 공격에 AI를 사용함'),
            (SERVER, '데이비드 슈워츠가 XRPL 네트워크 전체에서 초당 3만2000건을 처리했다고 밝힘'),
        ):
            with self.subTest(title=title, text=text):
                self.assertFalse(self.post(title, text))
