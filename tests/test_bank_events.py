"""Check the banking routes locally. Fixtures use relative timestamps, never a live channel."""
from contextlib import redirect_stdout
from datetime import datetime, timedelta, timezone
from io import StringIO
import re
from unittest import TestCase
from unittest.mock import patch

import doorinews_editor as editor
import news_bank_events as bank
import news_policy_events as events
import news_quality as quality
from news_publication import prepare_publication
from news_telegram import delivery_keys


REGISTRY = ('Ripple National Trust Bank listed in OCC directory alongside other banks',
            'The OCC directory lists active trust banks as of June 30. Ripple National Trust Bank appears '
            'in the list with charter number 25601 and RSSD 6081234. The charter took effect on March 10.',
            '미국 통화감독청이 6월 30일 기준 영업 중인 신탁은행 명단에 리플 내셔널 트러스트 뱅크를 등재함')
PAYMENT = ('Ripple partner BNY explains FedNow connection',
           f'On {datetime.now(timezone.utc).date().isoformat()}, a BNY official discussed interoperability '
           'between FedNow and always-on blockchain services. '
           'BNY separately supports XRP and RLUSD on its custody platform.',
           '공개된 영상에서 뉴욕멜론은행 임원이 실시간 결제망 페드나우와 블록체인의 상호운용 방식을 설명함\n\n'
           '뉴욕멜론은행은 XRP와 RLUSD 수탁을 지원함')
NETWORK = ('HSBC joins Ant International blockchain payments network',
           'HSBC joined the Ant International blockchain network for real-time cross-border payments.',
           'HSBC가 앤트인터내셔널의 블록체인 결제망에 참여해 실시간 국제송금을 지원함')
APPROVAL = ('크라켄, 일본 금융청 승인 획득',
            '암호화폐 거래소 크라켄이 일본 금융청의 심사를 통과해 현지 서비스를 출시할 예정이다.',
            '암호화폐 거래소 크라켄이 일본 금융청의 심사를 통과함')
PROPOSAL = ('Indian lawmakers propose crypto exchange insurance to protect customers from theft',
            'India’s parliamentary finance committee proposed an industry-funded insurance fund for crypto '
            'exchange customers exposed to theft. A hearing covered annual cybersecurity audits and independent '
            'verification of exchange reserves and liabilities. There were security losses last year.',
            '인도 의회가 도난 피해에 대비해 암호화폐 거래소가 보험료를 부담하는 이용자 보호 방안을 제안함')
CASES = ((REGISTRY, bank.REGISTER), (PAYMENT, bank.RAIL), (NETWORK, bank.NETWORK),
         (APPROVAL, bank.PERMIT), (PROPOSAL, bank.FUND))


def make_story(case):
    stamp = datetime.now(timezone.utc).isoformat()
    return dict(title=case[0], article_text=case[1], desc='', url='https://example.org/accounts',
                pub=stamp, page_published_at=stamp, _source_kind='article_body')


def caption(story, text):
    with patch.object(editor, '_rewrite_summary', return_value=text), redirect_stdout(StringIO()):
        return editor.build_message(story)


