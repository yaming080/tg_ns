from datetime import datetime, timedelta, timezone
import unittest
from unittest.mock import Mock, patch

import doorinews_editor as editor
import news_doori_x as dx
from news_images import image_candidates, select_image
from news_publication import prepare_publication
from news_quality import freshness_reason, valid_caption

MEDIA = 'https://pbs.twimg.com/media/fixture.jpg'
# Editor integration checks use the real freshness gate. Keep post IDs and
# timestamps relative to one UTC instant, including during date rollovers.
NOW = datetime.now(timezone.utc).replace(microsecond=0)
MIDNIGHT_CASE = datetime(2026, 12, 24, 2, tzinfo=timezone.utc)
TOKEN = 'fake-for-unit-test'
TEXT = 'Elon Musk announces a new payment platform\nX Money is officially here. The service supports direct transfers.'
BODY = '일론 머스크가 X Money의 출시를 알렸다고 도리도리가 전함\n\n• 직불카드와 개인 간 송금을 지원함'


def url(delta=1):
    instant = NOW - timedelta(hours=delta)
    return 'https://x.com/DooridooriX/status/' + str((int(instant.timestamp()*1000)-1288834974657)<<22)


def feed(text=TEXT, uid='123', delta=1, media=MEDIA):
    item = dict(author_id=uid, id=url(delta).split('/')[-1], text=text,
                created_at=(NOW-timedelta(hours=delta)).isoformat(), attachments={'media_keys':['m']})
    photo = dict(media_key='m', url=media)
    if media.endswith('.mp4'):
        photo = dict(media_key='m', variants=[dict(url=media)])
    return dict(data=[item,item], includes=dict(media=[photo]))


def collect(raw):
    profile = dict(user_id='123', activated_at=(NOW-timedelta(hours=48)).isoformat())
    return dx.collect(TOKEN, {'doori_x':profile}, Mock(), fetch=lambda *a:raw, now=NOW)


