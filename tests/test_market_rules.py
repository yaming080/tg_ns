"""Manual offline checks, with a fresh publication time in each test."""
from contextlib import redirect_stdout
from datetime import datetime, timezone, timedelta
from io import StringIO
import re
from unittest import TestCase
from unittest.mock import Mock, patch

import doorinews_editor as editor
import news_market_rules as rules
import news_policy_events as events
import news_quality as quality
from news_publication import prepare_publication


PLAN = ('美 공화당, 디지털자산 감독 강화 예고',
        '미국 하원 공화당은 투자자 보호를 위해 가상자산 감독 강화와 시장구조법 마련을 추진한다고 밝혔다.',
        '미국 하원 공화당이 가상자산 감독 강화와 시장구조법 마련을 추진함')
POSITION = ('美 CFTC 위원장, 예측시장 규제권 확보 총력',
            '미국 CFTC 위원장은 인터뷰에서 예측시장에 관한 독점 관할권을 주장하는 입장을 밝혔다. 시카고옵션거래소도 참여했다.',
            '미국 CFTC 위원장, 예측시장에 대한 독점적 관할권 주장')
STAY = ('Judge halts CFTC approval of single-stock perpetual futures on Coinbase',
        'A federal judge temporarily blocked the CFTC approval of single-stock perpetual futures on Coinbase. '
        'The complaint cited the stock price of a third party.',
        '미국 연방법원, 코인베이스의 개별주식 무기한 선물에 대한 CFTC 승인 효력을 잠정 정지함')


def fresh(title, body):
    stamp = datetime.now(timezone.utc).isoformat()
    return dict(title=title, url='https://example.org/policy', desc='', article_text=body,
                pub=stamp, page_published_at=stamp)


def message(item, copy):
    with patch.object(editor, '_rewrite_summary', return_value=copy), redirect_stdout(StringIO()):
        return editor.build_message(item)


class MarketRules(TestCase):
    def test_source_to_caption_and_no_old_articles(self):
        for kind, (title, body, copy) in [(rules.PLAN, PLAN), (rules.POSITION, POSITION), (rules.STAY, STAY)]:
            with self.subTest(kind=kind):
                item = fresh(title, body)
                self.assertEqual(quality.primary_policy_event(item), kind)
                self.assertFalse(editor._is_hard_blocked(item)[0])
                self.assertFalse(editor._is_hard_blocked({k:v for k,v in item.items() if k!='article_text'})[0])
                self.assertTrue(quality.policy_event_intake_reason(dict(item, _source_kind='rss_description')))
                self.assertTrue(quality.policy_event_intake_reason(fresh(title, '기관 이름만 있는 본문')))
                for stamp in ('pub', 'page_published_at'):
                    old = dict(item, **{stamp:(rules.ENABLED_AT-timedelta(seconds=5)).isoformat()})
                    self.assertTrue(quality.policy_event_intake_reason(old))
                result = message(item, copy)
                self.assertTrue(result, item.get('_preparation_reason'))
                self.assertTrue(quality.valid_caption(result))
                self.assertTrue(result.endswith(' '.join(editor.FIXED_FOOTER_TAGS)))
                bodytags = re.findall(r'#\w+', result.split('🌐')[0])
                self.assertIn(len(bodytags),range(3,7))
                tags = re.findall(r'#\w+', result.lower())
                self.assertEqual(len(tags),len(set(tags)))

    def test_perspective_and_interim_stage(self):
        for (title, body, copy), wrong in (
            (PLAN, '미국 하원 공화당 가상자산 감독 강화와 시장구조법 제정 완료'),
            (PLAN, PLAN[2].replace('공화당','민주당')),
            (POSITION, POSITION[2].replace('주장','확보함')),
            (POSITION, POSITION[2]+' 비트코인 가격 상승 전망'),
            (STAY, STAY[2].replace('코인베이스','칼시')),
            (STAY, STAY[2].replace('잠정 정지','영구 정지')),
        ):
            with self.subTest(text=wrong):
                self.assertFalse(message(fresh(title, body), wrong))

    def test_false_matches(self):
        for title in ('미국 CFTC 위원장, 예측시장 규제권 확보 가능성 예측',
                      'CFTC 위원장, 예측시장 규제권을 주장한다면 가격은?',
                      'Judge might halt stock perps at Coinbase',
                      '공화당 가상자산 감독 강화 예고', '美 민주당, 가상자산 시황 전망',
                      'Judge lifts stay on CFTC single-stock perpetual approval',
                      '전직 CFTC 위원장, 예측시장 규제 권한 주장'):
            with self.subTest(title=title):
                self.assertFalse(quality.primary_policy_event(fresh(title,'')) in rules.NOTES)
        for (title,body,_),bad_body in ((PLAN,PLAN[1].replace('공화당','민주당')),
                                         (POSITION,POSITION[1].replace('독점','공동')),
                                         (STAY,STAY[1].replace('blocked','did not block'))):
            self.assertTrue(quality.policy_event_intake_reason(fresh(title,bad_body)))
        self.assertTrue(editor._is_hard_blocked(fresh(POSITION[0],POSITION[1]+' 풋옵션 거래와 미결제약정 급증'))[0])
        self.assertTrue(editor._is_hard_blocked(dict(fresh(*PLAN[:2]),url='https://blockmedia.co.kr/a'))[0])

    def test_team_paraphrase_and_new_stage(self):
        for title,body,copy in (PLAN,STAY):
            item = fresh(title,body)
            channel = {'recent':dict(title=copy, summary=copy, ts=item['pub'])}
            self.assertTrue(events.repeated_announcement(item,{},channel,copy))
            self.assertFalse(events.repeated_announcement(dict(item,title=title+' 항소'),{},channel,copy))
        item=fresh('美 CFTC 셀리그 위원장, 예측시장 규제권 확보 총력',POSITION[1].replace('위원장','셀리그 위원장'))
        copy='마이클셀리그 위원장이 #예측시장 에 관한 #CFTC 의 독점적 규제 권한을 주장함'
        self.assertTrue(events.repeated_announcement(item,{}, {'post':dict(title=copy,ts=item['pub'])},copy))
        self.assertFalse(events.repeated_announcement(dict(item,title=item['title']+' 새 소송 제기'),{},
                                                       {'post':dict(title=copy,ts=item['pub'])},copy))

    def test_monthly_production_terms_have_distinct_tags(self):
        item=fresh('7월 산업생산 0.1% 증가…소비·투자 동반 감소', '')
        text='국가데이터처가 발표한 7월 전산업생산은 0.1% 증가함\n\n• 소매판매는 감소했고 설비투자도 줄었음'
        result=editor._inject_inline_tags(text,item)[0]
        self.assertEqual(re.findall(r'#\w+', result), ['#국가데이터처','#전산업생산','#소매판매','#설비투자'])
        self.assertNotRegex(result, r'\w#|[·•]#')

    def test_outside_asset_exits_before_event_or_image_review(self):
        self.assertTrue(editor._is_hard_blocked(fresh('Manager closes ETH, DOGE and SOL ETFs', ''))[0])
        reviewer, selector = Mock(), Mock()
        item=fresh('Example exchange posts an announcement','')
        result=prepare_publication(item,lambda story:'#SOL #거래소 공지 사항임',None,'offline',selector,reviewer)
        self.assertEqual(result['status'],'held')
        self.assertIn('SOL',result['reason'])
        reviewer.assert_not_called()
        selector.assert_not_called()
