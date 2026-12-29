"""Offline checks for coverage, evidentiary limits, publication dates and duplicates."""
from contextlib import redirect_stdout
from datetime import datetime, timedelta, timezone
from io import StringIO
import re
from unittest import TestCase
from unittest.mock import patch

import doorinews_editor as editor
import news_policy_events as events
import news_quality as quality
import news_security_reports as reports
import news_sources as feeds
from news_publisher_policy import excluded_story
from news_telegram import delivery_keys


CASES = {
    reports.ASSESSMENT: (
        '국정원 "北, 올해 가상자산 2조5000억원 탈취"',
        '국가정보원은 올해 북한이 해외 가상자산 업체에서 2조 5,000억 원을 탈취한 것으로 집계했다고 밝혔다.',
        '국정원은 올해 북한이 가상자산 2조5000억원을 탈취한 것으로 집계했다고 밝힘',
        '#국정원'),
    reports.TIMELINE: (
        'Kraken hacker began preparing 7 months before attack: Chainalysis',
        'Chainalysis said the Kraken hacker was preparing for the attack for 7 months.',
        '체이널리시스가 크라켄 해커의 공격 전 7개월간 사전 활동을 확인함',
        '#체이널리시스'),
    reports.TRIAL: (
        '금융권 블록체인 실증 망분리 규제 완화 추진',
        '금융위원회가 은행 블록체인 결제에 망분리 규제 특례를 추진한다고 밝혔다. 스테이블코인은 제외한다.',
        '금융위원회가 은행의 블록체인 결제 실증을 위한 망분리 규제 특례를 추진함\n\n• 스테이블코인 사업은 제외됨',
        '#블록체인'),
    reports.TESTNET: (
        'Ethereum launches alpha-devnet-2 post-quantum testnet with 12,345 validators',
        'Ethereum developers launched the new post-quantum testnet alpha-devnet-2 with 12,345 validators.',
        '이더리움이 양자내성 보안 테스트넷 alpha-devnet-2를 가동함\n\n• 검증자 1만2345개가 참여함',
        '#이더리움'),
}


