"""Offline local regression tests. All timestamps are relative to the test clock."""
from contextlib import redirect_stdout
from datetime import datetime, timedelta, timezone
from io import StringIO
import re
from unittest import TestCase
from unittest.mock import patch

import doorinews_editor as ed
import news_public_actions as n
import news_policy_events as policy
import news_quality as quality
from news_images import outside_coin_art, publication_scope_reason


# Different subjects and numbers from the historical examples.
EXAMPLES = (
    (n.INQUIRY, 'Japan proposes court inquiries into debtors’ crypto assets',
     'Japan proposed an amendment allowing courts to trace the crypto holdings of debtors during civil enforcement.',
     '일본 법원이 채무자의 가상자산을 재산조회에 포함하는 규칙 개정안 입법예고'),
    (n.DEFERRAL, 'FinCEN delays transfer restriction on Kraken until March 12',
     'FinCEN announced a delay to the Kraken fund transfer restriction until March 12.',
     '미국 금융범죄단속네트워크가 크라켄 송금 제한 시행일을 3월 12일로 연기'),
    (n.INCIDENT, '업비트, 보안 사고로 일부 고객 정보 영향 가능성 공지',
     '업비트가 외부 업체의 보안 사고로 고객 정보가 영향을 받았을 가능성이 있다고 밝혔다. 대상 고객에게 개별 통지했다.',
     '업비트가 외부 업체의 보안사고로 고객정보에 영향이 있을 가능성을 통지했다고 밝힘'),
    (n.PROTECTION, 'Coinbase confirms quantum-resistant upgrade for cold storage',
     'Coinbase confirmed it is upgrading its cold storage security to prepare for quantum computers. '
     'It reported annual user growth. A separate proof of reserves report detailed losses at another company.',
     '코인베이스가 콜드월렛에 양자내성 보안 기술을 적용하는 작업을 진행 중이라고 밝힘'),
    (n.REVIEW, 'UK parliamentary committee urges review of 20% crypto tax',
     'The UK parliamentary finance committee asked the government to review a 20% tax on crypto gains. '
     'It referred to losses from fraud and a separate annual audit requirement.',
     '영국 의회가 암호화폐 거래 차익에 적용되는 소득세 20%의 영향 평가를 권고함'),
    (n.NODES, 'Ethereum sets April 15 deadline for mandatory node upgrade',
     'Ethereum node operators must install the mandatory upgrade v3.7.1 by April 15. Other changes require a vote.',
     '이더리움 노드 운영자는 4월 15일까지 필수 업그레이드 v3.7.1을 적용해야 함'),
    (n.FX, '외환당국, 2분기 달러 순매도 실적 발표',
     '한국은행은 외환당국이 2분기 시장 안정을 위해 35억7200만달러를 순매도했다고 발표했다.',
     '한국은행, 외환당국이 2분기 35억 7,200만 달러를 순매도했다고 발표'),
    (n.FUEL, '정부, 등유 최고가격 해제…경유는 동결',
     '산업통상부가 2월 1일부터 등유 최고가격을 해제한다고 밝혔다. 경유 최고가격은 동결한다.',
     '산업통상부, 2월 1일부터 등유 최고가격 해제 및 경유 상한 유지'),
    (n.ACCESS, '신한은행, 사전 등록 기기로 모바일뱅킹 접속 제한',
     '신한은행은 등록 기기에서만 로그인할 수 있는 서비스를 도입했다. 이용을 원하는 고객은 신청해야 한다.',
     '신한은행, 고객이 신청하면 모바일뱅킹 로그인을 사전 등록 기기로 제한'),
    (n.SUNSET, 'Bitcoin wallet Electrum to end support for old app',
     'Bitcoin wallet Electrum will end support for the old app on May 12. Existing wallets will remain usable.',
     '비트코인 지갑 일렉트럼, 5월 12일 구형 앱 기술지원 종료. 기존 지갑은 계속 사용 가능'),
    (n.CREDIT, '은행권, 신용대출 한도 제한 일부 완화',
     '기업은행은 3월 10일 신용대출 한도 제한을 완화한다. 비대면 신청은 3월 12일부터 재개한다.',
     '기업은행, 3월 10일부터 신용대출 한도 제한 완화 및 3월 12일부터 비대면 신청 재개'),
    (n.REBUTTAL, 'Michael Saylor rejects Bitcoin crisis claim',
     'Michael Saylor rejected the Bitcoin crisis claim in a response to a Reuters report. He wrote about adoption.',
     '마이클 세일러가 로이터의 비트코인 위기 보도에 반박함'),
    (n.APPEAL, 'CFTC intends to appeal ruling on single-stock perpetuals',
     'CFTC plans to appeal a court decision halting single-stock perpetuals, the chairman said.',
     '미국 상품선물거래위원회(CFTC), 개별주식 무기한선물 중단 결정에 항소할 뜻을 밝힘'),
    (n.MIGRATION, 'Kraken moves balances from hot wallets for infrastructure upgrade',
     'Kraken announced an internal transfer of hot wallet balances to new addresses for a security upgrade. '
     'It also mentioned a proof of reserves snapshot.',
     '크라켄이 보안 강화를 위해 핫월렛의 자산을 새 지갑으로 이전한다고 발표'),
    (n.ONLENDING, '은행과 저축은행, 포용 온렌딩 대출 추진',
     '중저신용자 지원을 위해 은행과 저축은행이 협업하는 온렌딩 대출을 3분기 출시 목표로 추진한다.',
     '은행과 저축은행이 중저신용자 지원용 온렌딩 대출 출시 추진'),
    (n.GUARANTEE, '주택금융공사, 재개발 사업비 대출보증 신설 계획',
     '주택금융공사는 재개발 사업 자금 조달을 위해 대출보증을 신설할 계획이라고 밝혔다.',
     '주택금융공사, 재개발 사업 자금 지원용 대출보증을 신설할 계획이라고 밝힘'),
    (n.PAYMENTS, '페이팔, 3분기 가맹점 결제액 전년보다 13% 증가',
     '페이팔이 공개한 분기 보고서에 따르면 3분기 페이팔 가맹점 결제액은 전년 동기 대비 13% 증가했다.',
     '페이팔이 3분기 가맹점 결제액이 전년 동기 대비 13% 증가했다고 발표'),
)


