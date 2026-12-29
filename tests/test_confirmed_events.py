"""Offline checks of consistently reported events, guard rails and adjacent articles."""
import io
import unittest
from contextlib import redirect_stdout
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import doorinews_editor as ed
import news_confirmed_events as ce
import news_official_updates as up
import news_policy_events as events
import news_quality as quality
import news_sources as sources

CASES = {
    ce.ACCESS: (
        'UK FCA warns about sharing bank details with AI assistants',
        'The UK Financial Conduct Authority warned clients not to share bank passwords with AI agents.',
        '영국 금융감독청이 AI 에이전트에 은행 비밀번호를 제공하지 말라고 경고함'),
    ce.ELIGIBILITY: (
        '브라질, 투자 시민권 취득 때 가상자산 납입 불인정',
        '브라질 정부는 투자 시민권을 신청할 때 디지털자산으로 납입한 금액은 인정하지 않는다는 규정을 발표했다.',
        '브라질 정부, 투자 시민권을 신청할 때 암호화폐로 낸 금액은 인정하지 않기로 함'),
    ce.FRAUD: (
        'SlowMist warns of crypto phishing through fake job interviews',
        'SlowMist warned about crypto wallet theft targeting job applicants through fake interviews. '
        'Its technical analysis showed that a malicious document was involved.',
        '보안업체 슬로우미스트가 채용 면접을 사칭한 가상자산 지갑 탈취 사기를 경고함'),
    ce.SANCTION: (
        'Hong Kong fines AB Wallet HK$2.5 million for anti-money laundering lapses',
        'The Hong Kong Monetary Authority fined AB Wallet HK$2.5 million for AML violations.',
        '홍콩 금융관리국이 AB월렛에 자금세탁방지 의무 위반으로 과징금 250만 홍콩달러 부과'),
    ce.BALLOT: (
        'Ethereum staking protocol schedules vote on security upgrade',
        'An Ethereum staking protocol has scheduled a governance vote on the security upgrade for February.',
        '이더리움 스테이킹 프로토콜의 보안 개선안을 두고 2월에 거버넌스 투표를 진행할 예정'),
    ce.TRANSFERS: (
        '스텔라, 올해 스테이블코인 전송액 2조달러 돌파',
        '스텔라는 올해 네트워크 현황 보고서를 공개했다. 스테이블코인 전송액은 2조 달러를 넘어섰다.',
        '스텔라 네트워크 보고서에서 올해 스테이블코인 전송액이 2조 달러를 넘어섰다고 발표'),
    ce.DIVIDEND: (
        'Microsoft dividend paid in USDC on Solana',
        'Securitize distributed a Microsoft stock dividend in USDC to token holders. '
        'A wallet linked to the market maker received 85% of the payout. Ten wallets received shares.',
        '시큐리타이즈가 토큰화된 마이크로소프트 주식 보유자에게 배당금을 USDC로 지급함'),
    ce.OIL: (
        '원유 도입 물량 작년 평균의 85% 확보',
        '정부가 발표한 2월 원유 도입 물량은 작년 평균 대비 85% 수준을 확보했다.',
        '정부가 2월 원유 도입 물량을 작년 평균 대비 85% 수준으로 확보했다고 밝힘'),
}


def story(kind, **change):
    title, body, _ = CASES[kind]
    when = datetime.now(timezone.utc).isoformat()
    return dict({'title': title, 'article_text': body, 'url': 'https://example.org/report',
                 'pub': when, 'page_published_at': when, 'desc': ''}, **change)


