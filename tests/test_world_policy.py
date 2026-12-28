"""Manual regression cases. Never send a post or require a dated test article."""
from contextlib import redirect_stdout
from datetime import datetime, timedelta, timezone
from io import StringIO
from unittest import TestCase
from unittest.mock import patch
from urllib.parse import urlsplit

import doorinews_editor as editor
import news_domestic_press as press
import news_policy_events as events
import news_quality as quality
import news_sources as feeds
import news_world_policy as world
from news_source_cleanup import extract_article_text
from news_telegram import delivery_keys


STRIKE = '미국, 쿠바 전격 공습…아바나 군사시설 파괴 [종합]'
CUT = 'OPEC+ agrees to cut oil production by 200,000 barrels per day'
RATE = 'Fed cuts rates by 25 basis points'
CASES = {
    STRIKE: ('도널드 트럼프 미국 대통령이 쿠바 군사시설을 정밀 타격했다고 밝혔다.',
             '미국이 쿠바 군사시설을 공습했다고 트럼프 대통령이 밝힘'),
    CUT: ('OPEC+ agreed to cut oil production by 200,000 barrels per day.',
          '석유수출국기구와 비회원국이 원유 하루 20만 배럴 감산에 합의함'),
    RATE: ('The Federal Reserve cut interest rates by 25 basis points to 4.25%.',
           '미국 연준이 기준금리를 0.25%p 인하해 연 4.25%로 결정함'),
}


