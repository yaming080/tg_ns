"""Offline examples. Neither Telegram nor a paid model is contacted."""
import ast
from contextlib import redirect_stdout
from datetime import datetime, timezone, timedelta
from io import StringIO
import os
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import doorinews_editor as editor
import news_doori_x as channel
import news_sources as sources
from news_dec24_scope import ENABLED_AT, scope, guidance
from news_coverage import coverage_scope, coverage_intake_reason
from news_event_review import review_event


CASES = (
    'Mercado Pago rolls out stablecoin-backed card spending in Brazil',
    'Binance Pay enables QR code payments for tourists across Indonesia',
    'Hong Kong launches wholesale CBDC payments for after-hours derivatives margin',
    '소시에테제네랄, 세계 최초로 자체 스테이블코인으로 내부 정산',
    '카카오페이, 코인베이스와 맞손…원화 스테이블코인 글로벌 접근성 확대',
    'DBS launches tokenized physical gold for retail investors in Singapore',
    'Nomura Research Institute and Digital Asset sign MOU to explore tokenized assets in Japan via Canton Network',
    'Securitize partners with Finstreet, Hanwha to expand tokenization across Middle East and Asia',
    'Kraken parent Payward tokenizes 88 Hong Kong-listed equities via xStocks, eyes South Korea next',
    'Russia’s Sberbank completes first pilot Bitcoin and Ethereum trades',
    'XRP Gets New Use Case as Loan Collateral, Entering $1 Trillion Business Financing Market',
    'Big Week for Cardano: ADA Futures Listed on Robinhood and Revolut X',
    "XRP Heads to Italy's Main Stock Exchange for Everyday Investors via Bitwise",
    '日 2위 증권사 다이와, 내년 기관 대상 가상자산 거래 서비스 추진',
    'Russia’s central bank proposes mandatory crypto holdings reports for large companies from 2028',
    "Senate's FY2027 defense bill would extend Fed CBDC ban to 2031",
    '美 SEC, 자체 보관형 지갑 규제 손본다…거래 중개 기준 마련',
    'Senate confirms SEC and CFTC commissioners as crypto, prediction markets oversight looms',
    "Stellar (XLM) Just Passed Solana (SOL). Here's What Happened",
    "Jed McCaleb's Stellar (XLM) Dethrones Solana for Top-3 Spot in Global RWA Market",
)


def story(title):
    return dict(title=title, url='https://example.org/new',
                pub=datetime.now(timezone.utc).isoformat())


class TeamEligibility(unittest.TestCase):
    def test_twenty_types_reach_review_but_not_old_queue(self):
        for title in CASES:
            item = story(title)
            if title == CASES[18]:
                item['desc'] = 'Stellar reaches $2 billion in tokenized US Treasury market.'
            with self.subTest(title=title), redirect_stdout(StringIO()):
                self.assertTrue(scope(item))
                self.assertTrue(editor.matches_keywords(item, [], [], []))
                self.assertFalse(editor._is_hard_blocked(dict(item, article_text=title))[0])
                self.assertIn('추가 심사 범위', editor._scope_guidance(title))
                self.assertTrue(coverage_intake_reason(dict(item,pub=ENABLED_AT.isoformat())))
                self.assertTrue(coverage_intake_reason(dict(item,pub='')))

    def test_subject_is_not_an_incidental_ticker(self):
        for title in ('Sui launches a bank stablecoin payment service',
                      'Bank launches USDC payment platform on Sui',
                      'Bank tests XRP payments after XRPL vulnerability disclosure',
                      'XRP whales move to exchange as liquidation risk spikes',
                      'Bitcoin price prediction after Fed rate decision',
                      'XRP futures price forecast ahead of Robinhood launch',
                      'Stellar (XLM) overtakes Solana by market cap',
                      'ECB 정책금리 동결 전망',
                      'Bank of England set to raise rates ahead of CPI',
                      'Investors expect Fed to raise interest rates by 25 basis points',
                      'Stellar (XLM) sees weekly drop in DEX volume while RWA hits $4B',
                      '토큰증권 기업 직접 발행 길 열었지만 당국 기준은 미정',
                      'Bitcoin reaction as Fed raises rates',
                      '기준금리 인상에도 美국채 금리 역주행',
                      'Bitcoin ETF price rises after a new survey',
                      CASES[18]):
            with self.subTest(title=title):
                self.assertFalse(scope(story(title)) and not editor._is_hard_blocked(story(title))[0])
        self.assertFalse(coverage_scope(story(CASES[17]+' | RSI analysis')))
        self.assertFalse(coverage_scope(story(CASES[17]+' | MACD')))
        for extra in (dict(url='https://www.blockmedia.co.kr/archives/123'),
                      dict(article_text='Sponsored content. Sign up with referral code XYZ')):
            self.assertTrue(editor._is_hard_blocked(dict(story(CASES[4]),**extra))[0])

    def test_confirmed_macro_and_attributed_business_statements(self):
        for title in ('ECB, 정책금리 인상…예금금리 연 2.75%', '美 11월 근원CPI 2.9% 상승',
                      'Fed raises rates by 25 basis points', '美 신규 실업수당 청구 18만1000건',
                      '코인베이스 CEO "스테이블코인 결제망 확대 계획"'):
            with self.subTest(title=title), redirect_stdout(StringIO()):
                self.assertTrue(editor.matches_keywords(story(title), [], [], []))
        self.assertIn('실명', guidance('Larry Fink says tokenization will expand'))

    def test_source_marked_as_empty_cannot_advance_or_replay(self):
        cb = 'https://cryptobriefing.com/feed/'
        other = 'https://example.org/rss'
        now = datetime.now(timezone.utc)
        old = (now-timedelta(days=1)).isoformat()
        st={'source_baselines':{url:dict(activated_at=old,baseline_urls=[]) for url in (cb,other)}}
        empty = '<rss><channel><description>Feed has moved to News API</description></channel></rss>'
        feed = ('<rss><channel><item><title>Second publisher</title><link>https://example.org/new</link>'
                f'<pubDate>{now.isoformat()}</pubDate></item></channel></rss>')
        logs=[]
        with patch.object(sources,'NEW_FEEDS',[('크립토브리핑',cb),('other',other)]):
            rows=sources.collect_new_sources(st,Mock(side_effect=[empty,feed]),Mock(),logs.append,now)
        self.assertEqual([r['title'] for r in rows], ['Second publisher'])
        self.assertEqual(st['source_baselines'][cb]['activated_at'],old)
        self.assertIn('::warning::크립토브리핑',logs[0])