class ConfirmedEvents(unittest.TestCase):
    def test_all_layers_keep_sources_and_tags(self):
        for kind, (title, body, summary) in CASES.items():
            with self.subTest(kind=kind), redirect_stdout(io.StringIO()):
                doc = story(kind)
                self.assertEqual(up.scope(title), kind)
                self.assertEqual(quality.primary_policy_event(doc), kind)
                self.assertIn(ce.NOTES[kind], ed._scope_guidance(title))
                self.assertTrue(sources._press_candidate(title))
                feed = dict(doc)
                del feed['article_text']
                self.assertTrue(ed.matches_keywords(feed, [], [], []))
                self.assertEqual(ed._is_hard_blocked(doc), (False, ''))
                self.assertTrue(ed.matches_keywords(doc, [], [], []))
                self.assertFalse(up.caption_reason(kind, title, body, summary))
                with patch.object(ed, '_rewrite_summary', return_value=summary):
                    msg = ed.build_message(doc)
                self.assertTrue(msg, doc.get('_preparation_reason'))
                self.assertTrue(quality.valid_caption(msg))
                self.assertGreaterEqual(msg.partition('🌐')[0].count('#'), 2, msg)
                self.assertNotRegex(msg.partition('🌐')[0], r'#(?:비트코인|BTC)\b')
                self.assertTrue(msg.endswith('#BTC #비트코인 #dooridoori #도리도리 #doorinati #도리나티'))
                self.assertNotRegex(msg, r'#(?:솔라나|Solana|SOL)\b')

    def test_new_intake_only_and_real_sources(self):
        before = (ce.ENABLED_AT - timedelta(seconds=5)).isoformat()
        for kind, (title, body, _) in CASES.items():
            for changes in ({'pub':before}, {'page_published_at':before}, {'article_text':title},
                            {'article_text': '무관한 행사 일정'}, {'_source_kind': 'rss_description'},
                            {'url':'https://blockmedia.co.kr/post'}, {'article_text':body + ' 출처 디센터'}):
                with self.subTest(kind=kind, change=changes):
                    self.assertTrue(ed._is_hard_blocked(story(kind, **changes))[0])

    def test_opinions_promotions_and_generic_metrics_stay_out(self):
        for headline in (
                '스테이블코인 거래소 입금량 3조달러', '솔라나 올해 지갑 보유자 1억명 돌파',
                '투자 시민권 납입 조건으로 비트코인 결제 허용 검토', '이더리움 내년 가격 전망',
                '이번 달 원유 도입 가격 10% 하락', '가상자산 지갑을 위한 추천 보안 앱',
                '원유 도입 물량 80% 확보 목표치 제시', '스테이블코인 거래소 예치금 올해 1조달러 증가',
                'Tokenized Apple stock dividend could be paid in USDC', 'XRP price rallies as transfers hit $1 billion',
                'FCA survey on AI usage', 'Ethereum staking governance vote on security upgrade postponed',
                'Hong Kong denies issuing AML fine to wallet firm', '스테이블코인 올해 전송액 2조달러 전망'):
            self.assertNotIn(up.scope(headline), ce.NOTES, headline)
        self.assertTrue(ed._is_hard_blocked(story(ce.FRAUD, article_text=CASES[ce.FRAUD][1] +
                                               ' Technical analysis of the price chart.'))[0])
        self.assertTrue(ed._is_hard_blocked(story(ce.TRANSFERS, title='솔라나, 스테이블코인 출시로 올해 전송액 2조달러'))[0])

    def test_missing_or_conflicting_body(self):
        for kind, bad in (
                (ce.ACCESS, 'A UK firm warned not to share bank logins with AI.'),
                (ce.SANCTION, CASES[ce.SANCTION][1].replace('2.5', '3.5')),
                (ce.SANCTION, CASES[ce.SANCTION][1].replace('AB Wallet', 'ZZ Wallet')),
                (ce.ELIGIBILITY, CASES[ce.ELIGIBILITY][1].replace('브라질', '러시아')),
                (ce.ELIGIBILITY, CASES[ce.ELIGIBILITY][1].replace('인정하지 않는', '인정한')),
                (ce.FRAUD, 'An anonymous account discussed crypto theft through fake job interviews.'),
                (ce.BALLOT, CASES[ce.BALLOT][1].replace('Ethereum', 'Dogecoin')),
                (ce.TRANSFERS, CASES[ce.TRANSFERS][1].replace('2조', '3조')),
                (ce.TRANSFERS, '올해 스테이블코인 전송액은 2조 달러다. unrelated. 스텔라 보고서 발표.'),
                (ce.DIVIDEND, CASES[ce.DIVIDEND][1].replace('USDC', 'USDT')),
                (ce.OIL, CASES[ce.OIL][1].replace('85%', '75%'))):
            self.assertTrue(up.evidence_reason(kind, CASES[kind][0], bad), (kind, bad))

    def test_claims_are_not_escalated_or_amounts_swapped(self):
        for kind, old, new in (
                (ce.ACCESS,'제공하지 말라고 경고','제공하라고 발표'), (ce.SANCTION,'홍콩달러','달러'),
                (ce.ELIGIBILITY,'인정하지 않기로', '인정하기로'),
                (ce.BALLOT,'진행할 예정', '가결'), (ce.FRAUD,'경고함', '해킹됐다고 경고함'),
                (ce.TRANSFERS,'2조', '20조'), (ce.DIVIDEND,'USDC','USDT'), (ce.OIL,'85%','95%')):
            title, body, summary = CASES[kind]
            self.assertTrue(up.caption_reason(kind, title, body, summary.replace(old, new)), kind)

    def test_same_announcement_across_publishers_but_keep_independent_facts(self):
        for a, b, distinct in (
                ('9월 은행 주담대 금리 4.23%', '#한국은행, 9월 은행 #주택담보대출 #금리 가 신규 취급액 기준 연 4.23%로 하락',
                 '10월 은행 주담대금리 4.23%'),
                ('UK FCA warns of sharing banking credentials with AI', '영국 금융감독청, AI에 은행 비밀번호 제공하지 말라고 경고',
                 '홍콩 금융관리국, AI에 은행 비밀번호 제공하지 말라고 경고'),
                ('Hong Kong fines AB Wallet HK$2.5 million over AML lapses', '홍콩 금융관리국, AB월렛에 자금세탁방지 위반 과징금 250만 홍콩달러 부과',
                 '홍콩 금융관리국, AB월렛에 자금세탁방지 위반 과징금 120만 홍콩달러 부과'),
                ('Brazil excludes crypto from citizenship by investment', '브라질, 투자 시민권 취득 가상자산 납입 불인정',
                 '브라질, 투자 시민권 취득 가상자산 납입 허용'),
                ('Stellar stablecoin transfers reach $2 trillion this year', '스텔라 올해 스테이블코인 전송액 2조 달러 돌파',
                 '트론 올해 스테이블코인 전송액 2조 달러 돌파'),
                ('Ethereum governance vote on security upgrade EIP-1234 planned', '이더리움 EIP-1234 보안 개선안 투표 예정',
                 '이더리움 EIP-1234 보안 개선안 투표 가결'),
                ('Kazakhstan adds mined Bitcoin to crypto reserve, minister says', '카자흐스탄, 채굴한 비트코인 일부 국가 준비금 편입',
                 '브라질, 채굴한 비트코인 일부 국가 준비금 편입')):
            with self.subTest(a=a):
                article = story(ce.ACCESS, title=a)
                live = {'channel/1': {'title':b, 'ts':article['pub']}}
                self.assertTrue(events.repeated_announcement(article, {}, live))
                self.assertFalse(events.repeated_announcement(dict(article, title=distinct), {}, live))
                live['channel/1']['ts'] = (datetime.now(timezone.utc)-timedelta(hours=73)).isoformat()
                self.assertFalse(events.repeated_announcement(article, {}, live))

    def test_aml_repeat_uses_named_fine_in_leading_summary_before_paid_review(self):
        headline = 'HKMA fines e-wallet founded by former chief over anti-money laundering failures'
        detail = 'HKMA fined AB Wallet HK$2.5 million for failures in AML checks.'
        caption = '#홍콩 #금융관리국, 자금세탁방지 위반으로 AB월렛에 250만 홍콩달러 과징금 부과'
        item = story(ce.SANCTION, title=headline, desc=detail)
        posted = {'earlier': {'title': CASES[ce.SANCTION][0], 'ts': item['pub']}}
        self.assertTrue(events.repeated_announcement(item, posted))
        brief = dict(item, desc='')
        self.assertFalse(events.repeated_announcement(brief, posted))
        with patch.object(ed, 'review_event', side_effect=AssertionError('unnecessary paid comparison')):
            self.assertEqual(ed.review_article_event(brief, caption, posted)['status'], 'duplicate')
        for other in (detail.replace('AB Wallet', 'ZX Wallet'), detail.replace('2.5', '2.7'),
                      detail.replace('HK$', 'US$'), detail.replace('AB Wallet', 'the wallet'),
                      detail.replace('AB Wallet', 'AB Wallet and XY Wallet'),
                      'HKMA fined AB Wallet over AML. Another business raised HK$2.5 million.',
                      'HKMA plans to impose a fine of HK$2.5 million on AB Wallet.',
                      'AB Wallet was not fined HK$2.5 million by HKMA.',
                      'FCA fined AB Wallet HK$2.5 million over AML failures.',
                      'AB Wallet appeals the HK$2.5 million fine imposed by HKMA.'):
            with self.subTest(other=other):
                self.assertFalse(events.repeated_announcement(dict(item, desc=other), posted))
        appeal = dict(item, title='AB Wallet appeals HK$2.5 million AML fine imposed by HKMA')
        self.assertFalse(events.repeated_announcement(appeal, posted))
        posted['earlier']['ts'] = (datetime.now(timezone.utc)-timedelta(hours=73)).isoformat()
        self.assertFalse(events.repeated_announcement(item, posted))

    def test_secondary_context_never_authorizes_unrelated_news(self):
        title = 'Kazakhstan adds mined Bitcoin to crypto reserve, minister says'
        body = ('Kazakhstan has begun adding domestically mined Bitcoin to its national cryptocurrency reserve. '
                'The strategic mining project contributes a share to the reserve, the minister confirmed.')
        self.assertFalse(up.evidence_reason(up.RESERVE, title, body))
        for wrong in (body.replace('Kazakhstan', 'Brazil'), body.replace('mined Bitcoin', 'mined silver'),
                      body.replace('a share', 'no assets'), body.replace('minister', 'company')):
            self.assertTrue(up.evidence_reason(up.RESERVE, title, wrong))
        self.assertNotEqual(up.scope('Private company in Kazakhstan adds mined Bitcoin to crypto reserve, minister says'),
                            up.RESERVE)
        rate = '8월 은행 주택담보대출 금리 3.57%'
        body = ('한국은행은 8월 가중평균금리 통계를 발표했다. 주택담보대출 금리는 3.57%다. '
                '신용대출 금리가 반등했지만 앞으로 주택담보대출 금리 하락 가능성이 있다.')
        doc = story(ce.ACCESS, title=rate, article_text=body)
        self.assertEqual(ed._is_hard_blocked(doc), (False, ''))
        self.assertTrue(ed._is_hard_blocked(dict(doc,article_text=body + ' 비트코인 가격 반등.'))[0])

    def test_context_facts_cannot_replace_the_subject_or_amount(self):
        for kind, before, after in (
            (ce.DIVIDEND, 'Microsoft', 'Apple'),
            (ce.TRANSFERS, '스텔라', '이더리움'),
            (ce.TRANSFERS, '2조 달러를 넘어섰다.', '1조 달러를 넘어섰다. 거래대금은 2조 달러다.'),
            (ce.ACCESS, 'Financial Conduct Authority', 'Hong Kong Monetary Authority'),
        ):
            title, body, summary = CASES[kind]
            with self.subTest(kind=kind, after=after):
                self.assertTrue(up.evidence_reason(kind, title, body.replace(before, after)))
        for kind, before, after in (
            (ce.DIVIDEND, '마이크로소프트', '애플'),
            (ce.TRANSFERS, '스텔라', '트론'),
            (ce.ACCESS, '영국 금융감독청', '홍콩 금융관리국'),
        ):
            title, body, summary = CASES[kind]
            self.assertTrue(up.caption_reason(kind, title, body, summary.replace(before, after)))

    def test_no_route_tickers_from_pretagged_copy(self):
        doc = story(ce.DIVIDEND)
        copy = CASES[ce.DIVIDEND][2] + ' 지급 경로는 #솔라나(#SOL) 네트워크임'
        body, selected = ed._inject_inline_tags(copy, doc)
        self.assertNotRegex(body, r'#(?:SOL|솔라나)')
        self.assertNotIn('#SOL', ed._build_footer_tags(doc, selected))
        self.assertIn('솔라나', body)
        self.assertIn('#USDC', body)
        self.assertIn('#배당금', body)
