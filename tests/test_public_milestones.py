import re
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import Mock, patch

import doorinews_editor as editor
import news_images as images
import news_policy_events as events
import news_public_milestones as rules
import news_quality as quality


def story(title, body=''):
    now = datetime.now(timezone.utc)
    item = dict(title=title, desc='', pub=now.isoformat(), src='뉴시스',
                url='https://www.newsis.com/view/example')
    if body:
        item.update(article_text=body, _source_kind='article')
    return item


class PublicMilestonesTests(unittest.TestCase):
    def test_other_regions_and_institutions(self):
        cases = [
            (rules.EMERGENCY, '미 오하이오주, 사이버 공격에 비상사태 선포',
             '미국 오하이오주는 주정부 전산망에 대한 사이버 공격으로 비상사태를 선포했다.',
             '미국 오하이오주가 사이버 공격에 대응해 비상사태를 선포함'),
            (rules.DEVELOPMENT, 'Ethereum records 10-year high in open-source contributors',
             'Ethereum set a record with 950 contributors working on 76 open source projects this year.',
             '이더리움 오픈소스 개발자 950명, 프로젝트 76개에 참여하며 역대 최다 기록'),
            (rules.TRANSFER, 'Brazil tightens gambling rules on crypto transfers',
             'Brazil now allows banks to restrict crypto transfers tied to illegal gambling.',
             '브라질 은행이 불법 도박 관련 암호화폐 송금을 제한할 수 있게 됨'),
            (rules.BASKET, '환율지수 개편, 통화 바스켓에서 엔화 비중 확대',
             '중앙은행은 환율지수의 통화 바스켓에서 엔화 비중을 12%로 확대했다.',
             '중앙은행, 환율지수 통화 바스켓에서 엔화 비중을 12%로 확대함'),
            (rules.MINING, '비트코인 채굴 난이도 사상 첫 연간 하락',
             '비트코인 채굴 난이도가 지난해 사상 처음으로 연간 하락세를 기록하며 7% 낮아졌다.',
             '비트코인 채굴 난이도, 지난해 7% 하락하며 연간 기준 첫 감소'),
        ]
        for kind, title, source, summary in cases:
            with self.subTest(kind=kind):
                row = story(title, source)
                self.assertEqual(quality.channel_scope_reason(row), kind)
                self.assertTrue(editor.matches_keywords(story(title), [], [], []))
                self.assertFalse(quality.policy_event_intake_reason(row))
                self.assertTrue(events.evidence_reason(kind, story(title, title)))
                self.assertTrue(events.evidence_reason(kind, dict(row, _source_kind='rss_description')))
                old = (rules.ENABLED_AT - timedelta(minutes=5)).isoformat()
                self.assertTrue(quality.policy_event_intake_reason(dict(row, pub=old)))
                self.assertTrue(quality.policy_event_intake_reason(dict(row, page_published_at=old)))
                with patch.object(editor, '_rewrite_summary', return_value=summary):
                    msg = editor.build_message(row)
                self.assertTrue(msg, row.get('_preparation_reason'))
                body = msg.split('🌐')[0]
                self.assertGreaterEqual(len(set(re.findall(r'#\w+', body))), 2)
                self.assertNotRegex(body, r'#(?:BTC|비트코인)|\w#|[·•]#')
                self.assertTrue(msg.endswith(' '.join(editor.FIXED_FOOTER_TAGS)))

    def test_do_not_promote_noise(self):
        for title in [
            'US Bitcoin ETF weekly net outflows', 'Ethereum price prediction: record 3-year high',
            '비트코인 고래 지난해 보유량 20% 증가', '올해 코인 시장 전망과 고용대책',
            '비트코인 채굴 난이도 오늘 하락', '솔라나 연간 오픈소스 개발자 3천 명 역대 최다',
            '은행 AI 해킹 공포에 비상사태 가능성', '법안 부결, AI 사고 신고 의무 무산',
            '중국 위안화 환율 0.3% 상승', '유명 기업 개인정보 유출 추정',
            '한국 개인정보 유출 우려에 사이트 중단', 'SUI first annual spot ETF net sales',
        ]:
            with self.subTest(title=title):
                self.assertFalse(rules.scope(title))
        title = '주정부가 사이버 공격 대응 비상사태 선포'
        self.assertTrue(editor._is_hard_blocked(dict(story(title), url='https://blockmedia.co.kr/archives/3'))[0])
        self.assertTrue(events.evidence_reason(rules.EMERGENCY, story(title, '정부는 사이버 공격에 비상사태를 선포하지 않았다.')))
        self.assertTrue(events.evidence_reason(rules.ETF, story('Bitcoin ETFs see first annual net outflows',
            'Bitcoin futures ETFs saw their first annual net outflows of $3 billion last year.')))
        self.assertTrue(rules.caption_reason(rules.BRIEFING, '공습 전 위협이 임박했다고 판단하지 않았다', '',
                                            '정보당국이 위협이 임박했다고 판단함'))
        self.assertTrue(rules.caption_reason(rules.SAFETY, 'AI 사고 신고 의무화', '사고 후 48시간',
                                            'AI 사고가 발생하면 24시간 안에 신고해야 함'))

    def test_distinguish_year_and_coin(self):
        title = '미국 현물 비트코인 ETF 출시 이후 첫 연간 순유출'
        prior = story('US spot Bitcoin ETFs report first annual net outflows', '')
        prior.update(summary='2026년 미국 비트코인 현물 ETF 첫 연간 순유출', ts=prior['pub'])
        self.assertTrue(events.repeated_announcement(story(title), {}, {'test':prior}, '2026년 첫 연간 순유출'))
        self.assertFalse(events.repeated_announcement(story(title), {}, {'test':prior}, '2027년 첫 연간 순유출'))
        self.assertFalse(events.repeated_announcement(story(title.replace('비트코인','이더리움')), {}, {'test':prior}, '2026년 첫 연간 순유출'))

    def test_changed_backup_bytes_never_reach_review(self):
        row = story('미국 법무부 암호화폐 몰수 소송')
        review = Mock()
        with patch.object(images, 'image_candidates', return_value=[]):
            image, attempts = images.select_image(row, '미국 법무부가 몰수 소송 제기', None, 'mock',
                                                   fetch=lambda url: b'replaced', review=review)
        self.assertIsNone(image)
        self.assertTrue(any('원본 변경' in a['reason'] for a in attempts))
        review.assert_not_called()
        self.assertIsNone(images.public_art(row, '영국의 자산 관리 규정'))
        self.assertTrue(images.outside_coin_art('https://cdn.example.org/solana-logo.png'))