class NoticeTests(TestCase):
    def setUp(self):
        self.now = datetime.now(timezone.utc)
        self.enterContext(patch.object(n, 'ENABLED_AT', self.now - timedelta(minutes=10)))
        self.enterContext(redirect_stdout(StringIO()))

    def story(self, title, body):
        return dict(title=title, url='https://example.org/a', pub=self.now.isoformat(), desc='',
                    article_text=body, page_published_at=self.now.isoformat(), _source_kind='article_body')

    def test_fresh_cases_across_editor(self):
        for kind, title, body, summary in EXAMPLES:
            with self.subTest(kind=kind):
                story = self.story(title, body)
                feed = {k: story[k] for k in ('title', 'desc', 'url', 'pub')}
                self.assertEqual(quality.primary_policy_event(feed), kind)
                self.assertTrue(ed.matches_keywords(feed, [], [], []))
                self.assertTrue(quality.limited_rollout(story))
                self.assertEqual(ed._is_hard_blocked(story), (False, ''))
                with patch.object(ed, '_rewrite_summary', return_value=summary):
                    caption = ed.build_message(story)
                self.assertTrue(caption, story.get('_preparation_reason'))
                self.assertTrue(quality.valid_caption(caption), caption)
                self.assertFalse(publication_scope_reason(story, caption))
                inline = caption.partition('🌐')[0]
                self.assertNotRegex(inline, r'#(?:BTC|비트코인)\b|[\w·•]#|#\w+[·•]|CFTC\(CFTC\)')
                self.assertTrue(2 <= len(re.findall(r'#\w+', inline)) <= 6, inline)
                self.assertTrue(caption.endswith(' '.join(ed.FIXED_FOOTER_TAGS)))
                tags = re.findall(r'#\w+', caption.casefold())
                self.assertEqual(len(tags), len(set(tags)), caption)

    def test_no_backlog_shortcuts_or_new_asset_permission(self):
        before = (n.ENABLED_AT - timedelta(seconds=30)).isoformat()
        for kind, title, body, _ in EXAMPLES:
            with self.subTest(kind=kind):
                s = self.story(title, body)
                for when in ('pub', 'page_published_at'):
                    self.assertTrue(quality.policy_event_intake_reason(dict(s, **{when: before})))
                for bad in (title, '다른 금융 사건에 대한 일반적인 배경 설명입니다.'):
                    self.assertTrue(quality.policy_event_intake_reason(dict(s, article_text=bad)))
                self.assertTrue(quality.policy_event_intake_reason(dict(s, _source_kind='rss_description')))
                self.assertTrue(ed._is_hard_blocked(dict(s, url='https://blockmedia.co.kr/article'))[0])
                self.assertTrue(ed._is_hard_blocked(dict(s, title='솔라나, ' + title))[0])
                self.assertTrue(publication_scope_reason(s, '결제 서비스에 #솔라나 토큰을 연결함'))
        self.assertTrue(outside_coin_art('https://example.org/solana-coin.jpg'))

    def test_fact_boundaries(self):
        examples = {kind: (title, body, summary) for kind, title, body, summary in EXAMPLES}
        for kind, orig, altered in (
            (n.INQUIRY, '개정안 입법예고', '시행 확정'),
            (n.DEFERRAL, '3월 12일', '4월 12일'),
            (n.INCIDENT, '영향이 있을 가능성을 통지', '유출이 확정됐다고 통지'),
            (n.PROTECTION, '진행 중', '완료'),
            (n.REVIEW, '20%', '25%'),
            (n.NODES, 'v3.7.1', 'v3.8.0'),
            (n.NODES, '노드 운영자', '모든 거래소 이용자'),
            (n.FX, '순매도', '순매수'),
            (n.FUEL, '등유 최고가격 해제 및 경유 상한 유지', '등유 최고가격 유지 및 경유 상한 해제'),
            (n.ACCESS, '고객이 신청하면', '전 고객에게'),
            (n.SUNSET, '계속 사용 가능', '영구적으로 사용 불가'),
            (n.CREDIT, '기업은행', '우리은행'),
            (n.CREDIT, '3월 10일', '3월 20일'),
            (n.CREDIT, '완화', '강화'),
            (n.REBUTTAL, '로이터', '블룸버그'),
            (n.APPEAL, '항소할 뜻을 밝힘', '항소장을 제출함'),
            (n.MIGRATION, '보안 강화', '추가 탈취에 따른 보안 강화'),
            (n.ONLENDING, '출시 추진', '출시 완료'),
            (n.GUARANTEE, '신설할 계획이라고 밝힘', '접수 시작'),
            (n.GUARANTEE, '주택금융공사', 'HUG'),
            (n.PAYMENTS, '결제액', '결제건수'),
            (n.PAYMENTS, '결제액', '선물 거래액'),
        ):
            with self.subTest(kind=kind, altered=altered):
                title, body, summary = examples[kind]
                self.assertIn(orig, summary)
                self.assertTrue(policy.updates.caption_reason(kind, title, body, summary.replace(orig, altered)))

    def test_same_named_bank_and_public_guarantor(self):
        examples = {k: (t, b, c) for k, t, b, c in EXAMPLES}
        for kind, generic, named, mismatched in (
            (n.CREDIT, '은행권', '기업은행', '우리은행'),
            (n.GUARANTEE, '주택금융공사', '주금공', '주택도시보증공사'),
        ):
            title, body, caption = examples[kind]
            title = title.replace(generic, named)
            self.assertEqual(n.scope(title), kind)
            self.assertFalse(policy.updates.caption_reason(kind, title, body, caption))
            other = body.replace(named if kind == n.CREDIT else generic, mismatched)
            self.assertTrue(policy.updates.caption_reason(kind, title, other, caption))

    def test_assets_prices_ads_and_impostors(self):
        for title in ('퇴직자에게 추천하는 온렌딩 대출', '은행권, 신용대출 한도 완화 기대에 주가 상승',
                      '경유 최고가격 해제 가능성', '주유소 휘발유 가격 전망', '외환당국, 달러 환율 전망',
                      '바이낸스 핫월렛에서 고래 매도 자금 이동', '익명 분석가, 비트코인 위기 주장 반박',
                      'Saylor rejects Bitcoin price target', '바이낸스, 선물 거래량 최고치',
                      '지정 자산과 무관한 지갑 종료', 'Solana sets mandatory node upgrade deadline',
                      'Kraken announces rewards for hot wallet transfers', '산업부가 휘발유 최고가격 해제를 검토 중'):
            self.assertFalse(n.scope(title), title)
        for i, replacement in ((1, 'Coinbase'), (3, 'Kraken'), (5, 'Bitcoin'), (8, '하나은행')):
            kind, title, body, _ = EXAMPLES[i]
            original = ('Kraken', 'Coinbase', 'Ethereum', '신한은행')[(1, 3, 5, 8).index(i)]
            with self.subTest(kind=kind):
                self.assertTrue(quality.policy_event_intake_reason(self.story(title, body.replace(original, replacement))))

    def test_exact_cross_language_and_different_stage(self):
        for pos, changed in ((1, '3월 13일'), (5, 'v3.8.0'), (12, '항소장을 제출함')):
            kind, title, body, message = EXAMPLES[pos]
            source = self.story(title, body)
            old = dict(title=message, summary=message, ts=self.now.isoformat())
            same = {'channel/42': old}
            self.assertTrue(policy.repeated_announcement(source, {}, same, summary=message), kind)
            anchor = {1: '3월 12일', 5: 'v3.7.1', 12: '항소할 뜻을 밝힘'}[pos]
            later = message.replace(anchor, changed)
            newer = dict(old, title=later, summary=later)
            self.assertFalse(policy.repeated_announcement(source, {}, {'channel/43': newer}, summary=message), kind)
            old['ts'] = (self.now - timedelta(hours=73)).isoformat()
            self.assertFalse(policy.repeated_announcement(source, {}, same, summary=message), kind)

    def test_individual_credit_action_already_in_bank_roundup(self):
        headline = '기업은행, 신용대출 한도 완화'
        line = '기업은행은 3월 5일부터 신용대출 최대 한도를 기존 1억원에서 연소득 범위 내로 변경한다.'
        row = dict(title='시중은행 대출 조정', ts=self.now.isoformat(),
                   summary='국민은행은 주택담보대출 가입을 재개\n\n• #' + line)
        for before, after, duplicate in (('기업은행', '기업은행', True),
                                         ('기업은행', '우리은행', False),
                                         ('3월 5일', '3월 6일', False),
                                         ('1억원', '2억원', False)):
            changed = line.replace(before, after)
            story = self.story(headline.replace(before, after), changed)
            self.assertEqual(policy.repeated_announcement(story, {}, {'channel/1': row}, changed), duplicate)
        self.assertTrue(policy.repeated_announcement(self.story(headline, line), {'a': row},
                                                     summary=line + ' 앞서 우리은행도 담보대출 한도를 조정했다.'))
        self.assertFalse(policy.repeated_announcement(self.story(headline, line), {'a': row},
                                                      summary=line + ' 우리은행도 신용대출 한도를 확대한다.'))

    def test_titles_close_to_an_event_do_not_publish_alone(self):
        candidates = (
            ('외환당국, 3분기 20억달러 사들였다', '일본 투자자들이 3분기 자산을 매수했다.'),
            ('Kraken confirms cold storage quantum security upgrade',
             'A trader said Kraken is not planning to upgrade its cold storage for quantum risks.'),
            ('은행과 저축은행, 온렌딩 대출 추진', '일반적인 가계대출 통계다. 온라인 대출이 늘었다.'),
            ('영국 의회, 암호화폐 소득세 재검토 권고',
             '영국 의회는 소비세 영향평가를 권고했다. 암호화폐의 법적 지위는 여전히 논쟁 중이다.'),
            ('바이낸스, 원자재 무기한 선물 거래액 증가…전통 금융 진출',
             '바이낸스가 선물 거래액을 발표했다. 가맹점 결제액을 밝히지 않았다.'),
        )
        for title, body in candidates:
            with self.subTest(title=title):
                self.assertTrue(ed._is_hard_blocked(self.story(title, body))[0])
        self.assertFalse(n.scope('휘발유 최고가격제 해제…기름값 리터당 10원 내리나'))

    def test_effective_day_and_source_of_exposure(self):
        stamp = datetime(2024, 12, 31, 10, tzinfo=timezone.utc)
        text = '정부, 1월 1일부터 경유 최고가격 해제 및 등유 유지'
        tomorrow = '내일부터 경유 최고가격 해제…등유는 동결'
        key = n.announcement(tomorrow, '', stamp)
        self.assertIsNotNone(key)
        self.assertEqual(key, n.announcement(text))
        self.assertNotEqual(key, n.announcement(text.replace('유지', '해제')))
        title = 'Kraken warns of possible transaction data exposure after a security incident at AWS'
        other = '크라켄, AWS 보안사고로 거래정보에 영향 가능성 공지'
        self.assertIsNotNone(n.announcement(title))
        self.assertEqual(n.announcement(title), n.announcement(other))
        self.assertNotEqual(n.announcement(title), n.announcement(other.replace('AWS', 'Okta')))
        self.assertNotEqual(n.announcement(title), n.announcement(other.replace('영향 가능성', '유출 확인')))

    def test_keep_optional_and_scheduled_stages(self):
        # Separate the future proof date from the relative fresh feed time.
        for k, title, body, copy in EXAMPLES:
            with self.subTest(kind=k):
                story = self.story(title, body)
                self.assertFalse(quality.policy_event_intake_reason(story))
                self.assertTrue(quality.policy_event_intake_reason(dict(story, pub='')))
                self.assertTrue(quality.policy_event_intake_reason(dict(story, pub=(self.now + timedelta(hours=1)).isoformat())))
        self.assertNotIn('암호화폐 과', ed._clean_summary('가상자산 과 예치금'))
        self.assertEqual(ed._clean_summary('상품선물거래위원회(CFTC)'), '상품선물거래위원회')

    def test_prefer_subject_images_while_honoring_coin_block(self):
        from news_images import image_candidates
        url = 'https://example.org/story'
        images = ['https://example.org/bitcoin.jpg', 'https://example.org/electrum-app.png',
                  'https://example.org/coin.jpg']
        story = dict(title='Bitcoin wallet Electrum to shut down in April', url=url,
                     _article_images=(url, [(link, '') for link in images]))
        self.assertEqual(image_candidates(story)[0], images[1])
        self.assertTrue(outside_coin_art(images[1], 'Electrum with Solana coin logo'))