class DooriTests(unittest.TestCase):
    def test_excluded_publishers_before_link_stripping_and_on_quotes(self):
        raw = feed()
        item = raw['data'][0]
        item['entities'] = {'urls':[{'expanded_url':'https://www.blockmedia.co.kr/archives/1'}]}
        self.assertEqual(collect(raw), [])
        item.pop('entities')
        item['referenced_tweets'] = [{'type':'quoted','id':'1234'}]
        quoted = {'id':'1234', 'text':TEXT, 'note_tweet':{'text':TEXT, 'entities':{
            'urls':[{'unwound_url':'https://decenter.kr/news/2'}]}}}
        raw['includes']['tweets'] = [quoted]
        self.assertEqual(collect(raw), [])
        quoted.pop('note_tweet')
        self.assertEqual(len(collect(raw)), 1)

    def test_no_setup_no_requests_no_old_posts(self):
        fetch = Mock(return_value={'data':dict(id='123',username='DooridooriX',protected=False)})
        state = {}
        self.assertEqual(dx.collect('',state,Mock(),fetch=fetch), [])
        fetch.assert_not_called()
        self.assertEqual(dx.collect(TOKEN,state,Mock(),fetch=fetch,now=NOW), [])
        self.assertEqual(state,{'doori_x':dict(user_id='123', activated_at=NOW.isoformat())})
        self.assertEqual(fetch.call_args.args[0],'users/by/username/DooridooriX')
        fetch.return_value = feed()
        self.assertEqual(dx.collect(TOKEN,state,Mock(),fetch=fetch,now=NOW+timedelta(hours=1)), [])
        self.assertEqual(fetch.call_args.args[0],'users/123/tweets')
        self.assertEqual(len(collect(feed())),1)
        self.assertEqual(collect(feed(delta=7)), [])

    @patch(__name__ + '.NOW', MIDNIGHT_CASE)
    def test_cursor_tracks_newest_even_when_filtered_and_not_quote(self):
        state={'doori_x':dict(user_id='123',activated_at=(NOW-timedelta(days=1)).isoformat())}
        save=Mock()
        # Cross UTC midnight during the next poll. The highest ID is a promo.
        first=NOW-timedelta(hours=2,minutes=30)
        batch=feed(delta=3)
        batch['data']=[batch['data'][0],feed('join us for a giveaway '+TEXT,delta=2.75)['data'][0],
                       feed(uid='456',delta=2.6)['data'][0]]
        batch['includes']['tweets']=[dict(id='9999999999999999999',text=TEXT)]
        fetch=Mock(return_value=batch)
        self.assertEqual(len(dx.collect(TOKEN,state,save,fetch=fetch,now=first)),1)
        self.assertIn('start_time',fetch.call_args.args[1])
        self.assertEqual(state['doori_x']['since_id'],url(2.75).split('/')[-1])
        self.assertEqual(save.call_args.args[0],state)
        self.assertNotIn(TEXT,str(state))
        fetch.return_value={'meta':{'result_count':0}}
        self.assertEqual(dx.collect(TOKEN,state,save,fetch=fetch,now=NOW),[])
        self.assertNotIn('start_time',fetch.call_args.args[1])
        self.assertEqual(fetch.call_args.args[1]['since_id'],url(2.75).split('/')[-1])
        save.assert_called_once()
        fetch.return_value=batch
        self.assertEqual(dx.collect(TOKEN,state,save,fetch=fetch,now=NOW),[])
        fetch.return_value=feed()
        self.assertEqual(len(dx.collect(TOKEN,state,save,fetch=fetch,now=NOW)),1)
        self.assertEqual(state['doori_x']['since_id'],url().split('/')[-1])

    @patch(__name__ + '.NOW', MIDNIGHT_CASE)
    def test_outage_bound_and_pagination(self):
        state={'doori_x':dict(user_id='123',activated_at=(NOW-timedelta(days=1)).isoformat(),
                              since_id=url(12).split('/')[-1],since_at=(NOW-timedelta(hours=12)).isoformat())}
        save=Mock()
        fetch=Mock(side_effect=[{'meta':{'result_count':0}},dict(feed(),meta={'next_token':'next'}),feed(delta=2)])
        self.assertEqual(dx.collect(TOKEN,state,save,fetch=fetch,now=NOW),[])
        found=dx.collect(TOKEN,state,save,fetch=fetch,now=NOW)
        self.assertEqual(fetch.call_args.args[1]['start_time'],'2026-12-23T20:00:00Z')
        self.assertNotIn('since_id',fetch.call_args.args[1])
        self.assertEqual(fetch.call_args.args[1]['pagination_token'],'next')
        self.assertEqual([t['url'] for t in found],[url(),url(2)])
        save.assert_called_once()
        self.assertEqual(state['doori_x']['since_id'],url().split('/')[-1])

    def test_failed_page_or_failed_save_cannot_skip_new_posts(self):
        profile=dict(user_id='123',activated_at=(NOW-timedelta(days=1)).isoformat(),
                     since_id=url(3).split('/')[-1],since_at=(NOW-timedelta(hours=3)).isoformat())
        state={'doori_x':profile.copy()}
        for second in [TimeoutError(),{'errors':[{'type':'partial'}]},{}]:
            save=Mock()
            fetch=Mock(side_effect=[dict(feed(),meta={'next_token':'next'}),second])
            self.assertEqual(dx.collect(TOKEN,state,save,Mock(),fetch=fetch,now=NOW),[])
            save.assert_not_called()
            self.assertEqual(state['doori_x'],profile)
        self.assertEqual(dx.collect(TOKEN,state,Mock(side_effect=OSError()),Mock(),fetch=Mock(return_value=feed()),now=NOW),[])
        self.assertEqual(state['doori_x'],profile)

    def test_defer_without_public_text_or_repeat_api_request(self):
        state={'doori_x':dict(user_id='123')}
        story=collect(feed())[0]
        story['_channel_history']={'private':'unrelated'}
        dx.save_deferred(TOKEN,state,[story],Mock())
        self.assertNotIn(TEXT,str(state))
        self.assertNotIn(TOKEN,str(state))
        restored=dx.deferred(TOKEN,state,now=NOW)
        self.assertNotIn('_channel_history',restored[0])
        self.assertEqual(restored[0]['desc'],TEXT)
        self.assertEqual(dx.deferred('changed',state,Mock(),now=NOW),[])
        self.assertEqual(dx.deferred(TOKEN,state,now=NOW+timedelta(hours=5)),[])
        dx.save_deferred(TOKEN,state,[],Mock())
        self.assertNotIn('deferred',state['doori_x'])

    def test_first_hour_starts_at_activation_not_previous_posts(self):
        profile = {'data':dict(id='123',username='DooridooriX',protected=False)}
        start = NOW - timedelta(minutes=35)
        raw = feed(delta=.25)
        raw['data'].append(feed(delta=2)['data'][0])
        state = {}
        fetch = Mock(side_effect=[profile,raw])
        found = dx.collect(TOKEN,state,Mock(),Mock(),fetch=fetch,now=NOW,start_at=start.isoformat())
        self.assertEqual([s['url'] for s in found],[url(.25)])
        self.assertEqual(fetch.call_args.args[1]['start_time'],start.strftime('%Y-%m-%dT%H:%M:%SZ'))
        self.assertEqual(state['doori_x']['activated_at'],start.isoformat())
        for delta in (-8,1):
            fetch = Mock(return_value=profile)
            self.assertEqual(dx.collect(TOKEN,{},Mock(),Mock(),fetch=fetch,now=NOW,
                                        start_at=(NOW+timedelta(hours=delta)).isoformat()),[])
            fetch.assert_called_once()

    def quote_fixture(self):
        qid = url(2).split('/')[-1]
        raw = feed()
        row = raw['data'][0]
        row.pop('attachments')
        row['referenced_tweets'] = [dict(id=qid, type='quoted')]
        q = dict(id=qid, text='Original announcement', attachments={'media_keys':['source']})
        raw['includes'] = dict(tweets=[q])
        response = dict(data=q, includes=dict(media=[dict(media_key='source',url=MEDIA)]))
        return collect(raw)[0], response

    def test_quote_media_once_only_after_event_check(self):
        import os
        story,response = self.quote_fixture()
        self.assertEqual(story['_x_images'],[])
        with patch.dict(os.environ, DOORI_X_ENABLED='true', X_BEARER_TOKEN=TOKEN), \
             patch.object(dx,'api_get',return_value=response) as lookup, \
             patch.object(editor,'_rewrite_summary',return_value=BODY):
            review = Mock(return_value={'status':'duplicate'})
            held=prepare_publication(story,editor.build_message,None,None,event_review=review)
            review.assert_called_once()
            self.assertEqual(held['status'],'held')
            lookup.assert_not_called()
            download=Mock(return_value=b'bad')
            self.assertIsNone(select_image(story,'demo',None,None,fetch=download)[0])
            download.assert_called_once_with(MEDIA)
            self.assertEqual(story['_x_images'],[MEDIA])
            dx.resolve_quote_media(story,TOKEN)
            lookup.assert_called_once()
            self.assertEqual(lookup.call_args.args[0],'tweets/'+response['data']['id'])

    def test_quote_fallback_cannot_replace_an_image_or_cross_posts(self):
        story,raw = self.quote_fixture()
        fetch=Mock(return_value=raw)
        dx.resolve_quote_media(collect(feed())[0],TOKEN,fetch=fetch)
        dx.resolve_quote_media(story,'',fetch=fetch)
        fetch.assert_not_called()
        for changes in [dict(id='456'),dict(possibly_sensitive=True),
                        dict(attachments={'media_keys':['unrelated']})]:
            story,raw=self.quote_fixture()
            raw['data'].update(changes)
            dx.resolve_quote_media(story,TOKEN,fetch=Mock(return_value=raw))
            self.assertEqual(story['_x_images'],[])
        story,raw=self.quote_fixture()
        raw['includes']['media'][0]['url']='https://cdn.example.org/logo.png'
        dx.resolve_quote_media(story,TOKEN,fetch=Mock(return_value=raw))
        self.assertEqual(story['_x_images'],[])

    def test_deferred_quote_video_and_safe_failure(self):
        import os
        story,raw = self.quote_fixture()
        state={'doori_x':dict(user_id='123')}
        dx.save_deferred(TOKEN,state,[story],Mock())
        resumed=dx.deferred(TOKEN,state,now=NOW)[0]
        film='https://video.twimg.com/f/clip.mp4'
        raw['includes']['media']=[dict(media_key='source',variants=[{'url':film}])]
        dx.resolve_quote_media(resumed,TOKEN,fetch=Mock(return_value=raw))
        self.assertEqual(resumed['_x_video'],film)
        with patch.dict(os.environ, DOORI_X_ENABLED='true', X_BEARER_TOKEN=TOKEN), \
             patch.object(dx,'api_get',side_effect=TimeoutError(TOKEN)):
            picture,attempts=select_image(story,'demo',None,None,fetch=Mock(side_effect=AssertionError))
            self.assertIsNone(picture)
            self.assertNotIn(TOKEN,str(attempts))
            self.assertIn('TimeoutError',str(attempts))

    def test_fail_closed_and_no_token_logged(self):
        log=Mock()
        for fetch in [Mock(side_effect=ValueError(TOKEN)),
                      Mock(return_value={'data':dict(id='1',username='Other')}),
                      Mock(return_value={'data':dict(id='2',username='DooridooriX',protected=True)})]:
            state={}
            self.assertEqual(dx.collect(TOKEN,state,Mock(),log,fetch=fetch,now=NOW),[])
            self.assertEqual(state,{})
        self.assertNotIn(TOKEN,str(log.call_args_list))

    def test_quote_long_post_and_edited_post(self):
        raw=feed('Short…')
        row=raw['data'][0]
        row.update(note_tweet={'text':TEXT}, referenced_tweets=[dict(type='quoted',id='9')],
                   edit_history_tweet_ids=[url(2).split('/')[-1],row['id']])
        self.assertEqual(collect(raw),[])
        raw['includes']['tweets']=[dict(id='9',text='Original text')]
        story=collect(raw)[0]
        self.assertIn('Original text',story['article_text'])
        self.assertIn(TEXT,story['article_text'])
        self.assertTrue(dx.already_linked(story,{}, {'key':dict(url=url(2))}))
        row['referenced_tweets'][0]['type']='retweeted'
        self.assertEqual(collect(raw),[])

    def test_only_complete_originals_with_media(self):
        for raw in (feed(TEXT+'…'),feed('RT @example: '+TEXT),feed(TEXT+' Show more'),
                    feed(uid='456'),
                    feed(media='https://pbs.twimg.com/profile_images/icon.jpg'),
                    feed(media=''),feed('join us for a year-end event '+TEXT)):
            self.assertEqual(collect(raw), [])

    def test_editor_freshness_boundary(self):
        story = collect(feed())[0]
        published = datetime.fromisoformat(story['pub'])
        self.assertEqual(published, NOW - timedelta(hours=1))
        boundary = published + timedelta(hours=72)
        self.assertEqual(freshness_reason(story, now=boundary), '')
        self.assertIn('오래된 발행 기사', freshness_reason(story, now=boundary + timedelta(microseconds=1)))

    def test_caption_format_and_gate(self):
        story = collect(feed())[0]
        self.assertTrue(editor.matches_keywords(story, [], [], []))
        with patch.object(editor, '_rewrite_summary',return_value=BODY):
            caption = editor.build_message(story)
            self.assertTrue(valid_caption(caption))
            self.assertIn('도리도리 X 팔로우하기',caption)
            self.assertIn('자세한 내용은 👇',caption)
            self.assertIn('#X머니',caption)
            self.assertIn(url(),caption)
            self.assertEqual(caption.splitlines()[-1],'#BTC #비트코인 #dooridoori #도리도리 #doorinati #도리나티')
            self.assertNotIn('>출처',caption)
            selector=Mock()
            result=prepare_publication(story,editor.build_message,None,None,selector=selector,
                                       event_review=lambda _:dict(status='duplicate',reason='기존 뉴스'))
            self.assertEqual(result['status'],'held')
            self.assertIn('duplicate', result['reason'])
            selector.assert_not_called()

    def test_same_post_on_different_link_and_history(self):
        story=collect(feed())[0]
        relink=url().replace('x.com','twitter.com')+'?s=20'
        page=f'<div data-post="Doorinews/1"><div class="tgme_widget_message_text">새 글<br>뉴스<br>🌐 <a href="{relink}">도리도리 X 팔로우하기</a></div><time datetime="2026-12-20T10:10:00+00:00"></time></div>'
        history=dx.channel_history(fetch=lambda *a:page.encode(),now=NOW)
        self.assertTrue(dx.already_linked(story,{},history))
        self.assertTrue(dx.already_linked(story,{'1':dict(url=url()[8:].lower())},{}))
        posts={'2':dict(url='example.com/test',title='latest')}
        combined=dx.merge_history(posts,history)
        self.assertEqual(len(combined),2)
        self.assertEqual(len(posts),1)
        self.assertEqual(combined['channel/1']['summary'],'새 글\n뉴스')
        with self.assertRaises(ValueError):
            dx.channel_history(fetch=lambda *a:b'<html/>')

    def test_no_generic_page_image_or_bad_video(self):
        story=collect(feed())[0]
        self.assertEqual(image_candidates(story,Mock(side_effect=AssertionError)),[MEDIA])
        self.assertIsNone(select_image(story,'demo',None,None,fetch=lambda url:b'bad')[0])
        film=collect(feed(media='https://video.twimg.com/f/demo.mp4'))[0]
        with patch('news_images.video_stills',return_value=[]):
            self.assertIsNone(select_image(film,'demo',None,None)[0])


