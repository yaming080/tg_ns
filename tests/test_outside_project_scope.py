import json
import unittest
from datetime import datetime, timezone
from unittest.mock import patch
import doorinews_editor as e
import news_asset_scope as a
import news_review_cache as cache

def story(title, **extra):
    return dict(title=title,url='https://example.com/new-story',
                pub=datetime.now(timezone.utc).isoformat(),**extra)

class OutsideScopeTests(unittest.TestCase):
    def test_actual_post_title_rejected_before_model(self):
        s=story("Bitcoin treasury companies get two Anchorage routes into Sui's Hashi",
                desc='BTC collateral financing through Sui. Anchorage joins the mainnet.')
        with patch.object(e,'_call_openai') as api:
            self.assertFalse(e.matches_keywords(s,[],[],[]))
            self.assertEqual(e.build_message(s),'')
            self.assertIn('SUI',e._is_hard_blocked(s)[1])
            api.assert_not_called()

    def test_collateral_or_stablecoin_keyword_does_not_bypass(self):
        for title in ("Anchorage joins Sui’s Hashi Bitcoin collateral platform",
                      '앵커리지, 수이의 비트코인 금융망 해시 참여',
                      'Sui partners with bank for USDC treasury service',
                      'USDC launches on Sui network',
                      'Aptos launches USDT collateral platform'):
            with self.subTest(title=title):
                self.assertTrue(e._is_hard_blocked(story(title))[0])
                self.assertTrue(a.outside_project_reason(story(title)))

    def test_parallel_eth_sol_support_still_reviewed(self):
        s=story('HashKey, BitGo add ETH and SOL staking for institutions')
        self.assertFalse(a.outside_project_reason(s))
        self.assertTrue(e.matches_keywords(s,[],[],[]))

    def test_background_names_and_common_words_are_not_blacklist(self):
        for title in ('Bitcoin service launches near major bank',
                      'SEC custody rules cite Bitcoin and Sui as examples',
                      'XRP Ledger adds new features; Solana mentioned in comparison',
                      'Ethereum upgrades its settlement with Solana tools'):
            self.assertFalse(a.outside_project_reason(story(title)),title)

    def test_industry_news_without_coin_still_reviewed(self):
        s=story('프랑스, 스테이블코인 과세 추진…투자 손실은 10년 공제')
        self.assertTrue(e.matches_keywords(s,[],[],[]))

    def test_neutral_title_but_outside_project_body_uses_existing_review(self):
        s=story('Bitcoin treasury companies access new financing routes',
                article_text="Anchorage joined Sui's Hashi platform as an initial partner. BTC is the collateral.")
        response=json.dumps(dict(publish=False,reason='수이 플랫폼 채택이 핵심',checks={
            k:k!='allowed_category' for k in ('faithful','conditions_preserved','allowed_category',
                'new_substantive_fact','source_sufficient','understandable')}))
        prompts=[]
        results=iter(['앵커리지가 수이의 해시 BTC 담보 플랫폼에 참여했다고 밝힘',response])
        with patch.object(e,'_RUNTIME',{'OPENAI_MODEL':'gpt-6-luna'}),patch.object(e,'_call_openai',
                side_effect=lambda text:prompts.append(text) or next(results)) as api:
            with cache.review_session({},lambda:None,logger=lambda *_:None):
                self.assertEqual(e._rewrite_summary(s),'')
            self.assertEqual(api.call_count,2)
        for prompt in prompts:
            self.assertIn('수이 이름을 지우고',prompt)
            self.assertIn('allowed_category=false',prompt)

    def test_outside_network_results_are_not_stablecoin_news(self):
        from news_confirmed_events import scope, TRANSFERS
        for title in ('솔라나, 올해 스테이블코인 이동액 6조달러 돌파…네트워크 가동률 100%',
                      'Solana stablecoin transfers top $6 trillion in 2026 as uptime hits 100%',
                      'USDC transfer volume on Solana hit $3 trillion this year',
                      '#SOL, 2분기 USDT 이체 총액 5억 돌파',
                      '수이 네트워크, 신규 지갑 수 100만개 달성',
                      'Avalanche network reports record transaction volume',
                      'Base stablecoin transfers reached $1T this year',
                      '폴리곤, 올해 네트워크 실적 공개',
                      'Solana processed $6T worth of USDC this year'):
            with self.subTest(title=title), patch.object(e, '_call_openai') as api:
                item = story(title)
                self.assertTrue(a.outside_project_reason(item))
                self.assertNotEqual(scope(title), TRANSFERS)
                self.assertFalse(e.matches_keywords(item, [], [], []))
                self.assertEqual(e.build_message(item), '')
                api.assert_not_called()

    def test_network_disclosed_by_lead_or_cached_summary(self):
        from news_quality import manual_post_reason
        title = '올해 스테이블코인 전송액 2조달러 돌파'
        lead = '솔라나 재단은 올해 네트워크 현황 보고서를 공개했다. 스테이블코인 전송액이 2조 달러를 넘었다.'
        self.assertTrue(manual_post_reason({'url': 'https://www.bloomingbit.io/feed/news/127597/?utm_source=test'}))
        for field in ('desc', 'article_text'):
            item = story(title, **{field: lead})
            with self.subTest(field=field), patch.object(e, '_call_openai') as api:
                self.assertIn('SOL', e._is_hard_blocked(item)[1])
                self.assertEqual(e.build_message(item), '')
                api.assert_not_called()
        with patch.object(e, '_rewrite_summary', return_value=lead) as rewrite:
            self.assertEqual(e.build_message(story(title)), '')
            rewrite.assert_called_once()

    def test_independent_payment_market_and_policy_are_not_network_reports(self):
        for title in ('토큰화 주식 배당금을 솔라나에서 USDC로 지급',
                      '은행 두 곳, 솔라나 네트워크에서 USDC 결제액 1억달러 발표',
                      'Bank reports $1B stablecoin payments for clients on Solana',
                      '글로벌 스테이블코인 거래액 10조달러, 전체 시장 집계에 솔라나 포함',
                      'USDC transfer volume across 8 chains including Solana hit $12 trillion',
                      'Stellar overtakes Solana in stablecoin transfer volume this year',
                      '스텔라, 올해 스테이블코인 전송액 2조달러 돌파',
                      'Solana co-founder discusses the Federal Reserve rate decision'):
            with self.subTest(title=title):
                self.assertFalse(a.outside_project_reason(story(title)))
        general = story('금융결제원, 은행 이체액 100조 원 발표',
                        article_text='일부 고객은 솔라나 네트워크에서 거래량 증가를 보고했다.')
        self.assertFalse(a.outside_project_reason(general))

    def test_guarded_and_manual_photos_cannot_override_subject_or_deleted_url(self):
        from news_images import ReviewedImage, send_reviewed_photo
        from types import SimpleNamespace
        image = ReviewedImage('https://example.org/dollars.jpg', b'approved', 'image/jpeg', 800, 450, 'reviewed')
        article = story('Solana stablecoin transfers top $6 trillion this year')
        body = '올해 스테이블코인 이동액을 공개함'
        with patch('news_telegram.deliver', return_value=True) as send:
            for guard, caption in (
                    (SimpleNamespace(story=article), body),
                    (None, '솔라나 네트워크의 연간 #스테이블코인 #이동액 6조달러 돌파'),
                    (None, body + '\n🌐 채널\n<a href="https://bloomingbit.io/feed/news/127597">출처</a>')):
                self.assertFalse(send_reviewed_photo('test', '@offline', image, caption, print, guard))
            send.assert_not_called()
            self.assertTrue(send_reviewed_photo('test', '@offline', image, '애플 주식 배당을 솔라나에서 USDC로 지급'))
            send.assert_called_once()

    def test_previous_repair_cache_cannot_bypass_new_policy(self):
        scopes=[]
        s=story('Bitcoin treasury companies access financing',article_text='New institutional service evidence.')
        with patch.object(e,'repair_memory',side_effect=lambda scope:scopes.append(scope) or {'summary':''}):
            self.assertEqual(e._rewrite_summary(s),'')
        self.assertIn(a.POLICY,scopes[0]['policy'])

    def test_third_pass_adverse_filter_remains_active(self):
        self.assertIn('포트폴리오 악재',e._is_hard_blocked(story('XRP Ledger critical vulnerability patched'))[1])

    def test_final_summary_cannot_hide_outside_platform_under_btc_title(self):
        s=story('Bitcoin treasury companies launch financing service')
        with patch.object(e,'_rewrite_summary',return_value='앵커리지가 수이의 비트코인 금융망 해시에 참여했다고 밝힘'):
            self.assertEqual(e.build_message(s),'')

if __name__=='__main__': unittest.main()