class WorldPolicyTests(TestCase):
    def setUp(self):
        self.now = datetime.now(timezone.utc)
        self.start = self.now - timedelta(minutes=45)
        switch = patch.object(world, 'ENABLED_AT', self.start)
        switch.start()
        self.addCleanup(switch.stop)

    def row(self, title, **fields):
        return dict({'title': title, 'url': 'https://example.org/report',
                     'pub': self.now.isoformat()}, **fields)

    def test_confirmed_decisions_and_actions_across_languages(self):
        for category, titles in (
            (world.CONFLICT, (STRIKE, '트럼프 “쿠바 정밀 타격…추가 도발 시 더 강력한 공격”',
                              '미국, 쿠바 드론 보관시설 공습…"현재 추가 공격 계획 없어"',
                              '이스라엘·하마스, 휴전 합의', '러시아와 우크라이나 휴전 발효',
                              'US launches precision strikes against Iran',
                              'Russia and Ukraine agree on a ceasefire')),
            (world.OIL, (CUT, 'OPEC+, 하루 20만 배럴 감산 결정', '석유수출국기구, 감산 연장 합의',
                         '사우디아라비아, 원유 수출 중단', '미국, 전략비축유 500만 배럴 방출 결정',
                         '이란, 호르무즈 해협 봉쇄로 원유 수송 중단',
                         'US releases strategic petroleum reserves', 'Saudi Arabia resumes oil exports')),
            (world.RATE, (RATE, '일본은행, 단기 정책금리 0.25%p 인상',
                          'ECB, 정책금리 인상…예금금리 연 2.75%', 'BOJ holds rates at 1.5%',
                          '중국 인민은행, 대출우대금리 동결', '영란은행 기준금리 인하 결정')),
        ):
            for title in titles:
                with self.subTest(title=title), redirect_stdout(StringIO()):
                    row = self.row(title)
                    self.assertEqual(quality.primary_policy_event(row), category)
                    self.assertTrue(quality.limited_rollout(row))
                    self.assertTrue(editor.matches_keywords(row, [], [], []))
                    self.assertIn(world.NOTES[category], editor._scope_guidance(title))
        self.assertTrue(feeds.domestic_economy('한국은행 기준금리 동결'))
        self.assertFalse(world.scope('한국은행 기준금리 동결'))

    def test_reactions_threats_probabilities_and_prices_are_not_decisions(self):
        for title in (
            '트럼프 "쿠바 추가 공습 계획 없어…보복 시 입장 바뀔 수 있어"',
            '미국의 쿠바 공습 규탄한 각국, 자제 촉구', '쿠바 대통령 “美 공습 제한적…확전 피하되 침략 격퇴”',
            '미국, 쿠바 공습 검토', '미국 쿠바 공습에 국제 유가 4% 급등', '미국, 쿠바 여행경보 조정',
            '이란·이스라엘 휴전 합의 무산', 'US may launch airstrikes on Iran',
            'OPEC weighs crude output cuts', '사우디 원유 수출 중단 가능성', '국제 유가 2% 상승',
            '중동 원유 수출 1280만배럴 회복…호르무즈 통항은 저조', '이란 호르무즈 해협 봉쇄 위협',
            '연준, 금리 인상하나⋯월가는 과잉 긴축 경고', '연준 금리 인하 시사', 'ECB 정책금리 동결 전망',
            '일본은행, 엔화 약세에 인플레 우려 확대…추가 금리 인상 가능성',
            'Trump Slams Fed as Traders See 85% Chance of January Rate Hike',
            'Fed rate cuts priced in', 'Bitcoin reaction as Fed raises rates',
            '연준, 금리 인상에 시장 급락', '이란, 호르무즈 해협 봉쇄 안 해',
            '이란 호르무즈 해협 봉쇄에 유가 5% 치솟아',
            '호르무즈 재개방 기대감 커져', '이란 호르무즈 해협 봉쇄 해제 낙관론',
            'Optimism grows over reopening the Strait of Hormuz',
            '미국 기준금리 인하', '저축은행, 예금금리 인상', '금리 인상에 은행주가 급등',
        ):
            with self.subTest(title=title):
                self.assertFalse(world.scope(title))

    def test_date_source_and_bans_still_apply(self):
        for title, (body, _) in CASES.items():
            row = self.row(title, article_text=body, _source_kind='article_body')
            with self.subTest(title=title):
                self.assertFalse(editor._is_hard_blocked(row)[0])
                for fields in (
                    {'url': 'https://www.blockmedia.co.kr/archives/123'},
                    {'pub': self.start.isoformat()}, {'page_published_at': self.start.isoformat()},
                    {'pub': (self.now + timedelta(hours=1)).isoformat()},
                    {'article_text': ''}, {'article_text': title}, {'_source_kind': 'rss_description'},
                    {'_source_kind': 'title_only'}, {'article_text': '관련 내용이 확인되지 않았습니다.'},
                ):
                    with self.subTest(fields=fields):
                        self.assertTrue(editor._is_hard_blocked(dict(row, **fields))[0])
                with patch.object(world, 'ENABLED_AT', self.now - timedelta(hours=7)):
                    self.assertTrue(quality.policy_event_intake_reason(
                        dict(row, pub=(self.now - timedelta(hours=3)).isoformat())))

    def test_evidence_requires_the_same_subject_action_and_direction(self):
        for title, body in (
            (STRIKE, '미국이 쿠바 공습을 검토 중이라고 전했다.'),
            (STRIKE, '쿠바가 미국을 공습했다.'), (STRIKE, '미국은 쿠바에 관해 설명했다. 러시아가 우크라이나를 공습했다.'),
            (RATE, 'The Fed held its rates unchanged.'), (RATE, 'ECB cuts rates by 25 basis points.'),
            (CUT, 'OPEC+ decided to increase oil production.'),
            ('미국, 전략비축유 방출', '미국은 전략비축유를 방출하지 않았다.'),
        ):
            with self.subTest(title=title, body=body):
                self.assertTrue(quality.policy_event_intake_reason(self.row(title, article_text=body)))

    def test_posted_and_team_reprints_but_not_new_stages(self):
        for title, reprint, new in (
            (STRIKE, '트럼프 "쿠바 정밀 타격…해군 시설과 군 조선소 파괴"', '쿠바, 미국에 보복 공습'),
            (STRIKE, 'US launches airstrikes on Cuba', '미국·쿠바, 휴전 합의'),
            (STRIKE, '트럼프 “쿠바 공습 성공적”', '미국, 이란 공습'),
            (CUT, 'OPEC+, 하루 20만 배럴 감산', 'OPEC+, 원유 감산 연장'),
            ('이란, 호르무즈 해협 전격 봉쇄', 'Strait of Hormuz closed', '이란, 호르무즈 해협 봉쇄 해제'),
            (RATE, '미 연준, 기준금리 0.25%p 인하', '일본은행, 기준금리 인하'),
            (RATE, 'Federal Reserve lowers interest rates', 'Fed holds rates at 4.25%'),
        ):
            with self.subTest(title=title, other=reprint):
                history = {'team': {'title': '#' + reprint, 'ts': self.now.isoformat()}}
                self.assertTrue(events.repeated_announcement(self.row(title), {}, history))
                self.assertTrue(events.repeated_announcement(self.row(title), history))
                self.assertFalse(events.repeated_announcement(self.row(new), history))
                history['team']['ts'] = (self.now - timedelta(days=4)).isoformat()
                self.assertFalse(events.repeated_announcement(self.row(title), history))

    def test_nearly_identical_followups_and_uncertain_deliveries(self):
        for old, same, new in (
            ('이란, 호르무즈 해협 전격 봉쇄', 'Strait of Hormuz closed', '이란, 호르무즈 해협 전격 봉쇄 해제'),
            ('OPEC+, 하루 20만 배럴 감산 결정', CUT, 'OPEC+, 하루 20만 배럴 감산 연장 결정'),
            ('미 연준, 기준금리 0.25%p 인하', RATE, '미 연준, 기준금리 0.25%p 인상'),
            ('러시아·우크라이나, 휴전 합의', '우크라이나·러시아 휴전 합의', '러시아·우크라이나, 휴전 합의 발효'),
        ):
            with self.subTest(old=old):
                prior = self.row(old)
                other = self.row(same, url='https://example.org/second')
                followup = self.row(new, url='https://example.org/followup')
                keys = delivery_keys(prior)
                self.assertFalse(keys.isdisjoint(delivery_keys(other)))
                self.assertTrue(keys.isdisjoint(delivery_keys(followup)))
                self.assertFalse(editor.is_semantically_duplicate(
                    followup, [editor.build_story_signature(prior)], [old]))
                # A candidate with no photo never reserves a different source.
                self.assertFalse(editor.is_semantically_duplicate(other, [], [old]))
                other['_channel_history'] = {'team': dict(prior, ts=self.now.isoformat())}
                self.assertEqual(editor.review_article_event(other, same, {})['status'], 'duplicate')

    def test_site_strikes_and_expired_truces_follow_the_same_event_across_sources(self):
        end = '러시아·우크라이나, 성탄 휴전 종료 직후 교전 재개'
        for original, headline, body in (
            (STRIKE, '트럼프 “쿠바 타격…군사 시설·해군 조선소 파괴”',
             '도널드 트럼프 대통령은 미군이 쿠바 군사시설을 타격했다고 밝혔다.'),
            (STRIKE, '미군, 쿠바 미사일 기지 폭격', '미국이 쿠바 군 기지를 폭격했다.'),
            (STRIKE, 'US strikes Cuban military facilities', 'US forces struck missile sites in Cuba.'),
            (end, '러·우, 성탄 휴전 끝난 뒤 공방 재개', '러시아와 우크라이나의 성탄 휴전이 끝났다. 양측은 다시 교전을 벌였다.'),
            (end, 'Russia and Ukraine resume fighting after Christmas ceasefire ends',
             'Fighting resumed between Russia and Ukraine after the truce expired.'),
        ):
            with self.subTest(headline=headline):
                row = self.row(headline, article_text=body, _source_kind='article_body')
                self.assertEqual(quality.primary_policy_event(row), world.CONFLICT)
                self.assertFalse(quality.policy_event_intake_reason(row))
                self.assertFalse(world.caption_reason(world.CONFLICT, headline, body, original))
                prior = {'team': {'title': '🚨', 'ts': self.now.isoformat(),
                                  'summary': '🚨\\n#' + original}}
                self.assertTrue(events.repeated_announcement(row, {}, prior))
                bot = {'bot': dict(row, ts=self.now.isoformat())}
                self.assertTrue(events.repeated_announcement(self.row(original), bot))
                self.assertFalse(delivery_keys(row).isdisjoint(delivery_keys(self.row(original))))

    def test_site_and_truce_wording_alone_is_not_confirmation(self):
        for title in ('미국 제재로 쿠바 경제 타격', '미군, 쿠바 군사 시설 타격 훈련',
                      '미군, 쿠바 미사일 기지 폭격 검토', '미국, 쿠바 군사시설 타격 준비',
                      '미국, 쿠바 군사시설 타격 부인', '미국, 쿠바 군사시설 타격할 수도',
                      '미국, 쿠바 미사일 기지 폭격 예정', '미국의 쿠바 군사시설 타격에 유가 급등',
                      'US could strike Cuban military sites', 'Will the US strike Cuban military bases?',
                      'US strikes deal on Cuban military bases', 'US bombs found near Cuban military sites',
                      'Russia and Ukraine resume talks after ceasefire ends',
                      'Russia and Ukraine will resume fighting after the ceasefire ends',
                      '러·우, 휴전이 끝나면 공습 재개', '러·우, 휴전 종료 앞두고 긴장',
                      '러·우 휴전이 끝나기 전 협상 재개', '러·우 휴전이 끝난다면 교전 재개'):
            with self.subTest(title=title):
                self.assertFalse(world.scope(title))

    def test_channel_banner_is_not_the_headline(self):
        for banner in ('📝📝📝📝', '🚨', '[속보]', 'BREAKING NEWS', ''):
            with self.subTest(banner=banner):
                team = {'title': banner, 'ts': self.now.isoformat(),
                        'summary': banner + '\n\n#미국 이 #쿠바 군사시설을 #공습 했다고 발표'}
                self.assertTrue(events.repeated_announcement(self.row(STRIKE), {}, {'post': team}))
                self.assertFalse(events.repeated_announcement(self.row('쿠바, 미국에 보복 공습'), {}, {'post': team}))
        for title in ('유럽 증시 하락', '📝'):
            self.assertIsNone(world.announcement(title, '유럽 증시 하락\n미국 쿠바 공습은 배경으로 거론'))

    def test_mediator_does_not_change_parties_or_hide_a_new_stage(self):
        start = '트럼프 중재로 러·우 성탄절 휴전 돌입…48시간 교전 중단'
        prior = {'post': {'title': start, 'ts': self.now.isoformat()}}
        for title in ('러시아·우크라이나, 휴전 발효', '러시아와 우크라이나, 미국 중재로 휴전 시작',
                      'US-brokered ceasefire between Russia and Ukraine begins',
                      'Russia and Ukraine begin ceasefire mediated by the US'):
            with self.subTest(title=title):
                self.assertTrue(events.repeated_announcement(self.row(title), prior))
        for title in ('성탄 휴전 끝나자 공방 재개…우크라서 러 공습', '러시아·미국 휴전 발효'):
            self.assertTrue(world.scope(title))
            self.assertFalse(events.repeated_announcement(self.row(title), prior))

    def test_caption_has_relevant_body_tags_and_unchanged_footer(self):
        for title, (body, summary) in CASES.items():
            row = self.row(title, article_text=body, _source_kind='article_body')
            with self.subTest(title=title), patch.object(editor, '_rewrite_summary', return_value=summary):
                caption = editor.build_message(row)
                self.assertTrue(caption, row.get('_preparation_reason'))
                self.assertTrue(quality.valid_caption(caption))
                content, _, footer = caption.partition('🌐')
                self.assertIn('#', content)
                self.assertNotIn('#비트코인', content)
                self.assertIn(' '.join(editor.FIXED_FOOTER_TAGS), footer)
        for bad in ('연준 기준금리 0.25% 인하', '연준 기준금리 0.50%p 인하',
                    '연준 기준금리 0.25%p 인상', '일본은행 기준금리 0.25%p 인하'):
            self.assertTrue(world.caption_reason(world.RATE, RATE, CASES[RATE][0], bad))

    def test_domestic_feeds_are_narrow_and_must_match_the_article(self):
        for url in press.KBS, press.TV, press.EPOCH:
            host = urlsplit(url).hostname
            state = {'source_baselines': {url: {'activated_at': (self.now - timedelta(days=3)).isoformat()}}}
            stories = [self.row(title, url=f'https://{host}/item/{n}')
                       for n, title in enumerate((STRIKE, RATE, CUT, '국제 유가 반등', '주간 정치 뉴스'))]
            rows = feeds.rollout_candidates(stories, url, state, self.now)
            self.assertEqual([s['title'] for s in rows], [STRIKE, RATE, CUT])
            for row in rows:
                enriched = dict(row, article_text=CASES[row['title']][0])
                self.assertTrue(feeds.new_source_reason(enriched))
                self.assertFalse(feeds.new_source_reason(dict(enriched, page_published_at=row['pub'])))

    def test_rate_range_and_change_are_not_interchangeable(self):
        body = 'The Federal Reserve lowered rates by 25 basis points from 4.50%-4.75% to 4.25%-4.50%.'
        self.assertFalse(world.evidence_reason(world.RATE, RATE, body))
        self.assertTrue(world.evidence_reason(world.RATE, 'Fed cuts rates by 50 basis points', body))
        for summary in ('연준이 기준금리 목표 범위를 4.25~4.50%로 0.25%p 인하함',
                        '미국 연준이 금리를 25bp 인하함'):
            self.assertFalse(world.caption_reason(world.RATE, RATE, body, summary))
        for value in ('4.25%', '4.50~4.75%', '4.25~4.75%', '25%p'):
            self.assertTrue(world.caption_reason(world.RATE, RATE, body, f'연준이 금리를 {value}로 인하함'))

    def test_only_anchor_followed_by_report_can_span_two_tv_sections(self):
        url = 'https://news.tvchosun.com/site/data/html_dir/2026/02/01/2026020190001.html'
        meta = f'<meta property="og:url" content="{url}"><meta property="og:title" content="{STRIKE}">'
        anchor = '<div class="text-box"><p>[앵커]<br>이란과 전쟁 중인 미국이 쿠바를 공습했습니다.</p></div>'
        report = '<div class="text-box"><p>[리포트]<br>' + '현장 보도 내용입니다. ' * 20 + '</p></div>'
        body = extract_article_text(meta + anchor + report, url, STRIKE)
        self.assertIn('[리포트]', body)
        self.assertFalse(world.evidence_reason(world.CONFLICT, STRIKE, body))
        for sections in (report + anchor, anchor + report + report, report + report,
                         anchor + report.replace('[리포트]', '[다른 기사]')):
            self.assertFalse(extract_article_text(meta + sections, url, STRIKE))
        self.assertFalse(extract_article_text(meta + anchor + report, url, '다른 제목'))
