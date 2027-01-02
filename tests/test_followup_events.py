import unittest
from datetime import datetime, timezone

import news_followup_events as followups
import news_policy_events as policy
import news_service_updates as service


def evidence(kind, headline, body):
    return policy.evidence_reason(kind, dict(title=headline, article_text=body, _source_kind='article'))


class FollowupEventsTests(unittest.TestCase):
    def test_admit_to_review_not_direct_publish(self):
        examples = {
            followups.DEV: 'Ethereum validators launch prism-devnet-4',
            followups.RESTORE: 'Bridge estimates $22 million in losses after exploit',
            followups.WALLET: 'Operator suspends Bitcoin wallet after a breach',
            followups.STRIKE: '우크라이나, 러시아 미사일 공격에 보복 공격',
            followups.OFFICIAL: '우크라이나 국방부, 러시아 사령관 공습으로 사망 발표',
            followups.TANKER: '항만청, 유조선 입항 제한…유가 급등',
            followups.FUEL: '산업부, 휘발유 최고가격제 재시행 검토',
            followups.IMPORT: '올해 한국 원유 수입액 600억 달러 돌파',
            followups.AI_LAW: '정부, 인공지능 안전 감독 법안 초안 공개',
            followups.RATES: '래리 핑크, 연준 금리 인하 가능성 언급',
            followups.INCIDENTS: '지난해 암호화폐 보유자 대상 물리적 공격 100건 기록',
            followups.SOVEREIGN: '세계 국부펀드, 일본 투자 3배 증가',
            service.KIOSK: '미국, 암호화폐 ATM 일일 거래 한도 규정 시행',
        }
        for kind, headline in examples.items():
            with self.subTest(kind=kind):
                self.assertEqual(service.scope(headline), kind)
                self.assertTrue(evidence(kind, headline, '공식 자료는 아직 나오지 않았다.'))
                self.assertTrue(policy.evidence_reason(kind, dict(title=headline, _source_kind='rss_description')))
                self.assertIsNotNone(policy.enabled_at(kind))

    def test_named_monetary_view_not_price_call(self):
        title = '래리 핑크, 연준 금리 인하 가능성 언급'
        quote = '래리 핑크는 인터뷰에서 연준이 금리 인하에 나설 수 있다고 밝혔다. 비트코인 기업에 대해서도 말했다.'
        self.assertFalse(evidence(followups.RATES, title, quote))
        self.assertTrue(evidence(followups.RATES, title, quote.split('.')[0] + '.'))
        self.assertTrue(evidence(followups.RATES, title, quote.replace('래리 핑크', '익명 관계자')))
        caption = '래리 핑크, 연준 금리 인하 전망'
        self.assertFalse(followups.caption_reason(followups.RATES, title, quote, caption))
        for suffix in ('과 비트코인 반등 예상', ', 금리 인상도 전망', ', 가격 상승 확정'):
            self.assertTrue(followups.caption_reason(followups.RATES, title, quote, caption + suffix))

    def test_reject_speculation_denials_and_unrelated_assets(self):
        for title in ('이란, 이스라엘 보복 공격 예고', '유조선 입항 금지 검토',
                      '이란, 이스라엘 보복 공격 가능성', '토큰 가격 전망과 차트 분석',
                      '톰 리, 연준 금리 인하에 비트코인 목표가 30만 달러',
                      '익명 분석가, 연준 긴축 완화 전망', 'Solana launches nova-devnet-5 with validators',
                      '거래소 해킹 피해액 30만달러', '솔라나 지갑 보안 사고로 운영 중단',
                      '정부, AI 안전 감독 법안 제출 철회'):
            with self.subTest(title=title):
                self.assertFalse(followups.scope(title))
        self.assertTrue(evidence(followups.RESTORE, '브리지 해킹 피해액 2억원 추산',
                                 '블록체인 브리지 해킹 피해액이 2억원으로 알려졌다. 서비스 재개 시점은 미정이다.'))

    def test_new_network_version_is_separate(self):
        title = 'Ethereum validators launch prism-devnet-4'
        article = 'Ethereum developers launched prism-devnet-4 with 400 validators.'
        self.assertFalse(evidence(followups.DEV, title, article))
        self.assertTrue(evidence(followups.DEV, title, article.replace('-4', '-3')))
        summary = '이더리움 개발진이 prism-devnet-4 시험망 가동'
        self.assertFalse(followups.caption_reason(followups.DEV, title, article, summary))
        self.assertTrue(followups.caption_reason(followups.DEV, title, article, summary + ', 메인넷 적용'))
        now = datetime.now(timezone.utc).isoformat()
        item = dict(title=title, pub=now)
        other = dict(title=summary, ts=now)
        self.assertTrue(policy.repeated_announcement(item, {}, {'post': other}, summary))
        other['title'] = summary.replace('-4', '-3')
        self.assertFalse(policy.repeated_announcement(item, {}, {'post': other}, summary))

    def test_distinct_economic_figure_and_country_subtotal(self):
        title = '한국 원유 수입액 2026년 456억 달러…미국 이란 공습에 비상'
        key = policy._announcement(title)
        self.assertEqual(key, policy._announcement('한국, 2026년 원유 수입액 456억 달러'))
        self.assertNotEqual(key, policy._announcement(title.replace('2026', '2025')))
        self.assertNotEqual(key, policy._announcement('미국 이란 공습'))
        title = 'Physical Bitcoin attacks 2026: 150 recorded in 35 countries'
        copy = '2026년 암호화폐 보유자 물리적 공격 35개국 150건 기록'
        self.assertIsNotNone(policy._announcement(title))
        self.assertEqual(policy._announcement(title), policy._announcement(copy, copy + '\n일본 5건'))
        self.assertTrue(followups.caption_reason(followups.INCIDENTS, title, title, copy.replace('150', '151')))
        self.assertFalse(followups.caption_reason(followups.INCIDENTS, title, title, copy))

    def test_proposal_cannot_become_adoption(self):
        title = '정부, 인공지능 안전 법안 초안 공개'
        draft = '정부가 인공지능 안전 법안 초안을 공개하고 의견 수렴을 시작했다.'
        self.assertFalse(evidence(followups.AI_LAW, title, draft))
        self.assertTrue(followups.caption_reason(followups.AI_LAW, title, draft, draft + ' 시행 확정'))
        self.assertTrue(followups.caption_reason(followups.FUEL, '산업부 휘발유 최고가격제 재도입 검토',
                                                 '', '휘발유 최고가격제 재도입 검토, 대책 점검 뒤 재시행 확정'))
