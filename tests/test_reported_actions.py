"""Synthetic inputs for the editorial pipeline. Never publish or call a model."""
from contextlib import redirect_stdout
from datetime import datetime, timezone, timedelta
from io import StringIO
import re
from unittest import TestCase
from unittest.mock import patch

import doorinews_editor as ed
import news_quality as quality
import news_policy_events as events
import news_verified_coverage as coverage
import news_reported_actions as actions
from news_images import outside_coin_art
from news_publisher_policy import excluded_publisher


CASES = (
    (actions.CHARGE, 'Upbit CEO indicted over 2 billion won loan',
     'Prosecutors indicted the Upbit CEO on allegations related to a 2 billion won loan. The case will go to court.',
     '검찰이 업비트 대표를 회삿돈 20억 원 대여와 관련한 배임 혐의로 기소함'),
    (actions.ARREST, 'London police arrest 12 in USDC money laundering case',
     'London police arrested 12 suspects in a USDC money laundering case. Investigators traced transfers.',
     '런던 경찰이 암호화폐 USDC를 이용한 자금세탁 혐의로 12명을 체포함'),
    (actions.FUNDING, '기업은행, 지역 특화산업에 3조원·공급망에 1조원 지원',
     '기업은행이 지역 특화산업에 3조 원, 공급망에 1조 원을 지원할 계획이라고 발표했다.',
     '기업은행이 지역 특화산업에 3조 원, 공급망에 1조 원을 지원할 계획'),
    (actions.PILOT, '금융권 AI 에이전트 송금 실증…2분기 본인 계좌 간 이체',
     '금융위원회가 2분기부터 AI 에이전트의 본인 계좌 간 이체를 시범 운영할 계획이라고 발표했다.',
     '금융위원회가 2분기부터 AI 에이전트의 본인 계좌 간 이체 실증을 추진함'),
    (actions.BENCHMARK, 'Stellar payments test reached 8,200 transactions per second',
     'In a lab test, Stellar developers measured 8,200 payments per second. This was an isolated research benchmark.',
     '스텔라 개발진이 연구용 시험에서 초당 결제 8,200건을 기록함'),
    (actions.VALIDATION, 'Ethereum developers to suspend attester slashing',
     'Ethereum developers announced a temporary pause in attester slashing scheduled for March 9. The change affects votes.',
     '이더리움 개발진이 3월 9일부터 검증자 투표 관련 제재를 일시 중단할 예정'),
    (actions.DIVERSION, '유럽행 LNG 운반선 3척, 루손 해협으로 우회',
     '액화천연가스 운반선 3척이 루손 해협으로 우회했다. 운임 상승 가능성도 거론됐다.',
     '액화천연가스 운반선 3척이 루손 해협으로 우회함'),
    (actions.REBUTTAL, 'Michael Saylor refutes Schiff claim that Bitcoin is a Ponzi scheme',
     'Michael Saylor refuted the claim by Peter Schiff in a post. He said Bitcoin is not a Ponzi scheme because it promises no return.',
     '마이클세일러가 비트코인은 수익을 보장하지 않는다며 피터 시프의 폰지 사기 주장에 반박함'),
    (actions.BREACH, 'Coinbase discloses customer database breach',
     'Crypto exchange Coinbase disclosed unauthorized access to its customer database. Some API keys may have been exposed.',
     '코인베이스가 고객 데이터베이스 무단 접근 사실을 공개함\n\nAPI 키가 노출됐을 가능성이 있어 범위는 조사 중'),
)


