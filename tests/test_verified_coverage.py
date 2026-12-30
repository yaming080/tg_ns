"""Manual, network-free regression cases. No dependency on a news item's date."""
from contextlib import redirect_stdout
from datetime import datetime, timedelta, timezone
from io import StringIO
import re
from unittest import TestCase
from unittest.mock import patch

import doorinews_editor as editor
import news_images as images
import news_policy_events as events
import news_quality as quality
import news_team_reports as reports
import news_verified_coverage as coverage
from news_telegram import delivery_keys


def story(title, body='', **kwargs):
    stamp = datetime.now(timezone.utc).isoformat()
    return dict(title=title, url='https://example.org/a', desc='', article_text=body,
                pub=stamp, page_published_at=stamp, **kwargs)


CASES = {
    coverage.RECORD: (
        'Ethereum hits first 4 million daily transactions',
        'According to network data, Ethereum set a new record of 4 million daily transactions.',
        '이더리움 하루 거래 건수 사상 처음 400만 건 돌파, 온체인 데이터 집계'),
    coverage.ASSETS: (
        'Stellar hits $4.2 billion in tokenized real-world assets after 27% growth',
        'Data from a foundation shows Stellar reached $4.2 billion in tokenized real-world assets, up 27% this year.',
        '스텔라 토큰화 실물자산 규모가 올해 27% 증가해 42억 달러에 달했다고 재단이 발표함'),
    coverage.STAKE: (
        '골드만삭스, 비트마인 주식 보유량 전년 대비 17% 증가',
        '골드만삭스 공시에 따르면 이더리움 보유 기업 비트마인의 주식 보유량은 전년 대비 17% 증가한 312만4500주다.',
        '미국 골드만삭스의 비트마인 주식 보유량은 전년 대비 17% 증가한 312만 4,500주로 집계됨'),
    coverage.NOTICE: (
        'Kraken announces distribution deadlines for 7 xStocks',
        'Kraken will pause deposits and withdrawals for 7 xStocks for a distribution on April 21 at 04:00 UTC. '
        'The exchange will take a snapshot of balances at 05:00 UTC to check eligibility.',
        '크라켄, 토큰화 증권 엑스스톡스 7종 분배를 위해 4월 21일 04시(UTC)부터 입출금 일시 중단'),
    coverage.CLOSE: (
        '오로라리서치, 인수 이후 가상자산 데이터 사업 종료',
        '오로라리서치 창업자는 인수 후 가상자산 데이터 분석 서비스를 종료했다고 발표했다.',
        '오로라리서치 창업자, 인수 후 가상자산 데이터 서비스 종료 발표'),
    coverage.IMPERSONATION: (
        'Example Wallet denies breach after researchers find fake AI tools',
        'Example Wallet said fake AI tools were removed and official wallet services were unaffected.',
        '지갑 업체 이그잼플월렛은 AI 도구 사칭 프로그램이 삭제됐고 공식 지갑은 침해되지 않았다고 밝힘'),
    coverage.APPEAL: (
        '유엔 사무총장, 러시아의 우크라이나 공습 규탄…추가 군사행동 자제 촉구',
        '유엔 사무총장은 안보리 긴급회의에서 러시아의 우크라이나 공습을 규탄하고 군사행동 자제를 촉구했다.',
        '유엔 사무총장, 안보리에서 러시아의 우크라이나 공습 규탄과 추가 군사행동 자제 촉구'),
    coverage.TALKS: (
        '젤렌스키 "러시아와 종전 협상 논의"',
        '우크라이나 젤렌스키 대통령은 러시아와의 종전 협상 조건을 논의했다고 밝혔다.',
        '젤렌스키 우크라이나 대통령은 러시아와 종전 협상 조건을 논의했다고 밝힘'),
    coverage.RELIEF: (
        '일본, 중소기업 대출이자 지원 조치 연장',
        '일본 정부가 중소기업 대출이자 지원을 내년 8월 말까지 연장한다고 발표했다.',
        '일본 정부, 중소기업 대출이자 지원 기한을 내년 8월 말까지 연장'),
    coverage.TRADE: (
        '한국 6월 상품수지 흑자 35억 달러',
        '한국 관세청이 발표한 자료에 따르면 6월 상품수지 흑자는 35억 달러다.',
        '한국 관세청이 6월 상품수지 흑자를 35억 달러로 발표함'),
}


