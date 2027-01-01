import re
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import doorinews_editor as editor
import news_policy_events as events
import news_quality as quality
import news_service_updates as rules
from news_images import outside_coin_art


def story(title, body=''):
    row = dict(title=title, desc='', url='https://www.newsis.com/view/example',
               src='뉴시스 경제', pub=datetime.now(timezone.utc).isoformat())
    if body:
        row.update(article_text=body, _source_kind='article')
    return row


class ServiceUpdatesTests(unittest.TestCase):
    def test_fresh_articles_with_other_subjects(self):
        cases = [
            (rules.BANK, '금융위, 저축은행 건전성 차등 규제 검토',
             '금융위원회가 저축은행의 자산 규모에 따라 건전성 규제를 달리 적용하는 방안을 검토하고 있다.',
             '금융위원회가 저축은행 자산 규모에 따라 건전성 규제를 다르게 적용하는 방안을 검토함'),
            (rules.WAGE, '최저임금 인상에 실업급여 기준 변경',
             '정부는 최저임금 시급을 4% 인상하고 실업급여 지급 기준을 변경했다.',
             '한국 정부가 최저임금 시급을 4% 인상하고 실업급여 지급 기준을 변경함'),
            (rules.KIOSK, 'New crypto kiosk refund law takes effect',
             'A virtual currency kiosk must now refund customers reporting fraud within the statutory deadline.',
             '미국 암호화폐 ATM 사업자에 사기 피해 고객의 신고 기한에 따른 환불 규정 적용'),
            (rules.SECURITIES, '토큰증권 제도 시행…올해 금융 정책',
             '오는 4월부터 토큰증권 제도가 시행돼 블록체인에 권리를 기록할 수 있다.',
             '한국에서 4월부터 토큰증권 제도 시행으로 블록체인에 권리 기록 허용'),
        ]
        for kind, title, source, caption in cases:
            with self.subTest(title=title):
                self.assertEqual(quality.channel_scope_reason(story(title)), kind)
                self.assertTrue(editor.matches_keywords(story(title), [], [], []))
                self.assertIn(rules.NOTES[kind], editor.december_guidance(title))
                row = story(title, source)
                self.assertFalse(quality.policy_event_intake_reason(row))
                self.assertTrue(events.evidence_reason(kind, story(title, title)))
                self.assertTrue(events.evidence_reason(kind, dict(row, _source_kind='rss_description')))
                with patch.object(editor, '_rewrite_summary', return_value=caption):
                    msg = editor.build_message(row)
                self.assertTrue(msg, row.get('_preparation_reason'))
                self.assertTrue(quality.valid_caption(msg))
                tags = re.findall(r'#\w+', msg.split('🌐')[0])
                self.assertGreaterEqual(len(set(tags)), 2)
                self.assertFalse(set(tags).intersection(editor.FIXED_FOOTER_TAGS))
                self.assertTrue(msg.endswith(' '.join(editor.FIXED_FOOTER_TAGS)))
                before = (rules.ENABLED_AT - timedelta(minutes=1)).isoformat()
                self.assertTrue(quality.policy_event_intake_reason(dict(row, page_published_at=before)))

    def test_unsupported_asset_publisher_and_different_entity(self):
        title = 'Kraken may withhold 18% of sale proceeds from users without tax verification'
        self.assertTrue(events.evidence_reason(rules.WITHHOLD, story(
            title, 'Coinbase may withhold 18% of sale proceeds from users without tax verification.')))
        self.assertTrue(events.evidence_reason(rules.WITHHOLD, story(
            title, 'Kraken may withhold 18% of Solana sale proceeds from users without tax verification.')))
        self.assertFalse(rules.scope('솔라나 프로토콜 해킹에 서비스 중단'))
        self.assertTrue(outside_coin_art('https://img.example.org/solana.jpg'))
        self.assertTrue(editor._is_hard_blocked(dict(story(title), url='https://www.blockmedia.co.kr/archives/915'))[0])
        self.assertFalse(rules.scope('최저임금 5% 인상 전망에 수혜주 급등'))
        self.assertFalse(rules.scope('Ethereum governance vote on security upgrade planned'))
        self.assertFalse(rules.scope('미확인 루머…가상자산사업자 ISMS 심사 변경'))

    def test_stage_and_repeated_coverage(self):
        title = 'Coinbase may withhold 18% of sale proceeds without a verified W-9'
        old = {'channel/1':dict(ts=story(title)['pub'], title='코인베이스, W-9 미제출 고객 매도대금 18% 원천징수 가능')}
        self.assertTrue(events.repeated_announcement(story(title), {}, old))
        self.assertFalse(events.repeated_announcement(story(title.replace('18%', '20%')), {}, old))
        self.assertTrue(rules.caption_reason(rules.WITHHOLD, title, title, '코인베이스가 W-9 미제출 시 매도대금 18%를 원천징수함'))
        self.assertTrue(rules.caption_reason(rules.FILING, '독일 은행 미카 신고', '미카 업무 신고',
                          '독일 은행이 미카에 따라 주문 업무 신고 후 서비스 개시'))
        self.assertFalse(quality.quantity_followup_reason(
            dict(story('미국 대통령, 자동차 관세 10% 인상 발표'), desc='추가 관세로 업계 피해가 지속')))
        self.assertTrue(quality.quantity_followup_reason(
            dict(story('미국 대통령, 자동차 관세 10% 인상 발표'), desc='해킹 추가 피해 집계')))