class TeamTags(unittest.TestCase):
    def test_delivery_is_not_country(self):
        body,sp=editor._inject_inline_tags('코인베이스가 미국 파생상품 플랫폼에서 무기한 선물 57종 거래를 시작함. 실제 주식 인도 없이 현금으로 정산함',{})
        self.assertNotIn('#인도',body)
        self.assertNotIn('#India',editor._build_footer_tags({},sp))
        for term in ['#파생상품','#선물','#코인베이스']:
            self.assertIn(term,body)
        body,_=editor._inject_inline_tags('실물 인도 없이 인도 정부의 허가를 받음',{})
        self.assertIn('실물 인도 없이 #인도',body)
        self.assertNotIn('#선물',editor._inject_inline_tags('고객에게 선물 증정',{})[0])

    def test_product_and_body_only_names(self):
        body,_=editor._inject_inline_tags('미국 통화감독청(OCC)이 코인베이스원 신용카드와 ADA 결제를 소개함',{})
        for term in ['#통화감독청','#코인베이스원','#신용카드','#ADA']:
            self.assertIn(term,body)
        self.assertEqual(editor.fix_hashtag_particles('#마라#미국'), '#마라 #미국')
        body,_=editor._inject_inline_tags('#비트코인 및 카카오페이·코인베이스의 원화 스테이블코인',{})
        self.assertNotIn('#비트코인',body)
        self.assertIn('#카카오페이 · #코인베이스 의',body)
