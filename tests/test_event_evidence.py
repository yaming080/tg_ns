"""Offline checks, independent of the day the bot happens to run."""
import ast
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import news_asset_scope as assets
import news_event_evidence as rules
import news_images as images
import news_policy_events as events
import news_quality as quality
import news_verified_coverage as coverage
from news_publication import prepare_publication


EXAMPLES = (
    (rules.LICENSE, '새봄거래소, 부탄 디지털자산 사업 라이센스 취득',
     '부탄 규제 당국은 가상자산 거래소 새봄거래소가 사업 라이선스를 취득했다고 발표했다.',
     '새봄거래소가 부탄에서 가상자산 사업 라이선스를 취득'),
    (rules.RECOVERY, '미국, 이란 관련 디지털자산 2억 3500만 달러 압류',
     '미국 법무부는 올해 이란과 연계된 가상자산 2억3500만 달러를 압류했다고 밝혔다.',
     '미국 법무부가 이란 연계 가상자산 2억 3,500만 달러를 압류'),
    (rules.INQUIRY, 'Senator asks Kalshi for trading records',
     'The senator sent a letter to Kalshi and demanded records of unusual trades on its prediction market.',
     '미국 상원의원은 예측시장 칼시에 거래 자료 제출을 요구하는 서한을 보냄'),
    (rules.LAW, '일본, 은행법 개정안 의결',
     '일본 의회가 은행법 개정안을 의결했다고 정부가 발표했다.',
     '일본 의회가 은행법 개정안을 의결'),
    (rules.HOUSEHOLD, '정부, 소득공제 한도 800만원으로 상향',
     '정부는 소득공제 대상 금액의 한도를 연 800만 원으로 확대하기로 했다.',
     '정부가 소득공제 대상 한도를 연 800만 원으로 상향'),
    (rules.FUNDING, '산은·기은, 금융취약계층 위해 125억원 기부',
     '산업은행과 기업은행이 취약계층 대출 재원으로 125억원을 기부하는 협약을 체결했다.',
     '두 은행이 금융취약계층 지원을 위한 125억 원 기부 협약을 체결'),
    (rules.RATE, '미국 15년 만기 주담대 금리 6.35%로 상승',
     '프레디맥은 미국 15년 만기 주택담보대출 평균 금리가 6.35%로 올랐다고 발표했다.',
     '미국 15년 만기 주택담보대출 평균 금리는 6.35%로 상승'),
    (rules.INCIDENT, 'TerraBlue hack exposed cloud accounts, says filing on customer data',
     'Crypto exchange TerraBlue disclosed that the hack exposed some internal accounts. Customer data loss is still being investigated.',
     '암호화폐 거래소의 클라우드 계정 침해 사실이 확인돼 고객 정보 피해 여부를 조사 중'),
    (rules.ALERT, '아이폰 보안 취약점 악용 시도 포착',
     '보안업체 연구진은 아이폰 취약점의 악용 시도를 포착했다고 발표했다.',
     '보안업체가 아이폰 취약점 악용 시도를 포착'),
    (rules.TOOL, 'Ethereum validator security patch released for testnet',
     'Developers released a security patch for Ethereum validators on a testnet.',
     '이더리움 검증인 보안 패치를 테스트넷에 배포'),
    (rules.TRANSITION, '캐나다 정부, 기업에 양자내성암호 전환 권고',
     '캐나다 정부가 기업에 양자내성암호 전환을 권고하는 지침을 발표했다.',
     '캐나다 정부가 기업에 양자내성암호 전환을 권고'),
)


