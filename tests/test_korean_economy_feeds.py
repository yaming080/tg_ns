"""Offline release checks. The dispatch loop uses a fake sender."""
import ast
import os
from contextlib import redirect_stdout
from datetime import datetime, timedelta, timezone
from io import StringIO
from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch

import doorinews_editor as ed
import news_sources as feeds
import news_korea_economy as korea
from news_source_cleanup import extract_article_text

NOW = datetime(2026, 12, 25, 17, 0, tzinfo=timezone.utc)


def item(title, **more):
    return dict(dict(title=title, url='https://example.org/item',
                     pub=datetime.now(timezone.utc).isoformat()), **more)


class KoreanNews(TestCase):
    def test_official_policy_and_numbers(self):
        for title in ('금통위, 기준금리 0.25%p 인하', '한국은행, 지급준비율 인하',
                      '한국은행, 다음달 7조원 규모 통안증권 발행',
                      '통계청, 11월 소비자물가 2.1% 상승', '11월 소비자물가 전년 대비 2.1% 상승',
                      '한국 3분기 GDP 0.8% 성장', '한국 실업률 3.1% 기록',
                      '한국 11월 수출 전년 대비 12% 증가', '한국 11월 경상수지 80억 달러 흑자',
                      '금융위, 가계대출 DSR 규제 강화 발표', '정부, 외환시장 안정 대책 발표',
                      '국민연금, 국내주식 보유 비중 확대 결정'):
            with self.subTest(title=title), redirect_stdout(StringIO()):
                self.assertTrue(ed.matches_keywords(item(title), [], [], []))
                self.assertIn(korea.scope(title), ed._scope_guidance(title))
                for props in ({'pub': ''}, {'pub': korea.ENABLED_AT.isoformat()},
                              {'url':'https://blockmedia.co.kr/a'}, {'article_text':'Sponsored content.'},
                              {'article_text':'증권사에 따르면 내년 주가가 오른다.'}):
                    self.assertTrue(ed._is_hard_blocked(item(title, **props))[0], props)

    def test_no_reaction_forecast_or_price_cards(self):
        for title in ('한국은행, 기준금리 동결 가능성', '한국은행 기준금리 인하에 코스피 급등',
                      '한은, 내년 기준금리 인하 전망', '코스피 1% 상승 마감', '원·달러 환율, 1335원 마감',
                      '국민연금, 국내주식 매도세 지속', '통계청 소비자물가 3% 예상',
                      '기업별 수출 증가율 10%', '한국 증시 전망', '신한은행 유기동물 나눔 행사'):
            with self.subTest(title=title), redirect_stdout(StringIO()):
                self.assertFalse(ed.matches_keywords(item(title), [], [], []))

    def test_caption(self):
        title='통계청, 11월 소비자물가 2.1% 상승'
        story=item(title,article_text='통계청이 발표한 소비자물가가 11월 전년 동월 대비 2.1% 올랐다.')
        self.assertFalse(ed._is_hard_blocked(story)[0])
        with patch.object(ed,'_rewrite_summary',return_value='통계청이 11월 소비자물가가 전년 대비 2.1% 올랐다고 발표함'):
            caption=ed.build_message(story)
        self.assertIn('#통계청',caption)
        self.assertIn('#소비자물가',caption)
        self.assertEqual(caption.count('#비트코인'),1)