class VerifiedCoverage(TestCase):
    def test_new_inputs_need_original_source_and_caption(self):
        for kind, (title, body, copy) in CASES.items():
            with self.subTest(kind=kind):
                item = story(title, body)
                self.assertEqual(events.scope(title), kind)
                self.assertFalse(quality.policy_event_intake_reason(item))
                # Simulate the first day independently of the deployment date.
                with patch.object(coverage, 'ENABLED_AT', datetime.now(timezone.utc) - timedelta(minutes=15)):
                    self.assertTrue(quality.limited_rollout(item))
                with patch.object(coverage, 'ENABLED_AT', datetime.now(timezone.utc) - timedelta(days=2)):
                    self.assertFalse(quality.limited_rollout(item))
                self.assertFalse(editor._is_hard_blocked(item)[0])
                self.assertTrue(quality.policy_event_intake_reason(story(title, title)))
                self.assertTrue(quality.policy_event_intake_reason(story(title, '핵심 사건과 무관한 설명')))
                self.assertTrue(quality.policy_event_intake_reason(dict(item, _source_kind='rss_description')))
                with patch.object(editor, '_rewrite_summary', return_value=copy), redirect_stdout(StringIO()):
                    result = editor.build_message(item)
                self.assertTrue(result, item.get('_preparation_reason'))
                self.assertTrue(quality.valid_caption(result))
                self.assertFalse(quality.publication_scope_reason(item, result))
                self.assertTrue(result.endswith(' '.join(editor.FIXED_FOOTER_TAGS)))
                expected_footer = {
                    coverage.ASSETS: ('#XLM',),
                    coverage.STAKE: ('#GoldmanSachs', '#Bitmine'),
                    coverage.NOTICE: ('#Kraken', '#xStocks'),
                    coverage.APPEAL: ('#UN',),
                }
                for tag in expected_footer.get(kind, ()):
                    self.assertIn(tag, result.split('🌐')[-1])
                intro = result.partition('🌐')[0]
                self.assertNotRegex(intro, r'#(?:BTC|비트코인)|\w#|[•·]#|#\w+[•·]')
                self.assertIn(len(re.findall(r'#\w+', intro)), range(2, 7))
                tags = re.findall(r'#\w+', result.casefold())
                self.assertEqual(len(tags), len(set(tags)))

    def test_previous_articles_do_not_reenter_on_a_feed_timestamp_change(self):
        before = (coverage.ENABLED_AT - timedelta(minutes=1)).isoformat()
        for kind, (title, body, _) in CASES.items():
            for field in ('pub', 'page_published_at'):
                with self.subTest(kind=kind, field=field):
                    old = dict(story(title, body), **{field: before})
                    self.assertTrue(quality.policy_event_intake_reason(old))

    def test_milestones_and_stats_are_not_interchangeable(self):
        for title in ('Ethereum daily transactions top 2 million', 'Solana sets first record with 8 million daily transactions',
                      'Bitcoin price hits new record with 1 million daily transactions', 'XRP daily exchange volume sets record',
                      'Stellar wallets hold $8 billion', '미국 5월 상품무역 적자 4억 달러 예상',
                      '거래소 비트코인 보유량은 전월보다 16% 증가', '미국, 대출이자 보조 연장 촉구',
                      '미국 대통령의 이란 종전 협상 전망', 'Binance offers airdrop for 6 bStocks'):
            self.assertFalse(coverage.scope(title), title)

    def test_wrong_entity_amount_stage_or_scope_is_blocked(self):
        for kind, source, wrong in (
            (coverage.RECORD, 'Ethereum', 'Bitcoin'),
            (coverage.RECORD, '4 million', '3 million'),
            (coverage.ASSETS, 'Stellar', 'Ethereum'),
            (coverage.ASSETS, '27%', '7%'),
            (coverage.STAKE, '골드만삭스', '블랙록'),
            (coverage.STAKE, '증가', '감소'),
            (coverage.NOTICE, 'Kraken', 'Binance'),
            (coverage.APPEAL, '유엔 사무총장', '은행 임원'),
            (coverage.TALKS, '러시아', '미국'),
            (coverage.TRADE, '6월', '7월'),
            (coverage.TRADE, '흑자', '적자'),
            (coverage.RELIEF, '연장한다고', '연장을 요청한다고'),
        ):
            title, body, _ = CASES[kind]
            with self.subTest(kind=kind, wrong=wrong):
                self.assertTrue(quality.policy_event_intake_reason(story(title, body.replace(source, wrong))))
        for kind, word, wrong in (
            (coverage.STAKE, '17%', '75%'), (coverage.STAKE, '312만', '213만'),
            (coverage.RECORD, '400만', '500만'), (coverage.ASSETS, '42억', '420억'),
            (coverage.APPEAL, '자제 촉구', '자제 촉구 결의안 채택'),
            (coverage.TALKS, '논의했다고', '타결됐다고'),
            (coverage.TRADE, '상품수지', '서비스수지'),
            (coverage.IMPERSONATION, '침해되지 않았다고', '해킹당했다고'),
        ):
            title, body, copy = CASES[kind]
            with self.subTest(kind=kind, bad=wrong):
                self.assertTrue(coverage.caption_reason(kind, title, body, copy.replace(word, wrong)))

    def test_role_must_bind_to_a_real_speaker_and_firm(self):
        title = '크라켄 공동 CEO "스테이블코인이 금융권 블록체인 인식을 바꿨다"'
        body = '데이브 리플리 크라켄 공동 최고경영자(CEO)는 스테이블코인이 금융권에 미친 영향을 설명했다.'
        self.assertEqual(events.scope(title), reports.REACTION)
        self.assertFalse(quality.policy_event_intake_reason(story(title, body)))
        for text in ('거래소 크라켄 공동 CEO는 스테이블코인에 대해 설명했다.',
                     body.replace('크라켄', '코인베이스'), body.replace('설명했다', '조사 중이다')):
            self.assertTrue(quality.policy_event_intake_reason(story(title, text)))
        self.assertFalse(reports.evidence_reason(reports.REACTION, title, 'Kraken co-CEO Jane Adams said stablecoins matter.'))
        with patch.object(editor, '_rewrite_summary', return_value='크라켄 공동 CEO 데이브 리플리가 스테이블코인 확산을 긍정적으로 평가함'):
            cap = editor.build_message(story(title, body))
        self.assertIn('#데이브리플리', cap)
        self.assertIn('#DaveRipley', cap)
        self.assertTrue(reports.caption_reason(reports.REACTION, title, '크라켄 공동 CEO 짐 크레이머가 스테이블코인 확산을 평가함', body))

    def test_cross_language_duplicates_not_unrelated_followups(self):
        for kind in (coverage.RECORD, coverage.ASSETS, coverage.STAKE, coverage.APPEAL, coverage.TRADE):
            title, body, copy = CASES[kind]
            item = story(title, body)
            translated = dict(story(copy, body), url='https://example.org/b', ts=item['pub'])
            with self.subTest(kind=kind):
                self.assertTrue(delivery_keys(item) & delivery_keys(translated))
                self.assertTrue(events.repeated_announcement(item, {}, {'recent': translated}))
        title, body, copy = CASES[coverage.STAKE]
        item = story(title, body)
        other = dict(title=copy.replace('골드만삭스', '모건스탠리'), ts=item['pub'])
        self.assertFalse(events.repeated_announcement(item, {}, {'old': other}))

    def test_publisher_portfolio_and_visual_guards_are_independent(self):
        title, body, _ = CASES[coverage.RECORD]
        for item in (dict(story(title, body), url='https://blockmedia.co.kr/a'),
                     story(title + ' on Solana', body),
                     story(title, '코인데스크코리아 인용. ' + body)):
            self.assertTrue(editor._is_hard_blocked(item)[0])
        for caption in ('#LTC', '#솔라나', '도지코인 등장', '#SUI'):
            self.assertTrue(quality.publication_scope_reason(story(title, body), caption))
        self.assertTrue(images.outside_coin_art('https://example.org/LTC-logo.png'))
        self.assertFalse(images.outside_coin_art('https://example.org/bank-building.jpg'))