class ConfirmedEvent(unittest.TestCase):
    def test_new_subjects_and_numbers(self):
        for kind, title, body, summary in EXAMPLES:
            with self.subTest(kind=kind):
                self.assertEqual(rules.scope(title), kind)
                self.assertTrue(rules.proof(kind, title, coverage._parts(title, body)))
                self.assertFalse(coverage.caption_reason(kind, title, body, summary))
                self.assertFalse(rules.proof(kind, title, coverage._parts(title, title)))

    def test_feed_is_not_enough(self):
        for kind, title, _, _ in EXAMPLES:
            for source in ('title_only', 'rss_description'):
                self.assertTrue(events.evidence_reason(kind, dict(title=title, _source_kind=source)))
        for title in (
            '바이낸스, 부탄 가상자산 사업 허가 취득 추진',
            '바이낸스, 부탄 가상자산 정식 인가 받지 못해',
            '한국은행, 주담대 금리 평균 4% 전망',
            '시바이누 24시간 순거래소 유출액 23억1000만달러', '해킹 관련 지갑에 자금 이동',
            '거래소 해킹 손실액 증가', '거래소 해킹 피해 연간 집계 발표', '아이폰 취약점 악용 가능할까?',
            'US crypto exchange awaits regulatory approval for security services',
            'Sponsored crypto exchange wins license', 'Bitcoin price forecast after license granted',
        ):
            self.assertFalse(rules.scope(title), title)

    def test_mismatches_and_uncertainty(self):
        for kind, t, body in (
            (rules.INCIDENT, '하나은행 인니법인 7억 원 금융사고 공시',
             '우리은행이 인도네시아 법인에서 발생한 7억원 금융사고를 공시했다고 밝혔다.'),
            (rules.LICENSE, '바이낸스, 부탄 암호화폐 라이선스 획득',
             '부탄 정부는 바이낸스가 암호화폐 조건부 라이선스를 획득했다고 발표했다.'),
            (rules.INCIDENT, EXAMPLES[7][1], EXAMPLES[7][2].replace('TerraBlue', 'ExampleTwo')),
            (rules.LAW, EXAMPLES[3][1], EXAMPLES[3][2].replace('일본', '영국')),
            (rules.RATE, EXAMPLES[6][1], EXAMPLES[6][2].replace('프레디맥', '한 중개인')),
        ):
            self.assertFalse(rules.proof(kind, t, coverage._parts(t, body)), t)
        for idx, change in (
            (1, '미국이 이란 관련 가상자산 2억 3,500만 원 압류'),
            (4, '정부가 소득공제 한도 확대에 따라 800만 원을 현금 지급'),
            (6, '주택담보대출 평균 금리는 6.35%포인트'),
            (9, '이더리움 검증인 보안 패치를 메인넷에 적용하고 배포'),
        ):
            kind, title, body, _ = EXAMPLES[idx]
            self.assertTrue(coverage.caption_reason(kind, title, body, change), idx)
        self.assertEqual(rules._figures('$235 million'), rules._figures('2억3500만 달러'))

    def test_full_gate_and_no_backfill(self):
        now = datetime.now(timezone.utc)
        start = now - timedelta(minutes=15)
        title = '하나은행 인니법인서 14억 규모 금융사고 공시'
        body = '하나은행이 인도네시아 법인의 비정상 자금이체로 14억원 규모 금융사고가 발생했다고 공시했다.'
        stamp = (now - timedelta(minutes=5)).isoformat()
        s = dict(title=title, pub=stamp, page_published_at=stamp, article_text=body, _source_kind='article_body')
        with patch.object(rules, 'ENABLED_AT', start):
            self.assertEqual(quality.primary_policy_event(s), rules.INCIDENT)
            self.assertFalse(quality.policy_event_intake_reason(s))
            self.assertTrue(quality.limited_rollout(s))
            self.assertTrue(quality.policy_event_intake_reason(dict(s, article_text='핵심 내용 없음')))
            for field in ('pub', 'page_published_at'):
                self.assertTrue(quality.policy_event_intake_reason(dict(s, **{field:start.isoformat()})))

    def test_same_fact_different_publisher_and_new_amount(self):
        now = datetime.now(timezone.utc).isoformat()
        s = dict(title=EXAMPLES[5][1], pub=now)
        team = {'a': dict(summary='#산업은행 · #기업은행, #금융취약계층 지원 125억 원 공동 기부', ts=now)}
        self.assertTrue(events.repeated_announcement(s, {}, team))
        short = s['title'].replace('125억원', '125억')
        self.assertTrue(events.repeated_announcement(dict(s, title=short), {}, team))
        self.assertFalse(events.repeated_announcement(dict(s, title=short.replace('억', '억 달러')), {}, team))
        self.assertFalse(rules.proof(rules.FUNDING, short, [(EXAMPLES[5][2].replace('125억', '175억'),)*2]))
        self.assertFalse(events.repeated_announcement(dict(s, title=s['title'].replace('125억', '135억')), {}, team))
        self.assertFalse(events.repeated_announcement(dict(s, title=s['title'].replace('기부', '추가 기부')), {}, team))

    def test_portfolio_images_and_tags(self):
        for symbol in ('LDO', 'SOL', 'AAVE', 'TAO', 'BONK', 'SUI'):
            self.assertTrue(assets.outside_coin_reason('#' + symbol, tagged_only=True))
            self.assertTrue(images.outside_coin_art('https://example.org/' + symbol + '-logo.jpg'))
        self.assertFalse(assets.outside_coin_reason('이더리움 검증인 도구 배포'))
        self.assertFalse(images.outside_coin_art('https://example.org/solana/bank-building.jpg'))