class NewSources(TestCase):
    def test_first_snapshot_never_sends_or_revives(self):
        state={}
        def xml(url):
            host=url.split('/')[2]
            return '<rss><channel>'+''.join(
                f'<item><title>News {i}</title><link>https://{host}/news/{i}</link><pubDate>{(NOW-timedelta(minutes=i)).isoformat()}</pubDate></item>'
                for i in range(20))+'</channel></rss>'
        with patch.object(feeds,'NEW_FEEDS',feeds.ADDED_FEEDS):
            self.assertEqual(feeds.collect_new_sources(state,xml,Mock(),Mock(),NOW),[])
            self.assertEqual(len(state['source_baselines']),3)
            self.assertEqual(feeds.collect_new_sources(state,xml,Mock(),Mock(),NOW+timedelta(hours=1)),[])
        for name,url in feeds.ADDED_FEEDS:
            host=url.split('/')[2]
            def row(path,minutes):
                return item('A new report',url='https://'+host+path,pub=(NOW+timedelta(minutes=minutes)).isoformat())
            rows=[row('/news/0?utm_source=rss',10),row('/news/a',1),row('/news/b',32),row('/videos/ad',25),row('/news/older',-2)]
            t=NOW+timedelta(hours=1)
            usable=feeds.after_baseline(state,url,rows,t)
            selected=feeds.order_candidates(feeds.rollout_candidates(usable,url,state,t))
            self.assertEqual([s['url'].split('/')[-1] for s in selected],['b','a'])
            self.assertTrue(all(s['_feed_ramp'] for s in selected))
            self.assertTrue(feeds.new_source_reason(dict(selected[0],page_published_at=NOW.isoformat())))
            self.assertFalse(feeds.rollout_candidates(usable,url,state,NOW+timedelta(hours=25)))
            self.assertFalse(feeds.rollout_candidates([row('/news/c',1450)],url,state,NOW+timedelta(hours=25))[0]['_feed_ramp'])

    def test_decrypt_body_and_card(self):
        body='Actual report. '*24
        url='https://decrypt.co/305/a'
        page=f'<link rel="canonical" href="{url}"><h1>New event</h1><div class="grid post-content"><p>{body}</p><article><p>Not part of the actual report.</p></article></div>'
        self.assertEqual(extract_article_text(page,url,'New event'),body.strip())
        self.assertEqual(extract_article_text(page,url,'Other'),'')

    def test_one_total_per_run_other_feeds_unaffected(self):
        path=Path(ed.__file__).with_name('doorinews_bot.py')
        main=[n for n in ast.parse(path.read_text('utf8')).body if isinstance(n,ast.FunctionDef) and n.name=='main'][-1]
        start = datetime.now(timezone.utc) - timedelta(minutes=1)
        rows=[item(str(i),url=f'https://example.org/{i}',_feed_ramp=i!=2,
                   pub=(start-timedelta(minutes=i)).isoformat()) for i in range(5)]
        ready=dict(status='ready',image=object(),caption='ok',attempts=[])
        prepare=Mock(side_effect=[dict(status='held',reason='duplicate',attempts=[]),ready,ready])
        send=Mock(return_value=True)
        ns=dict(log=Mock(),STATE_FILE='',load_state=lambda _:dict(posted={}),save_state=Mock(),
                prune_posted_older_than=lambda p,days:p,FEEDS=[],collect_new_sources=lambda *_:rows,
                http_get=None,PORTFOLIO_COINS=[],ECON_KEYWORDS=[],KOREAN_KEYWORDS=[],matches_keywords=lambda *_:True,
                normalize_for_duplicate=str,build_story_signature=lambda _: '',build_canonical_topic_key=lambda _: '',
                is_canonical_duplicate=lambda *_:False,is_duplicate=lambda *_:False,is_semantically_duplicate=lambda *_:False,
                INITIAL_RUN=False,POST_ENABLED=True,prepare_publication=prepare,build_message=None,openai_client=None,
                OPENAI_MODEL='mock',TELEGRAM_BOT_TOKEN='mock',TELEGRAM_CHANNEL_ID='mock',send_reviewed_photo=send,
                update_posted=Mock(),remember_context=Mock(),time=SimpleNamespace(sleep=Mock()))
        exec(compile(ast.Module(body=[main],type_ignores=[]),str(path),'exec'),ns)
        with patch.dict(os.environ,{'DOORI_X_HISTORY':'false','DOORI_X_ENABLED':'false'}):
            ns['main']()
        self.assertEqual(send.call_count,2)
        self.assertEqual(prepare.call_count,3)
        self.assertEqual(sum(c.args[0]['_feed_ramp'] for c in prepare.call_args_list),2)
        recorded=[c.args[0] for c in ns['update_posted'].call_args_list]
        self.assertEqual(len(recorded),2)
        self.assertIn('2',recorded)
        self.assertNotIn(prepare.call_args_list[0].args[0]['title'],recorded)