class ReportedActionsTests(TestCase):
    def setUp(self):
        self.now = datetime.now(timezone.utc)
        boundary = patch.object(actions, 'ENABLED_AT', self.now - timedelta(minutes=5))
        boundary.start()
        self.addCleanup(boundary.stop)

    def article(self, title, body):
        return {'title': title, 'pub': self.now.isoformat(), 'page_published_at': self.now.isoformat(),
                'url': 'https://example.org/story', 'desc': '', 'article_text': body,
                '_source_kind': 'article_body'}

    def test_feed_body_korean_copy_and_tags(self):
        for kind, title, body, korean in CASES:
            with self.subTest(kind=kind), redirect_stdout(StringIO()):
                story = self.article(title, body)
                feed = {k:story[k] for k in ('title', 'pub', 'url', 'desc')}
                self.assertEqual(quality.primary_policy_event(feed), kind)
                self.assertTrue(ed.matches_keywords(feed, [], [], []))
                self.assertEqual(ed._is_hard_blocked(story), (False, ''))
                self.assertTrue(quality.limited_rollout(story))
                with patch.object(ed, '_rewrite_summary', return_value=korean):
                    cap = ed.build_message(story)
                self.assertTrue(cap, story.get('_preparation_reason'))
                self.assertTrue(quality.valid_caption(cap), cap)
                self.assertFalse(quality.publication_scope_reason(story, cap))
                head = cap.partition('🌐')[0]
                tags = re.findall(r'#\w+', head)
                self.assertTrue(3 <= len(tags) <= 6, cap)
                self.assertFalse({'#BTC', '#비트코인'} & set(tags))
                self.assertNotRegex(head, r'\w#|[·•]#|#\w+[·•]')
                self.assertTrue(cap.endswith(' '.join(ed.FIXED_FOOTER_TAGS)))
                all_tags = re.findall(r'#\w+', cap.lower())
                self.assertEqual(len(set(all_tags)), len(all_tags))

    def test_independent_body_and_intake_dates(self):
        for kind, title, body, _ in CASES:
            with self.subTest(kind=kind):
                story = self.article(title, body)
                self.assertFalse(quality.policy_event_intake_reason(story))
                for field in ('pub', 'page_published_at'):
                    stamp = (actions.ENABLED_AT - timedelta(minutes=1)).isoformat()
                    self.assertTrue(quality.policy_event_intake_reason(dict(story, **{field: stamp})))
                for bad in (title, '다른 주체가 일반적인 전망을 소개한 기사입니다.'):
                    self.assertTrue(quality.policy_event_intake_reason(dict(story, article_text=bad)))
                self.assertTrue(quality.policy_event_intake_reason(dict(story, _source_kind='rss_description')))

    def test_last_hour_at_rollout_boundary_is_still_limited(self):
        edge = self.now - timedelta(minutes=4)
        since = edge - events.verified.STARTUP
        recent = (self.now - timedelta(minutes=6)).isoformat()
        prior = (self.now - timedelta(minutes=61)).isoformat()
        title, body = CASES[0][1:3]
        story = self.article(title, body)
        with patch.object(actions, 'ENABLED_AT', since):
            for field in ('pub', 'page_published_at'):
                fresh = dict(story, **{field: recent})
                self.assertTrue(quality.limited_rollout(fresh))
                self.assertFalse(quality.policy_event_intake_reason(fresh))
                expired = dict(story, **{field: prior})
                self.assertTrue(quality.policy_event_intake_reason(expired))
                self.assertTrue(events.verified.startup_reason(fresh, self.now+timedelta(hours=1), since=since))
            self.assertFalse(quality.limited_rollout(story))
            self.assertTrue(quality.policy_event_intake_reason(dict(story, article_text='근거 없는 예측')))

    def test_team_and_syndicated_posts_not_just_same_urls(self):
        for kind, title, body, korean in CASES:
            with self.subTest(kind=kind):
                story = dict(self.article(title, body), desc=body)
                prior = {'1': {'title': korean, 'ts': self.now.isoformat(), 'url': 'https://example.com/other'}}
                self.assertTrue(events.repeated_announcement(story, {}, prior))
                self.assertTrue(events.repeated_announcement(story, prior))
                self.assertFalse(events.repeated_announcement(story, {}, {}))
        key = events._announcement
        self.assertNotEqual(key(CASES[4][1]), key(CASES[4][1].replace('8,200', '9,200')))
        self.assertNotEqual(key(CASES[0][1]), key(CASES[0][1].replace('Upbit', 'Bithumb')))
        self.assertNotEqual(key(CASES[6][1]), key(CASES[6][1].replace('루손', '말라카')))
        self.assertNotEqual(key('미국의 쿠바 공습 이후 LNG 운반선 3척이 루손 해협으로 우회'),
                            key('미국의 쿠바 공습'))

    def test_no_unconfirmed_or_exaggerated_copy(self):
        for k, weak, misleading in (
            (0, 'Prosecutors did not indict the Upbit CEO.', '업비트 대표 유죄 확정'),
            (1, 'Police applied for an arrest warrant in a crypto laundering case.', '경찰이 압수한 피해액 4조 원'),
            (2, '기업은행의 공급망 지원 금액은 미정이다.', '기업은행이 산업 지원 3조 원 집행을 완료함'),
            (3, '금융위원회가 일반 카드 시장을 조사했다.', '금융위원회 AI 결제 실증 서비스 전면 허용'),
            (4, 'Stellar aims to reach 8200 payments per second.', '스텔라 시험 후 메인넷에서 초당 8200건 처리함'),
            (5, 'Ethereum developers are considering a slashing change.', '이더리움 검증자 제재 중단 확정'),
            (6, 'LNG 운반선의 우회를 검토할 계획이다.', '천연가스 가격 급등 전망'),
            (7, 'An anonymous poster refuted a Bitcoin Ponzi claim.', '일론머스크가 비트코인 폰지 주장에 반박'),
            (8, 'Coinbase reported no unauthorized access to the customer database.', '코인베이스 고객정보 전체 유출 확정'),
        ):
            kind, title, body, _ = CASES[k]
            with self.subTest(kind=kind):
                self.assertTrue(quality.policy_event_intake_reason(self.article(title, weak)))
                self.assertTrue(coverage.caption_reason(kind, title, body, misleading))

    def test_preexisting_crime_coverage_is_not_replaced(self):
        title = 'Interpol announces 20 arrests in international crypto laundering operation'
        self.assertTrue(events.coverage_scope({'title': title}))
        self.assertNotIn(events.scope(title), actions.NOTES)
        self.assertEqual(quality.channel_scope_reason({'title': title}), events.coverage_scope({'title': title}))

    def test_gulf_name_is_not_split_into_country_and_particle(self):
        title = '미국 LNG 운반선 4척, 해협 우회'
        body = 'LNG 운반선 4척은 다른 해협으로 우회했다. 멕시코만 연안에서 출항한 선박들이다.'
        story = self.article(title, body)
        summary = '미국 LNG 운반선 4척이 다른 해협으로 우회함\n\n선박은 멕시코만 연안에서 출항함'
        with patch.object(ed, '_rewrite_summary', return_value=summary), redirect_stdout(StringIO()):
            caption = ed.build_message(story)
        self.assertIn('#멕시코만', caption)
        self.assertNotIn('#멕시코 만', caption)
        self.assertNotIn('#Mexico ', caption)

    def test_keep_ineligible_assets_promotions_and_market_calls_out(self):
        _, title, body, _ = CASES[4]
        for subject in ('Solana', 'Dogecoin'):
            self.assertTrue(ed._is_hard_blocked(self.article(title.replace('Stellar', subject),
                                                             body.replace('Stellar', subject)))[0])
            self.assertTrue(outside_coin_art('https://example.org/' + subject + '-coin.jpg'))
        self.assertFalse(coverage.scope(title + ' price prediction'))
        self.assertFalse(coverage.scope('Sponsored ' + title))
        self.assertTrue(excluded_publisher('https://www.blockmedia.co.kr/news/1'))