class BankEventTests(TestCase):
    def setUp(self):
        timer = patch.object(bank, 'ENABLED_AT', datetime.now(timezone.utc) - timedelta(minutes=12))
        timer.start()
        self.addCleanup(timer.stop)

    def test_feed_evidence_and_formatted_caption(self):
        for case, kind in CASES:
            with self.subTest(kind=kind):
                story = make_story(case)
                feed = {k: story[k] for k in ('pub', 'title', 'url', 'desc')}
                self.assertEqual(quality.primary_policy_event(feed), kind)
                with redirect_stdout(StringIO()):
                    self.assertTrue(editor.matches_keywords(feed, [], [], []))
                self.assertIn(bank.NOTES[kind], events.guidance(case[0]))
                self.assertFalse(editor._is_hard_blocked(story)[0])
                self.assertTrue(quality.limited_rollout(story))
                for reason in ('title_only', 'rss_description'):
                    self.assertTrue(quality.policy_event_intake_reason(dict(story, _source_kind=reason)))
                self.assertTrue(quality.policy_event_intake_reason(dict(story, article_text='관련 없는 문단')))
                old = (bank.ENABLED_AT - timedelta(seconds=1)).isoformat()
                for key in ('pub', 'page_published_at'):
                    self.assertTrue(quality.policy_event_intake_reason(dict(story, **{key: old})))
                result = caption(story, case[2])
                self.assertTrue(result, story.get('_preparation_reason'))
                self.assertTrue(quality.valid_caption(result))
                self.assertFalse(quality.publication_scope_reason(story, result))
                self.assertTrue(quality.publication_scope_reason(story, result + ' #SOL'))
                self.assertTrue(result.endswith(' '.join(editor.FIXED_FOOTER_TAGS)))
                tags = re.findall(r'#\w+', result.partition('🌐')[0])
                self.assertTrue(3 <= len(tags) <= 6 and len(tags) == len(set(tags)))
                self.assertFalse({'#BTC', '#비트코인'} & set(tags))
                self.assertFalse({'#BNY', '#뉴욕멜론은행'} <= set(tags))
                self.assertTrue(editor._is_hard_blocked(dict(story, source='블록미디어'))[0])
                self.assertTrue(editor._is_hard_blocked(dict(story, title='Solana ' + case[0]))[0])
                held = prepare_publication(story, lambda _: result, None, 'offline', selector=lambda *args: (None, []))
                self.assertEqual(held['status'], 'held')
                self.assertIn('이미지', held['reason'])

    def test_asset_overlap_does_not_merge_unrelated_counterparties(self):
        story = make_story(PAYMENT)
        old = ('action_launch | action_sell | action_support | asset_rlusd | asset_stablecoin | '
               'asset_xrp | asset_xrpl | entity_리플 | entity_업홀드 | object_rlusd')
        story['desc'] = 'Ripple partner BNY supports XRP and RLUSD custody and payments.'
        key = editor.build_canonical_topic_key(story)
        self.assertFalse(editor.is_canonical_duplicate(key, {old}))
        self.assertFalse(editor.is_semantically_duplicate(story, [old], ['Uphold launches XRP-backed RLUSD lending']))
        self.assertFalse(events.repeated_announcement(story, dict(other=dict(
            title='업홀드, XRP 담보로 RLUSD 대출 출시', ts=story['pub'])), summary=PAYMENT[2]))
        self.assertTrue(delivery_keys(story))

    def test_equivalent_reprints_across_languages_are_still_blocked(self):
        for case, kind in CASES:
            with self.subTest(kind=kind):
                story = make_story(case)
                row = dict(title=case[2].split('\n')[0], summary=case[2], ts=story['pub'])
                self.assertTrue(events.repeated_announcement(story, {}, {'manual': row}, case[2]))
                self.assertTrue(events.repeated_announcement(story, {'sent': row}, summary=case[2]))
        first = make_story(REGISTRY)
        other = dict(first, title='Ripple National Trust Bank listed as active by US banking regulator')
        self.assertTrue(delivery_keys(first) & delivery_keys(dict(other, url='https://example.org/other')))
        for headline in ('리플, OCC 신탁은행 인가 신청', '서클, OCC 신탁은행 명단에 등재',
                         '리플, OCC 신탁은행 명단에서 제외'):
            self.assertFalse(events.repeated_announcement(first, {'old': dict(title=headline, ts=first['pub'])}))
        for headline in ('BNY launches new FedNow connection', 'HSBC explains connection to FedNow',
                         'BNY mentions SWIFT connections'):
            self.assertFalse(events.repeated_announcement(make_story(PAYMENT), {'old': dict(title=headline, ts=first['pub'])}))

    def test_wrong_actor_stage_and_unsupported_claims(self):
        for case, old, replacement in (
            (REGISTRY, '6월 30일', '3월 10일'), (REGISTRY, '리플', '서클'),
            (REGISTRY, '등재함', '등재하고 연준 결제망 접근을 승인함'),
            (REGISTRY, '등재함', '등재함. 인가번호 6081234'),
            (REGISTRY, '등재함', '등재함. RSSD 6081235'),
            (PAYMENT, '설명함', '설명하고 XRP 결제 연동을 발표함'),
            (PAYMENT, 'XRP와 RLUSD', 'USDC'), (PAYMENT, '페드나우', '스위프트'),
            (NETWORK, 'HSBC', 'JP모건'), (NETWORK, '참여해', '참여해 1조 달러의'),
            (APPROVAL, '통과함', '통과해 서비스를 출시함'),
            (PROPOSAL, '제안함', '의무화함'), (PROPOSAL, '거래소가', '정부가'),
        ):
            with self.subTest(replacement=replacement):
                self.assertFalse(caption(make_story(case), case[2].replace(old, replacement)))

    def test_headlines_and_incomplete_sources(self):
        for title in ('Ripple National Trust Bank price forecast after OCC listing',
                      'BNY XRP 가격 전망과 FedNow 연결설', '크라켄, 일본 금융청에 승인 신청',
                      'HSBC plans to join Ant blockchain payments network', '사토시 추정 보유량 재분석',
                      'Crypto exchange insurance fund market size grows', 'BNY mentions XRP custody'):
            self.assertFalse(bank.scope(title))
        for case, old, new in ((REGISTRY, 'active', 'inactive'), (REGISTRY, 'Ripple', 'Paxos'),
                               (PAYMENT, 'discussed', 'never discussed'), (PAYMENT, 'FedNow', 'SWIFT'),
                               (NETWORK, 'joined', 'plans to join'), (PROPOSAL, 'committee', 'lobbyists'),
                               (APPROVAL, '통과해', '통과하지 못해')):
            with self.subTest(new=new):
                story = make_story(case)
                story['article_text'] = story['article_text'].replace(old, new)
                self.assertTrue(quality.policy_event_intake_reason(story))

    def test_clip_dates_and_background_do_not_refresh_old_speech(self):
        today = datetime.now(timezone.utc).date()
        current = today.isoformat()
        old = (today - timedelta(days=115)).isoformat()
        title = PAYMENT[0]
        for body in (
            f'An investor shared a video on {current}. BNY discussed FedNow interoperability with blockchain.',
            f'On {old}, a BNY executive discussed how FedNow and blockchain could work together. '
            f'An investor reposted that clip on {current}.',
            f'A video posted on {current} shows BNY discussing FedNow interoperability with blockchain.',
            '지난 5월 행사에서 뉴욕멜론은행이 페드나우와 블록체인의 상호운용을 설명함',
        ):
            with self.subTest(body=body):
                story = make_story((title, body, ''))
                self.assertTrue(quality.freshness_reason(story))
                with patch.object(editor, '_call_openai') as call, redirect_stdout(StringIO()):
                    self.assertFalse(editor.build_message(story))
                    call.assert_not_called()
        for body in (
            f'On {current}, a BNY executive discussed how FedNow and blockchain can work together.',
            f'{today.year}년 {today.month}월 {today.day}일 뉴욕멜론은행 임원이 결제망 페드나우와 블록체인의 상호운용 방식을 설명함',
        ):
            self.assertFalse(quality.freshness_reason(make_story((title, body, ''))))
        archive = make_story(('Trump family comments on Ripple', 'In an old interview, Eric Trump praised Ripple.', ''))
        self.assertTrue(quality.freshness_reason(archive))
        self.assertTrue(quality.freshness_reason(dict(archive, article_text=f'At a conference on {old}, the CEO said XRP is useful.')))
        decision = make_story(APPROVAL)
        decision['article_text'] += f' In an old interview on {old}, an official discussed this topic.'
        self.assertFalse(quality.freshness_reason(decision))

    def test_date_cutoff_is_required_when_reported_and_not_a_charter_or_reshare(self):
        title, body, text = REGISTRY
        for bad in ('', '2025년 6월 30일 기준 ', '3월 10일 기준 ', '2026-06-30 기준 '):
            self.assertTrue(bank.caption_reason(bank.REGISTER, title, body, text.replace('6월 30일 기준 ', bad)))
        with_year = body.replace('June 30.', 'June 30, 2024.')
        self.assertFalse(bank.caption_reason(bank.REGISTER, title, with_year, text.replace('6월', '2024년 6월')))

    def test_undated_month_and_reporting_date_cannot_revive_original_remarks(self):
        now = datetime(2026, 12, 30, tzinfo=timezone.utc)
        story = dict(make_story(PAYMENT), pub=now.isoformat(), page_published_at=now.isoformat())
        for lead in (
            'At a conference in May, an executive discussed financial networks.',
            'A banking executive said in May that companies need blockchain.',
            'In a newly shared video from May, the CEO said the company would expand its reach.',
            'In a reshare of a clip from May, BNY discussed FedNow integration with blockchain.',
            '지난 5월 리플 대표는 규제 정책에 대한 견해를 설명했다.',
            'Speaking at the May conference, a representative said the network worked.',
            'In an interview in May 2026, an executive discussed the bank’s services.',
            'At a conference held on 18 May 2026, the executive discussed payments.',
            '5월 행사에서 대표가 디지털자산 사업 계획을 설명했다.',
            '5월에 열린 연례 콘퍼런스에서 임원이 블록체인 결제에 관해 발언했다.',
        ):
            sample = dict(story, title='Bank executive discusses crypto payments', article_text=lead)
            self.assertTrue(quality.freshness_reason(sample, now), lead)
            self.assertTrue(quality.freshness_reason(dict(sample, pub='', page_published_at=''), now), lead)
        for lead in (
            'In a video filmed in May and circulated on December 30, BNY explained FedNow interoperability with blockchain.',
            'On December 30, a reporter said BNY had discussed FedNow interoperability with blockchain during a May conference.',
        ):
            self.assertTrue(quality.freshness_reason(dict(story, article_text=lead), now), lead)
        for lead in (
            'BNY explained FedNow interoperability with blockchain on December 30, 2026.',
            'At a conference on 30 December 2026, BNY discussed FedNow and blockchain interoperability.',
            'At the December 30 conference, BNY discussed FedNow and blockchain interoperability.',
        ):
            self.assertFalse(quality.freshness_reason(dict(story, article_text=lead), now), lead)
        self.assertFalse(quality.freshness_reason(dict(story, title=APPROVAL[0],
            article_text=APPROVAL[1] + ' 5월 행사에서 대표는 세부 계획을 설명했다.'), now))

    def test_month_attribution_does_not_suppress_a_new_decision_or_modal_verb(self):
        now = datetime(2026, 12, 30, tzinfo=timezone.utc)
        story = dict(pub=now.isoformat(), page_published_at=now.isoformat())
        for title, source in (
            ('Bank announces plans', 'The CEO said he may hold a conference in the US this summer.'),
            ('BNY launches new FedNow connection', 'BNY launched the connection on December 30, as explained at a May conference.'),
            ('은행, 해외 결제 서비스 개시', '은행이 12월 30일 해외 결제 서비스를 개시하며 지난 5월 행사에서 설명했던 구상을 실행했다.'),
        ):
            self.assertFalse(quality.freshness_reason(dict(story, title=title, article_text=source), now), source)

    def test_remarks_across_new_year_and_future_dates(self):
        now = datetime.now(timezone.utc).replace(month=1, day=1, hour=6)
        story = dict(make_story(PAYMENT), pub=now.isoformat(), page_published_at=now.isoformat())
        for day, held in (('Dec. 31', False), ('Dec. 12', True), ('Jan. 12', True), ('Feb. 31', True)):
            body = f'On {day}, BNY explained how blockchain complements FedNow.'
            self.assertEqual(bool(quality.freshness_reason(dict(story, article_text=body), now=now)), held)

    def test_unpublished_same_title_does_not_consume_another_source(self):
        # Only the deployed candidate generator is compiled. No API, bot or
        # credentials are instantiated during the dry test.
        import ast
        from pathlib import Path
        from unittest.mock import Mock
        from types import SimpleNamespace
        path = Path(editor.__file__).with_name('doorinews_bot.py')
        tree = ast.parse(path.read_text(encoding='utf8'))
        function = next(node for node in ast.walk(tree)
                        if isinstance(node, ast.FunctionDef) and node.name == 'candidate_stories')
        first = make_story(REGISTRY)
        second = dict(first, url='https://example.net/independent-report')
        third = dict(first, url='https://example.net/reprint')
        rows = [first, dict(first), second, third]
        ns = dict(filtered=rows, doori_x=SimpleNamespace(is_doori=lambda _: False),
                  state={}, posted={}, channel={}, log=Mock(), save_state=Mock(), STATE_FILE='',
                  live=True, seen_topic_keys=set(), seen_canonical_keys=set(), seen_urls=set(),
                  seen_titles=[], seen_signatures=[], normalize_for_duplicate=str.casefold,
                  build_story_signature=editor.build_story_signature, delivery_keys=delivery_keys,
                  held=lambda *_: False, is_duplicate=lambda *_: False,
                  repeated_announcement=events.repeated_announcement,
                  build_canonical_topic_key=editor.build_canonical_topic_key,
                  is_canonical_duplicate=editor.is_canonical_duplicate,
                  is_semantically_duplicate=editor.is_semantically_duplicate)
        exec(compile(ast.Module(body=[function], type_ignores=[]), str(path), 'exec'), ns)
        candidates = ns['candidate_stories']()
        self.assertEqual(next(candidates), first)
        first['article_text'] = ''  # enriched source not available
        self.assertEqual(next(candidates), second)
        ns['posted']['delivered'] = dict(title=second['title'], ts=second['pub'])
        self.assertFalse(list(candidates))