class ImageHold(unittest.TestCase):
    @staticmethod
    def candidates(live=True):
        path = Path(__file__).resolve().parents[1] / 'doorinews_bot.py'
        tree = ast.parse(path.read_text(encoding='utf8'))
        fn = next(node for node in ast.walk(tree)
                  if isinstance(node, ast.FunctionDef) and node.name == 'candidate_stories')
        rows = [dict(title='은행의 새 발표', url='https://' + link,
                     pub=(rules.ENABLED_AT + timedelta(hours=1)).isoformat())
                for link in ('one.test/a', 'one.test/a', 'one.test/b', 'two.test/a', 'three.test/a')]
        ns = dict(filtered=rows, doori_x=SimpleNamespace(is_doori=lambda _:False),
                  live=live, posted={}, channel={}, state={}, log=Mock(), save_state=Mock(), STATE_FILE='',
                  seen_topic_keys=set(), seen_canonical_keys=set(), seen_urls=set(),
                  seen_titles=[], seen_signatures=[], normalize_for_duplicate=str.casefold,
                  build_story_signature=lambda x:'a|b|c', delivery_keys=lambda *_:(),
                  held=lambda *_:False, is_duplicate=lambda *_:False, repeated_announcement=lambda *_:False,
                  build_canonical_topic_key=lambda _:'a,b,c', is_canonical_duplicate=lambda k, seen:k in seen,
                  is_semantically_duplicate=lambda *_:False)
        exec(compile(ast.Module(body=[fn], type_ignores=[]), str(path), 'exec'), ns)
        return ns['candidate_stories']()

    def test_only_explicit_image_hold_allows_another_publisher(self):
        queue = self.candidates()
        first = next(queue)
        first['_unpublished_image_hold'] = True
        other = next(queue)
        self.assertEqual(other['url'], 'https://two.test/a')
        other['_unpublished_image_hold'] = True
        self.assertFalse(list(queue))
        self.assertEqual(len(list(self.candidates())), 1)
        offline = self.candidates(live=False)
        next(offline)['_unpublished_image_hold'] = True
        self.assertFalse(list(offline))

    def test_agency_photo_is_prioritized_and_still_reviewed(self):
        s = dict(title='미국 신규 실업수당 청구 건수 발표', _source_kind='article_body',
                 pub=(rules.ENABLED_AT + timedelta(hours=1)).isoformat(),
                 article_text='미 노동부는 신규 실업수당 청구 건수 23만 건을 발표했다.')
        caption = '#미국 #노동부, 신규 #실업수당 청구 23만 건 발표'
        self.assertTrue(images.labor_source_photo(s, caption))
        for field in ('pub','page_published_at'):
            self.assertFalse(images.labor_source_photo(dict(s, **{field:rules.ENABLED_AT.isoformat()}), caption))
        self.assertFalse(images.labor_source_photo(dict(s, article_text='광고'), caption))
        self.assertFalse(images.labor_source_photo(dict(s, _source_kind='doori_x'), caption))
        self.assertFalse(images.labor_source_photo(s, '미국 고용 발표'))
        review = Mock(return_value=(False, 'irrelevant'))
        with patch.object(images, 'image_candidates', return_value=[]):
            img, attempts = images.select_image(s, caption, None, '', fetch=lambda _:b'changed', review=review)
            self.assertIsNone(img)
            self.assertIn('원본 변경', attempts[-1]['reason'])
            review.assert_not_called()
        other = 'https://example.org/banner.jpg'
        def candidates(*args, descriptions):
            descriptions[other] = 'Now hiring'
            return [other, images._LABOR_PHOTO]
        with patch.object(images, 'image_candidates', side_effect=candidates):
            download = Mock(return_value=b'changed')
            img, attempts = images.select_image(s, caption, None, '', fetch=download, review=review)
            self.assertIsNone(img)
            download.assert_called_once_with(images._LABOR_PHOTO)
            self.assertIn('채용 광고', attempts[-1]['reason'])
            review.assert_not_called()
        with patch.object(images, 'image_candidates', return_value=[other]), \
             patch.object(images, '_RECRUITMENT_ADS', {images.hashlib.sha256(b'advert').hexdigest()}):
            img, attempts = images.select_image({}, '', None, '', fetch=lambda _:b'advert', review=review)
            self.assertIsNone(img)
            self.assertIn('채용 광고', attempts[-1]['reason'])
            review.assert_not_called()

    def test_event_rejection_is_not_image_hold(self):
        with patch('news_publication.valid_caption', return_value=True), \
             patch('news_publication.publication_scope_reason', return_value=''), \
             patch('news_publication.content_result', return_value=None):
            def prepare(status):
                return prepare_publication({}, lambda _:'제목', None, '', selector=lambda *_:(None, []),
                                           event_review=lambda _:{'status':status})
            self.assertFalse(prepare('duplicate').get('image_held'))
            self.assertTrue(prepare('new')['image_held'])


if __name__ == '__main__':
    unittest.main()
