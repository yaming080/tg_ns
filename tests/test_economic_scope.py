"""No network, API calls or production timestamps are needed for this suite."""
import contextlib
import io
import re
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import doorinews_editor as editor
import news_economic_scope as econ
import news_policy_events as policy
import news_quality as quality
from news_images import outside_coin_art
from news_publisher_policy import excluded_story

CASES = (
    (econ.DECISION, '백악관, 이란 추가 군사작전 아직 결정 안 해…유가 급등',
     '백악관은 이란에 대한 추가 군사작전 여부를 결정하지 않았다고 발표했다.',
     '미국 백악관, 이란 추가 군사작전 여부를 아직 결정하지 않았다고 밝힘'),
    (econ.RETURN, '외교부, 레바논에 고립된 교민 귀국 지원 추진',
     '외교부는 레바논 교민 귀국을 지원하는 방안을 추진 중이라고 전했다.',
     '외교부, 레바논 교민 귀국 지원 추진'),
    (econ.RELEASE, '공습 후 쿠바 반체제 인사 가택연금 조건으로 석방',
     '쿠바 반체제 인사가 구금된 뒤 가택연금을 조건으로 풀려났다.',
     '쿠바 반체제 인사, 가택연금 조건으로 석방됨'),
    (econ.CREDIT, '농협중앙회, 부실채권 매입 확대 주문',
     '농협중앙회장이 지역농협의 부실채권을 매입하라고 주문했다.',
     '농협중앙회장이 지역농협 부실채권 매입을 주문함'),
    (econ.INCLUSION, '우리은행, 포용금융 전담 조직 신설',
     '우리은행은 서민금융 지원을 위해 포용금융 전담 조직을 신설했다.',
     '우리은행, 서민금융 지원을 위한 포용금융 전담 조직 신설'),
    (econ.TAX, '실거주 1주택자 종부세 기본공제 10억→11억',
     '정부가 실거주 1주택자 종합부동산세 기본공제액을 10억 원에서 11억 원으로 인상했다.',
     '실거주 1주택자의 종합부동산세 기본공제액이 10억 원에서 11억 원으로 인상됨'),
    (econ.HOUSING, '주택도시보증공사, 전세보증 신청기한 연장',
     '주택도시보증공사가 2년 계약의 전세보증금반환보증 신청기한을 4개월 연장했다.',
     '주택도시보증공사, 2년 계약의 전세보증금반환보증 신청기한 4개월 연장'),
    (econ.AGENDA, '대통령 신년사, 민생을 최우선 과제로',
     '대통령은 신년사에서 서민금융과 일자리 지원을 민생 과제로 제시했다.',
     '대통령, 서민금융과 일자리 지원을 민생 과제로 제시함'),
    (econ.FAIRNESS, '칼시, 대형 거래업체 특혜 의혹 반박',
     '칼시는 거래업체에 특혜를 줬다는 보도에 대해 의혹을 부인했다.',
     '예측시장 칼시, 대형 거래업체에 특혜를 줬다는 보도를 반박함'),
)


def story(title):
    return dict(title=title, url='https://www.newsis.com/view/example', src='뉴시스 경제',
                pub=datetime.now(timezone.utc).isoformat(), desc='')


