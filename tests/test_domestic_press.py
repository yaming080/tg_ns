"""Domestic banking and outlet integration, no live requests or sends."""
from contextlib import redirect_stdout
from datetime import datetime, timedelta
from io import StringIO
from unittest import TestCase
from unittest.mock import Mock, patch
from urllib.parse import urlsplit

import doorinews_editor as ed
import news_domestic_press as press
import news_doori_x as channel
import news_event_review as review
import news_korea_economy as korea
import news_sources as feeds
from news_source_cleanup import extract_article_text

SAMPLE = datetime.now(press.KST) - timedelta(minutes=1)
NOW = datetime(2026, 12, 27, 0, 10, tzinfo=press.KST)
RATE = '한은, 기준금리 2.50% 동결'
BODY = '한국은행 금융통화위원회는 기준금리를 연 2.50%로 동결했다. ' * 8
KBS_URL = 'https://news.kbs.co.kr/news/view.do?ncd=123'
TV_URL = 'https://news.tvchosun.com/site/data/html_dir/2026/12/26/2026122690001.html'
EPOCH_URL = 'https://www.epochtimes.kr/2026/12/781123.html'


def story(title, **extra):
    return dict(dict(title=title, url='https://www.newsis.com/view/NISX20261226_123', pub=SAMPLE.isoformat()), **extra)


class ArticleIdentity(TestCase):
    def test_kbs_identity_keeps_the_article_number_across_channel_and_bot(self):
        key = 'news.kbs.co.kr/news/view.do?ncd=123'
        published = {'url': key, 'title': RATE, 'ts': SAMPLE.isoformat()}
        history = {'previous': published}
        for url in (KBS_URL, key, KBS_URL + '&utm_source=news#top',
                    'http://news.kbs.co.kr/news/mobile/view/view.do?ref=home&ncd=123',
                    'https://news.kbs.co.kr/news/pc/view/view.do?ncd=123&track=1'):
            with self.subTest(url=url):
                candidate = story(RATE, url=url)
                self.assertEqual(review.url_key(url), key)
                self.assertTrue(channel.already_linked(candidate, history, {}))
                self.assertTrue(channel.already_linked(candidate, {}, history))
                self.assertEqual(review.review_event(candidate, BODY, history, None)['status'], 'duplicate')
        other = story('일본은행, 정책금리 인상', url=KBS_URL.replace('123', '456'))
        self.assertFalse(channel.already_linked(other, history, history))
        self.assertFalse(channel.already_linked(other, {'old': dict(published, url=key.split('?')[0])}, {}))
        self.assertTrue(channel.channel_changed(other, history, {}, {'team': other}))
        records = review.history_records({**history, 'another': other})
        self.assertEqual(len({r['id'] for r in records if 'news.kbs.co.kr/' in r['url']}), 2)

    def test_invalid_or_tracking_parameters_do_not_become_kbs_article_ids(self):
        base = 'news.kbs.co.kr/news/view.do'
        for suffix in ('?source=123', '?ncd=abc', '?ncd=123&ncd=456'):
            self.assertEqual(review.url_key(base + suffix), base)
        self.assertEqual(review.url_key('https://example.org/news/view.do?ncd=123'), 'example.org/news/view.do')
        self.assertEqual(review.url_key('https://bloomingbit.io/feed/news/42?utm_campaign=test'),
                         'bloomingbit.io/feed/news/42')


class Banking(TestCase):
    def test_bank_scope_and_confirmed_actions(self):
        for title in ('은행연합회, 11월 코픽스 2.62%로 공시', '금감원, 국내은행 연체율 0.5% 발표',
                      '한국은행, 11월 가계대출 4조원 증가', '한국은행, 예금은행 대출금리 4.3% 발표',
                      '정부, 서민금융 지원 확대', '금융위, 예금자보호 한도 1억원으로 상향',
                      '금융위원회, 은행권 중도상환수수료 개편안 시행', '정부, 정책금융 공급 30조원 확대'):
            with self.subTest(title=title), redirect_stdout(StringIO()):
                self.assertTrue(ed.matches_keywords(story(title), [], [], []))
                self.assertFalse(ed._is_hard_blocked(story(title, article_text=title))[0])
                self.assertIn(korea.scope(title), (korea.BANK_DATA, korea.BANK_RULE))
                for extra in ({'url':'https://blockmedia.co.kr/a'}, {'pub':korea.BANK_ENABLED_AT.isoformat()},
                              {'article_text':'한은은 행사 안내문을 발표했다.'},
                              {'article_text':title, '_source_kind':'rss_description'}):
                    self.assertTrue(ed._is_hard_blocked(story(title, **extra))[0], extra)

    def test_exclusions_in_editor_and_feed(self):
        for title in ('11월 울산 취업자 8천 명↑…고용률 0.6%p↑', '국내 10대 뉴스, 한국 수출 1조 달러',
                      '한국수출입은행, 반도체 1조원 지원', '은행주 강세에 주가 급등',
                      '신한은행, 대출금리 최대 1%p 인하', '신한은행, 예금금리 최고 연 4.3% 특판',
                      '한국은행 기준금리 동결에 은행주 강세', '한은 총재 “기준금리 인하 여력 있다”',
                      '한은, 기준금리 동결로 환율 반등', '한은 기준금리 동결에도 채권 금리 급등',
                      '한은, 기준금리 인하 시사', '한국은행, 기준금리 인하론 부상',
                      '정부, 법인세율 인하 검토', '정부, 내년 금리 예측', '금융위, 가계대출 규제 완화 검토 중',
                      '시중은행 주담대 금리 상단 7% 돌파', '코스피 1% 상승 마감'):
            with self.subTest(title=title), redirect_stdout(StringIO()):
                self.assertFalse(korea.scope(title))
                self.assertFalse(ed.matches_keywords(story(title), [], [], []))

    def test_duplicate_across_sources_and_channel(self):
        history={'recent':dict(title='#금통위, #기준금리 연 2.5%로 유지',ts=SAMPLE.isoformat(),url=TV_URL)}
        row=story(RATE,_channel_history=history)
        with patch.object(ed,'_call_openai',side_effect=AssertionError('duplicate requested paid review')):
            self.assertEqual(ed.review_article_event(row,'caption',{})['status'],'duplicate')
        for other in ('한국은행, 지급준비율 동결', '금통위, 기준금리 인상', '한은 기준금리 동결 가능성'):
            self.assertFalse(korea.repeated_decision(story(other), history))
        self.assertFalse(korea.repeated_decision(story(RATE,pub=(SAMPLE+timedelta(days=30)).isoformat()),history))

    def test_body_and_footer(self):
        row=story('은행연합회, 11월 코픽스 2.62%로 공시',article_text='은행연합회는 11월 코픽스를 2.62%로 공시했다.')
        with patch.object(ed,'_rewrite_summary',return_value='은행연합회가 11월 코픽스를 2.62%로 공시함'):
            cap=ed.build_message(row)
        self.assertIn('#은행연합회',cap)
        self.assertIn('#코픽스',cap)
        self.assertEqual(cap.count('#비트코인'),1)