class TeamDuplicateChecks(unittest.TestCase):
    def test_live_news_path_checks_earlier_posts_and_races(self):
        path=Path(editor.__file__).with_name('doorinews_bot.py')
        main=[n for n in ast.parse(path.read_text(encoding='utf8')).body
              if isinstance(n,ast.FunctionDef) and n.name=='main'][-1]
        item=story(CASES[4])
        prior={'channel/1':dict(title='Other',url='https://example.org/other')}
        same={'channel/2':dict(title='Team post',url=item['url']+'/?utm_campaign=example')}
        other_link={'channel/3':dict(title='Same event in Korean',url='https://example.com/another')}
        for before, after, prepared, sent in (
                (same,same,0,0), (prior,same,1,0), (prior,{**prior,**other_link},1,0),
                (prior,ValueError('no channel'),1,0), (prior,prior,1,1)):
            send=Mock(return_value=True)
            prepare=Mock(return_value=dict(status='ready',image=object(),caption='example',attempts=[]))
            row=item.copy()
            ns=dict(log=Mock(),STATE_FILE='',load_state=lambda _:dict(posted={}),save_state=Mock(),
                    prune_posted_older_than=lambda p,days:p,FEEDS=[],collect_new_sources=lambda *_:[row],
                    http_get=None,PORTFOLIO_COINS=[],ECON_KEYWORDS=[],KOREAN_KEYWORDS=[],matches_keywords=lambda *_:True,
                    normalize_for_duplicate=str,build_story_signature=lambda _: '',build_canonical_topic_key=lambda _: '',
                    is_canonical_duplicate=lambda *_:False,is_duplicate=lambda *_:False,is_semantically_duplicate=lambda *_:False,
                    INITIAL_RUN=False,POST_ENABLED=True,prepare_publication=prepare,build_message=None,openai_client=None,
                    OPENAI_MODEL='mock',TELEGRAM_BOT_TOKEN='mock',TELEGRAM_CHANNEL_ID='mock',send_reviewed_photo=send,
                    update_posted=Mock(),remember_context=Mock(),time=SimpleNamespace(sleep=Mock()))
            exec(compile(ast.Module(body=[main],type_ignores=[]),str(path),'exec'),ns)
            with patch.dict(os.environ,{'DOORI_X_HISTORY':'true','DOORI_X_ENABLED':'false'}), \
                    patch.object(channel,'channel_history',side_effect=[before,after]):
                ns['main']()
            self.assertEqual(prepare.call_count,prepared)
            self.assertEqual(send.call_count,sent)
            if prepared:
                self.assertIn('channel/1',row['_channel_history'])

    def test_same_url_is_rejected_before_event_api(self):
        model=Mock()
        item=story(CASES[4])
        combined=channel.merge_history({}, {'channel/1':dict(url=item['url'],title='팀원이 먼저 올린 기사')})
        self.assertEqual(review_event(item,'원화 스테이블코인 협력',combined,model)['status'],'duplicate')
        model.assert_not_called()