class PublicDecisionTests(unittest.TestCase):
    def test_intake_proof_and_tagged_caption(self):
        for kind, title, body, caption in CASES:
            with self.subTest(kind=kind), contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(quality.channel_scope_reason(story(title)), kind)
                self.assertEqual(policy.enabled_at(kind), econ.ENABLED_AT)
                self.assertTrue(editor.matches_keywords(story(title), [], [], []))
                row = dict(story(title), article_text=body, _source_kind='article')
                self.assertEqual(editor._is_hard_blocked(row), (False, ''))
                self.assertFalse(quality.policy_event_intake_reason(row))
                self.assertTrue(policy.evidence_reason(kind, dict(row, article_text=title)))
                self.assertTrue(policy.evidence_reason(kind, dict(row, _source_kind='rss_description')))
                with patch.object(editor, '_rewrite_summary', return_value=caption):
                    message = editor.build_message(row)
                self.assertTrue(message, row.get('_preparation_reason'))
                self.assertTrue(quality.valid_caption(message))
                body_tags = re.findall(r'#\w+',message.split('🌐')[0])
                self.assertGreaterEqual(len(body_tags),2)
                self.assertFalse(set(body_tags).intersection(editor.FIXED_FOOTER_TAGS))
                self.assertTrue(message.endswith(' '.join(editor.FIXED_FOOTER_TAGS)))

    def test_market_promotion_outside_coins_and_unsupported_opinion(self):
        for title in ('이란 추가 공격 가능성에 국제유가 3% 급등',
                      '미국, 이란 공격 검토설에 방산주 주가 상승',
                      '쿠바 공습 뒤 귀국한 한국인 여행기',
                      '민생 신년사 덕에 은행주 강세 전망',
                      '하나은행 포용금융 전담 조직 신설설 사실무근',
                      '농협, 부실채권 매입 확대하지 않기로',
                      '우리은행 전세대출 고객 경품 행사',
                      '정부 포용금융 공약, 누가 수혜주인가?',
                      '솔라나 기반 서민금융 전담 조직 신설한 우리은행',
                      '칼시, 해외 대형업체와 거래 확대',
                      '신한은행, 포용금융 실적 통계 공개'):
            self.assertFalse(econ.scope(title),title)
        self.assertTrue(outside_coin_art('https://cdn.example.org/solana-logo.jpg'))
        self.assertTrue(excluded_story({'url':'https://www.blockmedia.co.kr/archives/777'}))

    def test_false_attribution_estimates_and_missing_conditions(self):
        for index, replacement in (
            (0,'이란 재공습을 미국 대통령이 결정함'),
            (1,'외교부, 레바논 교민 전원 귀국 완료'),
            (2,'쿠바 반체제 인사 석방됨'),
            (3,'농협중앙회, 부실채권 매입 완료'),
            (4,'하나은행, 서민금융 전담 조직 신설'),
            (5,'실거주 1주택자 종부세 기본공제액을 15억 원으로 인상함'),
            (6,'주택도시보증공사, 모든 세입자 전세보증 신청기한 4개월 연장'),
            (7,'대통령, 올해 경제 회복에 최선을 다하겠다고 밝힘'),
            (8,'칼시 거래업체 특혜 확인됨'),
        ):
            kind,title,body,_ = CASES[index]
            self.assertTrue(econ.caption_reason(kind,title,body,replacement),kind)
        for index, wrong in ((4,'하나은행은 포용금융 전담 조직을 신설했다.'),
                             (1,'외교부는 쿠바 교민 귀국을 지원하기로 했다.'),
                             (7,'정부는 새해에 국민들이 잘 살 수 있도록 노력하겠다고 발표했다.')):
            kind,title,_,_ = CASES[index]
            self.assertTrue(policy.evidence_reason(kind,dict(story(title),article_text=wrong)))
        _,title,body,caption=CASES[-1]
        with patch.object(editor,'_rewrite_summary',return_value=caption + ' 가격 상승 전망'):
            self.assertFalse(editor.build_message(dict(story(title),article_text=body)))

    def test_existing_history_and_new_stage(self):
        _,title,_,caption=CASES[0]
        row=story(title)
        previous={'channel/1':dict(ts=row['pub'],title='트럼프, 이란 추가 공습 결정 안 해',summary=caption)}
        self.assertTrue(policy.repeated_announcement(row,{},previous))
        self.assertFalse(policy.repeated_announcement(story('미국, 이란 추가 공습 승인'),{},previous))
        self.assertFalse(policy.repeated_announcement(story('미국, 쿠바 추가 군사작전 결정 안 해'),{},previous))
        for kind,title,_,_ in CASES:
            self.assertTrue(quality.policy_event_intake_reason(
                dict(story(title),page_published_at=(econ.ENABLED_AT-timedelta(minutes=1)).isoformat())),kind)
            self.assertTrue(quality.policy_event_intake_reason(dict(story(title),pub='')),kind)

    def test_seed_attack_does_not_consume_a_different_action(self):
        attack = {'channel/2': {'title': '미국, 쿠바 군사시설 공습',
                                'ts': datetime.now(timezone.utc).isoformat()}}
        row = story('미국 공습 뒤 쿠바 반체제 인사 가택연금 조건 석방')
        self.assertFalse(policy.repeated_announcement(row, {}, attack))
        self.assertIsNone(policy._announcement(row['title']))
        # Same platform and same subject, but a subsequent regulator action
        # needs its own comparison. The original denial is a repeat.
        title = '칼시, 승률 높은 고객 거래 회피 관련 특혜 보도 부인'
        published = {'channel/3': {'title': title, 'ts': row['pub']}}
        self.assertTrue(policy.repeated_announcement(story('칼시, 고승률 이용자 거래 관련 특혜 의혹 반박'), {}, published))
        self.assertFalse(policy.repeated_announcement(story('칼시, 고승률 이용자 거래 특혜 부인 후 당국 조사 착수'), {}, published))

    def test_conditions_and_actor_must_agree(self):
        kind, title, body, _ = CASES[6]
        self.assertTrue(econ.caption_reason(kind, title, body,
            '주택금융공사, 2년 계약의 전세보증금반환보증 신청기한 4개월 연장'))
        self.assertTrue(econ.caption_reason(kind, title, body,
            '주택도시보증공사, 전세보증금반환보증 신청기한 4개월 연장'))
        other = '우리은행, 포용금융 전담 조직 신설'
        self.assertTrue(policy.evidence_reason(econ.INCLUSION, dict(story(other),
            article_text='우리은행은 결산도 마쳤다. 하나은행은 포용금융 전담 조직을 신설했다.')))
        self.assertTrue(quality.publication_scope_reason(story(other), '우리은행이 솔라나를 지원함'))
        self.assertFalse(econ.scope('국제유가 급등…미국 정부, 이란 재공습 아직 결정 안 해'))
        self.assertFalse(econ.scope('트럼프, 이란 공습 여부 미정…방산주 주가 급등'))