class SecurityReports(TestCase):
    def setUp(self):
        self.now = datetime.now(timezone.utc)
        self.start = self.now - timedelta(minutes=30)
        window = patch.object(reports, 'ENABLED_AT', self.start)
        window.start()
        self.addCleanup(window.stop)

    def row(self, title, **more):
        return dict({'title': title, 'pub': self.now.isoformat(), 'url': 'https://example.org/item'}, **more)

    def test_feed_full_text_caption_and_footer(self):
        for kind, (title, body, summary, tag) in CASES.items():
            with self.subTest(title=title), redirect_stdout(StringIO()):
                row = self.row(title)
                self.assertEqual(quality.primary_policy_event(row), kind)
                self.assertTrue(quality.limited_rollout(row))
                self.assertTrue(feeds._press_candidate(title))
                self.assertTrue(editor.matches_keywords(row, [], [], []))
                self.assertIn(reports.NOTES[kind], editor._scope_guidance(title))
                self.assertFalse(editor._is_hard_blocked(row)[0])
                row.update(article_text=body, page_published_at=row['pub'])
                self.assertEqual(editor._is_hard_blocked(row), (False, ''))
                with patch.object(editor, '_rewrite_summary', return_value=summary):
                    cap = editor.build_message(row)
                self.assertTrue(cap and quality.valid_caption(cap), row.get('_preparation_reason'))
                text = cap.partition('🌐')[0]
                self.assertIn(tag, text)
                self.assertNotRegex(text, r'#(?:BTC|비트코인)|\w#|#\w+[·•]|[·•]#')
                self.assertTrue(cap.endswith(' '.join(editor.FIXED_FOOTER_TAGS)))
                tags = re.findall(r'#\w+', cap.casefold())
                self.assertEqual(len(tags), len(set(tags)))

    def test_incomplete_old_and_banned_articles(self):
        old = (self.start - timedelta(seconds=1)).isoformat()
        for title, body, *_ in CASES.values():
            with self.subTest(title=title):
                self.assertTrue(quality.policy_event_intake_reason(self.row(title, pub=old)))
                self.assertTrue(quality.policy_event_intake_reason(self.row(title, page_published_at=old)))
                self.assertTrue(quality.policy_event_intake_reason(self.row(title, article_text=title)))
                self.assertTrue(quality.policy_event_intake_reason(self.row(title, article_text=body, _source_kind='rss_description')))
                self.assertTrue(quality.policy_event_intake_reason(self.row(title, article_text='관련 없는 기사 본문.')))
                self.assertTrue(excluded_story(self.row(title, url='https://www.blockmedia.co.kr/archives/123456')))

    def test_unsupported_claims(self):
        for kind, before, after, change in (
            (reports.ASSESSMENT, '2조 5,000억', '3조', '2조5000억원'),
            (reports.ASSESSMENT, '올해', '지난해', '올해'),
            (reports.TIMELINE, 'Chainalysis', 'One source', '체이널리시스'),
            (reports.TIMELINE, 'Kraken', 'Another', '크라켄'),
            (reports.TIMELINE, '7 months', '8 months', '7개월'),
            (reports.TRIAL, '금융위원회', '민간기업', '스테이블코인 사업은 제외됨'),
            (reports.TRIAL, '블록체인', '주식', '추진함'),
            (reports.TESTNET, 'alpha-devnet-2', 'other-devnet-1', 'alpha-devnet-2'),
            (reports.TESTNET, '12,345', '12,300', '1만2345'),
        ):
            title, body, summary, _ = CASES[kind]
            with self.subTest(kind=kind, field=before):
                self.assertTrue(reports.evidence_reason(kind, title, body.replace(before, after)))
                self.assertTrue(reports.caption_reason(kind, title, body, summary.replace(change, '99')))

    def test_publisher_disclaimer_is_not_an_incident_statistic(self):
        title = 'Ethereum tests network security with new 12K-validator devnet'
        _, body, brief, _ = CASES[reports.TESTNET]
        context = body + ' A separate roadmap covers the first half of next year.'
        article = context + ' Coin Edition is not responsible for any losses incurred as a result of using this site.'
        source = self.row(title, url='https://coinedition.com/sample/', article_text=article)
        self.assertEqual(quality.primary_policy_event(source), reports.TESTNET)
        self.assertEqual(editor._is_hard_blocked(source), (False, ''))
        self.assertEqual(source['article_text'], article)
        self.assertFalse(reports.caption_reason(reports.TESTNET, title, article, brief))
        for wrong in (brief.replace('1만2345', '1만2000'), brief.replace('alpha-devnet-2', '다른 시험망')):
            self.assertTrue(reports.caption_reason(reports.TESTNET, title, article, wrong))
        for wrong in (article.replace('12,345', '14,345'), article.replace('launched', 'will launch'),
                      article.replace('alpha-devnet-2', 'for research')):
            self.assertTrue(reports.evidence_reason(reports.TESTNET, title, wrong))
        for changed in (dict(source, url='https://coinedition.com.example.net/story'),
                        dict(source, article_text=article + ' The annual report documents actual losses.')):
            self.assertEqual(editor._is_hard_blocked(changed)[1], '일반 보안·사기 피해 집계')

    def test_other_exchange_report_must_preserve_absence_of_evidence(self):
        title = '크라켄 해커, 업비트·코빗도 사전 공격 시도…피해 정황 없어'
        body = ('크라켄 해커가 범행에 앞서 다른 거래소에서도 사전 활동을 했다. '
                '체이널리시스는 크라켄 해커가 업비트와 코빗을 대상으로 활동했다고 밝혔다. '
                '두 거래소에서는 피해 정황이 확인되지 않았다.')
        text = '체이널리시스는 크라켄 해커가 공격 전 업비트·코빗에서도 사전 활동을 했으나 피해 정황은 발견되지 않았다고 밝힘'
        report = self.row(title, article_text=body)
        self.assertEqual(quality.primary_policy_event(report), reports.TIMELINE)
        self.assertEqual(editor._is_hard_blocked(report), (False, ''))
        self.assertFalse(reports.caption_reason(reports.TIMELINE, title, body, text))
        for bad in (text.split('피해')[0], text.replace('코빗', '빗썸'), text.replace('공격 전', '공격 전 9개월간')):
            self.assertTrue(reports.caption_reason(reports.TIMELINE, title, body, bad))
        for bad in (body.split('두 거래소')[0], body.replace('체이널리시스', '익명의 계정')):
            self.assertTrue(reports.evidence_reason(reports.TIMELINE, title, bad))
        team = self.row('Kraken hacker probed crypto exchanges for 7 months before attack',
                        ts=self.now.isoformat(), url='https://example.net/earlier')
        self.assertTrue(events.repeated_announcement(report, {}, {'team': team}))
        self.assertTrue(events.repeated_announcement(team, {'past': dict(report, ts=report['pub'])}))
        self.assertFalse(events.repeated_announcement(report, {'other': dict(team, title=team['title'].replace('Kraken', 'Binance'))}))
        self.assertFalse(events.repeated_announcement(report, {'other': dict(team, title=CASES[reports.TIMELINE][0])}))

    def test_short_title_needs_a_matching_version_for_cross_outlet_hold(self):
        title = 'Ethereum tests network security with new 12K-validator devnet'
        _, intro, brief, _ = CASES[reports.TESTNET]
        original = self.row(title, desc=intro)
        other = self.row('#이더리움 #테스트넷 alpha-devnet-2 출시', url='https://example.net/alt',
                         ts=self.now.isoformat())
        self.assertTrue(events.repeated_announcement(original, {}, {'team': other}))
        self.assertTrue(events.repeated_announcement(dict(original, desc=''), {'team': other}, summary=brief))
        self.assertTrue(delivery_keys(original) & delivery_keys(other))
        for desc in ('', intro.replace('alpha-devnet-2', 'alpha-devnet-3'),
                     intro.replace('launched', 'will launch'), intro.replace('Ethereum', 'Solana'),
                     intro + ' The earlier version was alpha-devnet-1.'):
            candidate = dict(original, desc=desc)
            self.assertFalse(events.repeated_announcement(candidate, {}, {'team': other}))
            self.assertFalse(delivery_keys(candidate) & delivery_keys(other))

    def test_same_types_other_subjects_and_names(self):
        for kind, title in (
            (reports.ASSESSMENT, 'FBI says DPRK hackers stole $230 million in cryptocurrency last year'),
            (reports.TIMELINE, 'Upbit hacker spent 6 months preparing for exploit, TRM Labs says'),
            (reports.TESTNET, 'Solana launches post-quantum testnet'),
            (reports.TRIAL, 'South Korea to allow blockchain trials for banks but excludes stablecoins'),
        ):
            with self.subTest(title=title):
                self.assertEqual(reports.scope(title), kind)
        key = reports.announcement('크라켄 해커, 공격 전 7개월간 바이낸스 등 거래소 사전 탐색')
        self.assertEqual(key, reports.announcement(CASES[reports.TIMELINE][0]))

    def test_cautious_attribution(self):
        kind = reports.TIMELINE
        title = 'Coinbase hacker probed exchanges for 19 months before attack'
        body = 'BitOK said the Coinbase hacker was preparing for the attack for at least a year and a half.'
        summary = '비트오케이는 코인베이스 해커가 공격 전 최소 1년 반 동안 사전 활동을 했다고 밝힘'
        self.assertFalse(reports.caption_reason(kind, title, body, summary))
        for wrong in ('19개월', '1년 반', '약 18개월', '최소 19개월'):
            self.assertTrue(reports.caption_reason(kind, title, body, summary.replace('최소 1년 반', wrong)))
        self.assertTrue(reports.evidence_reason(kind, title, body.replace('at least', 'exactly')))
        self.assertTrue(reports.evidence_reason(kind, title, body.replace('BitOK', 'The user')))

    def test_no_overstatement(self):
        for kind, extra in ((reports.TRIAL, '전면 허용 확정'), (reports.TESTNET, '메인넷 적용 완료'),
                            (reports.TESTNET, '안전성 입증')):
            title, body, summary, _ = CASES[kind]
            with self.subTest(kind=kind, extra=extra):
                self.assertTrue(reports.caption_reason(kind, title, body, summary + ' ' + extra))
        title, body, *_ = CASES[reports.TRIAL]
        self.assertTrue(reports.evidence_reason(reports.TRIAL, title + '…스테이블코인 제외', body.split('.')[0]))

    def test_noise_denial_and_rumor_stay_out(self):
        for title in (
            '북한, 올해 가상자산 2조원 탈취 가능성',
            '국정원, 북한 가상자산 해킹 방지에 올해 3000억원 투자',
            'Ethereum testnet launches to promote security tokens',
            '이더리움 보안 테스트넷 가동 계획',
            '국정원, 북한 올해 가상자산 탈취액 2조원 보도 부인',
            '국정원, 올해 북한 가상자산 누적 피해액 수정…2조원',
            '가상자산 3조원 탈취한 북한 해커 관련주 급등',
            'Kraken hacker identified after 7 months',
            'Coinbase hacker was preparing before attack',
            'Banks allow blockchain trials',
            '한국 은행주 블록체인 특례로 급등',
            'Ethereum plans to launch security testnet',
            'Ethereum security testnet launches token airdrop',
            'Solana launches testnet token price prediction',
        ):
            with self.subTest(title=title):
                self.assertFalse(reports.scope(title))

    def test_cross_outlet_team_and_delivery_guard(self):
        for kind, other, different in (
            (reports.ASSESSMENT, '#국정원 “#북한 올해 #암호화폐 2.5조원 #탈취”', '국정원 "북한 지난해 가상자산 2.5조원 탈취"'),
            (reports.TIMELINE, '#크라켄 #해커 공격 전 7개월간 사전 활동', '바이비트 해커 공격 전 7개월간 사전 활동'),
            (reports.TRIAL, 'South Korea to allow blockchain trials for banks but excludes stablecoins',
             '금융권 블록체인 망분리 규제 특례 승인'),
            (reports.TESTNET, '#이더리움 보안 #테스트넷 alpha-devnet-2 출시', '이더리움 보안 테스트넷 alpha-devnet-3 출시'),
        ):
            with self.subTest(kind=kind):
                first = self.row(CASES[kind][0])
                team = self.row(other, url='https://example.net/alt', ts=self.now.isoformat())
                self.assertTrue(events.repeated_announcement(first, {}, {'other': team}))
                self.assertTrue(events.repeated_announcement(first, {'other': team}))
                self.assertTrue(delivery_keys(first) & delivery_keys(team))
                later = dict(team, title=different)
                self.assertFalse(events.repeated_announcement(first, {'other': later}))
                self.assertFalse(delivery_keys(first) & delivery_keys(later))
                old = dict(team, ts=(self.now - timedelta(hours=73)).isoformat())
                self.assertFalse(events.repeated_announcement(first, {'other': old}))
