"""Offline review of public measures. All article clocks are relative to this test."""
from contextlib import redirect_stdout
from datetime import datetime, timedelta, timezone
from io import StringIO
import unittest
from unittest.mock import Mock, patch

import doorinews_editor as editor
import news_digital_policy as digital
import news_policy_events as events
import news_quality as quality
import news_sources as sources
from news_publication import prepare_publication


VISA = ('엘살바도르, 디지털자산 투자 시민권 제도 폐지 추진',
        '엘살바도르가 디지털자산 투자자에게 시민권을 부여하는 제도의 폐지를 추진한다.',
        '엘살바도르, 디지털자산 투자 시민권 제도 폐지 추진')
LISTING = ('금융당국, 가상자산 상장 심사에 신규 보안 요건 반영…법제화 추진',
           '금융위원회는 가상자산 거래소의 상장 심사 기준 개정을 추진한다.',
           '금융위원회, 가상자산 거래소 상장 심사 기준 개정 추진')
BLOCKING = ('FIU, 미신고 가상자산 업체 9곳 접속 차단 요청',
            '금융정보분석원은 미신고 가상자산 업체 9곳의 사이트 접속 차단을 요청했다.',
            '금융정보분석원, 미신고 가상자산 사업자 9곳 접속 차단 요청')
EN_VISA = ('El Salvador plans to end its crypto citizenship program',
           'El Salvador informed the commission of plans to end its cryptocurrency citizenship program.',
           '엘살바도르, 암호화폐 투자 시민권 제도 종료 계획')
EN_LISTING = ('South Korea plans to introduce quantum security checks for crypto listings in 2027',
              "South Korea's Financial Services Commission plans to incorporate quantum security "
              "assessments into cryptocurrency listing reviews in the second half of 2027. "
              "Another measure aims to limit potential losses.",
              '한국 금융위원회, 2027년 가상자산 상장 심사에 양자컴퓨터 보안 기준 도입 추진')


class DigitalPolicyTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime.now(timezone.utc)
        self.enterContext(patch.object(digital, 'ENABLED_AT', self.now - timedelta(hours=3)))
        self.enterContext(redirect_stdout(StringIO()))

    def row(self, case=VISA, **changes):
        return dict({'title': case[0], 'article_text': case[1], '_source_kind': 'article_body',
                     'pub': self.now.isoformat(), 'url': 'https://crypto.news/policy-news/'}, **changes)

    def test_feed_and_article_gates_without_ticker(self):
        for case in (VISA, EN_VISA, LISTING, BLOCKING, EN_LISTING,
                     ('정부, 해외 가상자산사업자 등록 의무 신설', '정부가 해외 가상자산사업자 등록 의무를 신설했다.'),
                     ('미국, 스테이블코인 준비금 기준 강화', '미국 정부는 스테이블코인 준비금 기준을 강화했다.'),
                     ('브라질, 가상자산 해외송금 외환신고 대상에 편입', '브라질이 가상자산 해외송금을 외환신고 대상에 편입한다.'),
                     ('핀란드, 디지털자산 과세 시행 연기', '핀란드 정부는 디지털자산 과세 시행을 연기했다.'),
                     ('캐나다, 가상자산 거래소의 정보 자동교환 의무화 추진',
                      '캐나다 정부가 가상자산 거래소의 거래정보 자동교환을 의무화할 계획이다.'),
                     ('호주 금융정보분석센터, 암호화폐 ATM 사업자 등록 취소',
                      '호주 금융정보분석센터가 암호화폐 ATM 사업자의 등록을 취소했다.')):
            with self.subTest(title=case[0]):
                story = self.row(case)
                self.assertEqual(quality.primary_policy_event(story), digital.POLICY)
                self.assertTrue(quality.limited_rollout(story))
                self.assertIn(digital.NOTES[digital.POLICY], editor._scope_guidance(story['title']))
                self.assertTrue(editor.matches_keywords(story, [], [], []), editor._is_hard_blocked(story))
                del story['article_text'], story['_source_kind']
                self.assertTrue(editor.matches_keywords(story, [], [], []))

    def test_linked_sentences_and_confirmed_policy_do_not_require_prediction_words(self):
        body = '엘살바도르가 디지털자산 투자에 따른 시민권 제도를 검토했다. 해당 제도는 폐지를 추진한다.'
        self.assertFalse(digital.evidence_reason(VISA[0], body))
        self.assertTrue(digital.caption_reason(digital.POLICY, *VISA[:2],
                                              '캐나다, 디지털자산 투자 시민권 제도 폐지 추진'))
        self.assertFalse(digital.caption_reason(
            digital.POLICY, '미국, 스테이블코인 준비금 기준 강화',
            '미국 정부는 스테이블코인 준비금 기준을 강화했다.', '미국, 스테이블코인 준비금 기준 강화'))

    def test_no_carryover_unsupported_sources_or_banned_outlet(self):
        stale = (digital.ENABLED_AT - timedelta(seconds=1)).isoformat()
        for changes in ({'pub': stale}, {'page_published_at': stale}, {'pub': ''},
                        {'pub': (self.now - timedelta(minutes=130)).isoformat()},
                        {'pub': (self.now + timedelta(hours=1)).isoformat()},
                        {'_source_kind': 'title_only'}, {'_source_kind': 'rss_description'},
                        {'article_text': ''}, {'article_text': VISA[0]},
                        {'article_text': '일본 정부가 디지털자산 투자 시민권 제도 폐지를 추진했다.'},
                        {'article_text': '엘살바도르가 시민권 제도 폐지를 추진한다. 디지털자산 가격은 올랐다.'},
                        {'article_text': '엘살바도르가 디지털자산 투자 시민권 제도 폐지설을 부인했다.'},
                        {'url': 'https://www.blockmedia.co.kr/policy-news/'}):
            with self.subTest(changes=changes):
                self.assertTrue(editor._is_hard_blocked(self.row(**changes))[0])

    def test_no_new_route_for_commentary_private_sales_or_predictions(self):
        for title in ('전문가, 정부에 디지털자산 소득세 폐지 요구', '은행, 한국 정부에 디지털자산 세제 완화 요청',
                      '정부의 가상자산 산업 발전을 기대한다', '미국 디지털자산 투자 시민권 제도 폐지설 부인',
                      '일본 거래소, 자체 가상자산 상장 심사 기준 개정', '암호화폐 과세 유예 촉구',
                      '정부의 규제 완화 가능성에 가상자산 급등', '미국, 일반 투자 이민 제도 폐지 추진',
                      '한국 정부의 디지털자산 과세 유예를 촉구하는 시민단체',
                      'US crypto investors plan to end private fund', 'Government could end crypto ban',
                      '금융당국, 디지털자산 가격 전망 발표', '스테이블코인 송금 서비스 출시',
                      '정부, 디지털자산 경쟁력 확보 필요', 'Crypto firms launch a citizenship service'):
            with self.subTest(title=title):
                self.assertFalse(digital.scope(title))
        self.assertTrue(sources.domestic_economy('금융위원회, 가상자산 상장 심사 기준 개정 추진'))
        self.assertFalse(sources.domestic_economy(VISA[0]))

    def test_public_listing_review_must_have_evidence_and_not_be_a_loss_tally(self):
        for title in ('Canada adds security checks for digital asset listings',
                      'Japan proposes new cryptocurrency listing reviews',
                      'EU regulators impose screening before crypto listings'):
            self.assertEqual(digital.scope(title), digital.POLICY)
        for title in ('South Korean exchange introduces crypto listing checks',
                      'South Korea could introduce security checks for crypto listings',
                      'South Korea launches new crypto listings'):
            self.assertFalse(digital.scope(title))
        for changes in (
            {'article_text': 'A South Korean exchange introduces its own crypto listing checks.'},
            {'article_text': 'Japan plans to introduce security checks for crypto listings.'},
            {'_source_kind': 'rss_description'},
            {'url': 'https://www.blockmedia.co.kr/crypto'},
            {'title': EN_LISTING[0] + ' as annual losses mount'},
        ):
            with self.subTest(changes=changes):
                self.assertTrue(editor._is_hard_blocked(self.row(EN_LISTING, **changes))[0])

    def test_listing_reprint_requires_same_measure_jurisdiction_year_and_stage(self):
        title = EN_LISTING[0]
        previous = {'a': {'title': '금융당국, 가상자산 상장 심사에 양자컴퓨터 대응력 반영 추진',
                          'summary': '#금융위원회, #가상자산 상장 심사 보안 요건 도입 추진\n\n• 2027년 하반기 적용 계획',
                          'ts': self.now.isoformat()}}
        self.assertTrue(events.repeated_announcement(self.row(EN_LISTING), previous))
        self.assertTrue(events.repeated_announcement(self.row(EN_LISTING), {}, previous))
        for other in (title.replace('South Korea', 'Japan'), title.replace('2027', '2028'),
                      title.replace('quantum', 'liquidity'), title.replace('in 2027', ''),
                      title.replace('plans to introduce', 'introduces'),
                      title.replace('plans to introduce', 'plans to delay')):
            with self.subTest(title=other):
                self.assertFalse(events.repeated_announcement(self.row(title=other), previous))

    def test_older_approval_routes_keep_their_own_cutoff_and_get_terms_guidance(self):
        old = self.row(title='美 재무부, 주 정부 차원 스테이블코인 감독 규정 확정')
        self.assertNotEqual(quality.channel_scope_reason(old), digital.POLICY)
        self.assertNotEqual(quality.primary_policy_event(old), digital.POLICY)
        self.assertIn(digital.TRANSITION, editor._scope_guidance(old['title']))
        self.assertNotIn(digital.TRANSITION, editor._scope_guidance('주간 암호화폐 시황'))

    def test_reprints_across_languages_and_team_posts(self):
        for case, same, different in (
            (VISA, EN_VISA[0], '엘살바도르, 디지털자산 투자 시민권 제도 폐지 시행'),
            (BLOCKING, '금융정보분석원, 미등록 암호화폐 업체 9곳 접속 차단 요청',
             '금융정보분석원, 미등록 암호화폐 업체 9곳 접속 차단 완료'),
            (('이란 중앙은행, 디지털리알 금융거래 감시 강화',),
             'Iran’s central bank says digital rial will tighten transaction monitoring',
             '이란 중앙은행, 디지털리알 도입 연기'),
        ):
            with self.subTest(title=case[0]):
                rows = {'1': {'title': '#' + case[0], 'ts': self.now.isoformat()}}
                self.assertTrue(events.repeated_announcement(self.row(title=same), rows))
                self.assertTrue(events.repeated_announcement(self.row(title=same), {}, rows))
                self.assertFalse(events.repeated_announcement(self.row(title=different), rows))
                rows['1']['ts'] = (self.now - timedelta(hours=74)).isoformat()
                self.assertFalse(events.repeated_announcement(self.row(title=same), rows))

    def test_reporting_cohort_and_years(self):
        previous = {'a': {'title': '#암호화폐 거래정보 자동교환 체계 #CARF 79개 관할권 참여',
                          'summary': '2027년 첫 정보교환 시작, 2026년 거래분 대상', 'ts': self.now.isoformat()}}
        row = self.row(title='Crypto tax authorities to start sharing 2026 trading records in 2027',
                       desc='79 jurisdictions committed to CARF information sharing')
        self.assertTrue(events.repeated_announcement(row, {}, previous))
        self.assertFalse(events.repeated_announcement(dict(row, title=row['title'] + ' delayed'), {}, previous))
        row['desc'] = row['desc'].replace('79', '85')
        self.assertFalse(events.repeated_announcement(row, {}, previous))

    def test_stage_and_final_tags(self):
        for case in (VISA, EN_VISA, LISTING, BLOCKING, EN_LISTING):
            with self.subTest(title=case[0]), patch.object(editor, '_rewrite_summary', return_value=case[2]):
                caption = editor.build_message(self.row(case))
                self.assertTrue(caption)
                self.assertIn('#', caption.partition('🌐')[0])
                self.assertTrue(caption.endswith(' '.join(editor.FIXED_FOOTER_TAGS)))
        for case, bad in ((VISA, '엘살바도르 디지털자산 투자 시민권 폐지 확정'),
                          (VISA, '엘살바도르가 디지털자산 투자 시민권 제도를 도입할 계획'),
                          (LISTING, '금융당국, 암호화폐 상장 심사 기준 개정 완료'),
                          (BLOCKING, '금융정보분석원, 가상자산 업체 접속 차단 완료')):
            with self.subTest(bad=bad), patch.object(editor, '_rewrite_summary', return_value=bad):
                self.assertFalse(editor.build_message(self.row(case)))
        text = VISA[2] + '\n\n• 비트코인·테더를 납부하는 제도'
        with patch.object(editor, '_rewrite_summary', return_value=text):
            caption = editor.build_message(self.row())
            body = caption.partition('🌐')[0]
            self.assertIn('#시민권', body)
            self.assertIn(' · ', body)
            self.assertNotIn('#비트코인', body)
            self.assertNotIn('#BTC', body)
            self.assertEqual(caption.count('#비트코인'), 1)
            self.assertEqual(caption.count('#BTC'), 1)

    def test_no_post_without_duplicate_review_and_usable_image(self):
        with patch.object(editor, '_rewrite_summary', return_value=VISA[2]):
            for status in ('duplicate', 'new'):
                selector = Mock(return_value=(None, []))
                result = prepare_publication(self.row(), editor.build_message, None, 'offline',
                                             selector=selector, event_review=lambda _: {'status': status})
                self.assertEqual(result['status'], 'held')
                self.assertEqual(selector.call_count, int(status == 'new'))