class DomesticPress(TestCase):
    def test_active_sources_only(self):
        hosts = {urlsplit(url).hostname for _,url in feeds.NEW_FEEDS}
        self.assertTrue(press.HOSTS <= hosts)
        self.assertTrue({'www.newsis.com','decrypt.co','bitcoinmagazine.com'} <= hosts)
        self.assertFalse({'news.sbs.co.kr','imnews.imbc.com','www.whytimes.kr','cryptoslate.com'} & hosts)

    def test_midnight_and_original_published_date(self):
        def fetch(url):
            if url.endswith('20261227.xml'):
                raise TimeoutError
            self.assertTrue(url.endswith('20261226.xml'))
            return f"""<urlset xmlns="urn:a" xmlns:news="urn:b"><url><loc>{KBS_URL}</loc>
                <lastmod>{NOW.isoformat()}</lastmod><news:news>
                <news:title>{RATE}</news:title>
                <news:publication_date>2026-12-26T23:50:00+09:00</news:publication_date>
                </news:news></url></urlset>"""
        rows=press.kbs_articles(fetch,NOW)
        self.assertEqual(rows[0]['pub'],'2026-12-26T23:50:00+09:00')
        self.assertEqual(press.local_date('2026-12-26 23:50:00',''),rows[0]['pub'])
        self.assertEqual(press.local_date('', '<em class="input-date">입력 2026.12.26 (23:50)</em>'),rows[0]['pub'])

    def test_only_new_domestic_economy_and_confirmed_dates(self):
        def load(u):
            return f'<rss><channel><item><link>{TV_URL}</link><title>다른 기사</title><pubDate>{NOW.isoformat()}</pubDate></item></channel></rss>'
        state = {}
        with patch.object(feeds,'NEW_FEEDS',[('TV',press.TV)]):
            self.assertEqual(feeds.collect_new_sources(state,load,Mock(),Mock(),NOW),[])
        self.assertEqual(state['source_baselines'][press.TV]['baseline_urls'],[])
        for u,link in ((press.KBS,KBS_URL),(press.TV,TV_URL),(press.EPOCH,EPOCH_URL)):
            state={'source_baselines':{u:dict(activated_at=NOW.isoformat(),baseline_urls=[])}}
            pub=(NOW+timedelta(minutes=2)).isoformat()
            stories=[story(RATE,url=link,pub=pub),story('비트코인 급등',url=link.replace('1','4'),pub=pub),
                     story('미국 기준금리 인하',url=link.replace('1','7'),pub=pub),
                     story(RATE,url='https://blockmedia.co.kr/1',pub=pub)]
            trusted=press.trusted_rows(stories,urlsplit(u).hostname,feeds.timestamp)
            self.assertEqual(len(trusted),3)
            now=NOW+timedelta(hours=1)
            rows=feeds.rollout_candidates(feeds.after_baseline(state,u,trusted,now),u,state,now)
            self.assertEqual([r['url'] for r in rows],[link])
            row=rows[0]
            self.assertTrue(row['_feed_ramp'])
            self.assertFalse(feeds.new_source_reason(dict(row,article_text=BODY,page_published_at=pub)))
            for date in ('',NOW.isoformat(),'invalid'):
                self.assertTrue(feeds.new_source_reason(dict(row,article_text=BODY,page_published_at=date)))
            self.assertFalse(feeds.rollout_candidates([row],u,state,NOW+timedelta(hours=3)))

    def test_only_matching_body_and_id(self):
        for url, container in ((KBS_URL,'id="cont_newstext"'), (TV_URL,'class="text-box"'), (EPOCH_URL,'class="content"')):
            og=url.replace('/news/view.do','/news/pc/view/view.do')
            html=f'<meta property="og:title" content="{RATE}"><meta property="og:url" content="{og}"><div {container}>{BODY}<script>junk</script></div><p>other item</p>'
            self.assertEqual(extract_article_text(html,url,RATE),BODY.strip())
            self.assertEqual(extract_article_text(html,url,'unrelated'),'')
            self.assertEqual(extract_article_text(html.replace(og,og.replace('1','5')),url,RATE),'')
            self.assertEqual(extract_article_text(html+html,url,RATE),'')
