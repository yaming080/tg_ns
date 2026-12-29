"""Offline editorial regression cases, with relative timestamps and no live posting."""
from datetime import datetime, timedelta, timezone
from unittest import TestCase
from unittest.mock import patch

import doorinews_editor as ed
import news_images as pictures
import news_official_updates as up
import news_policy_events as events
import news_quality as quality
import news_sources as feeds
from news_telegram import delivery_keys


def sample(title, text='', **kwargs):
    now = datetime.now(timezone.utc)
    return dict(title=title, url='https://example.org/article', desc='', article_text=text,
                pub=now.isoformat(), page_published_at=now.isoformat(), **kwargs)


# Names, amounts, dates and places intentionally differ from the channel examples.
CASES = {
    up.RESERVE: (
        '브라질, 자국에서 채굴한 비트코인 일부를 국가 준비자산으로 편입',
        '브라질 정부는 채굴한 비트코인의 일부를 국가 준비자산으로 비축한다고 발표했다.',
        '브라질 정부가 자국에서 채굴한 비트코인 일부를 국가 준비자산으로 편입하기로 함'),
    up.SUPPLY: (
        'Circle adds $2.1 billion in stablecoin supply this year',
        'Data from the issuer shows Circle added $2.1 billion in new USDC supply this year.',
        '서클의 스테이블코인 USDC 공급량이 올해 21억 달러 증가했다고 발행사가 발표함'),
    up.FUNDS: (
        'Stellar beats Ethereum by $1 billion in annual tokenized fund growth',
        'Annual data shows Stellar added $3 billion in tokenized funds and Ethereum added $2 billion.',
        '토큰화 펀드의 연간 증가액은 스텔라 30억 달러, 이더리움 20억 달러로 집계됨'),
    up.TIES: (
        '러시아, 영국과 외교 관계 단절',
        '러시아 외교부는 오늘 영국과 외교 관계를 단절했다고 발표했다.',
        '러시아가 영국과 외교관계를 단절했다고 발표함'),
    up.REQUEST: (
        '트럼프, 연준에 금리 인하 촉구',
        '미국 대통령 트럼프는 이날 연설에서 연방준비제도에 금리 인하를 요구했다.',
        '트럼프 대통령이 연준에 금리 인하를 촉구함'),
    up.SHARING: (
        '금융위원회, 금융권 위협정보 공유 플랫폼 가동',
        '금융위원회가 은행 간 위협정보 공유 플랫폼의 시범 운영을 발표했다.',
        '금융위원회가 은행 간 위협정보 공유 플랫폼 시범 운영을 시작함'),
    up.DEFENCE: (
        '국가안보실, 금융 핵심 시스템 보안 점검',
        '정부가 금융·통신 핵심 시스템 보안 점검을 완료했다고 발표했다.',
        '정부가 금융 및 통신 핵심 시스템 보안 점검을 완료함'),
    up.CREDIT: (
        '대통령, 중소기업 대출 차등화 검토 지시',
        '대통령은 금융위원회에 중소기업 대출 기준의 차등화를 검토하라고 지시했다.',
        '대통령이 중소기업 대출 차등화 검토를 지시함'),
}


class OfficialUpdates(TestCase):
    def test_mining_policy_is_not_a_market_metric(self):
        title = 'Brazil launches Bitcoin mining program to replenish national crypto reserve'
        text = ('Brazil launched a strategic mining program to allocate a portion of mined Bitcoin '
                'to its national reserve. The bank also disclosed its foreign exchange holdings.')
        sample_en = sample(title, text)
        self.assertEqual(ed._is_hard_blocked(sample_en), (False, ''))
        self.assertTrue(ed._is_hard_blocked(dict(sample_en, article_text=text.replace('foreign ', '')))[0])
        self.assertTrue(ed._is_hard_blocked(dict(sample_en, article_text=(
            'Brazil launched a private mining program to allocate a portion of mined Bitcoin to its national reserve.')))[0])
        ko = sample(*CASES[up.RESERVE][:2])
        ko['url'] += '/ko'
        self.assertTrue(delivery_keys(sample_en) & delivery_keys(ko))
        self.assertTrue(events.repeated_announcement(sample_en, {}, {'m': dict(
            title='#브라질 정부가 채굴한 비트코인 일부를 국가 #준비자산 으로 편입하기로 함', ts=ko['pub'])}))
        self.assertFalse(events.repeated_announcement(sample_en, {}, {'m': dict(
            title=ko['title'].replace('브라질', '러시아'), ts=ko['pub'])}))
        self.assertFalse(up.announcement(ko['title'] + ' 완료'))
        before = (up.RESERVE_ENABLED_AT - timedelta(seconds=2)).isoformat()
        self.assertTrue(ed._is_hard_blocked(dict(sample_en, page_published_at=before))[0])

    def test_national_reserve_requires_linked_action(self):
        title, text, copy = CASES[up.RESERVE]
        for bad in ('브라질의 채굴 전기 요금 인하', '미국 정부가 비트코인 일부를 국가 준비자산으로 편입',
                    '브라질 정부가 채굴한 비트코인을 공개했다. 국가 준비자산 일부를 편입한다고 발표했다.',
                    text.replace('브라질', '미국'), text.replace('비축한다고', '비축하지 않는다고')):
            self.assertTrue(up.evidence_reason(up.RESERVE, title, bad), bad)
        for bad in (title + ' 검토', title + ' 예정', title + ' 철회', 'Kazakhstan raises electricity fees for Bitcoin mining',
                    '브라질, 비트코인 채굴 업체의 국가 준비자산 편입 제안', '브라질, 비트코인 준비금 평가액 급등'):
            self.assertNotEqual(up.scope(bad), up.RESERVE, bad)
        for bad in (copy.replace('일부', '전량'), copy.replace('브라질', '미국'), copy + ' 후 100 BTC 매수'):
            self.assertTrue(up.caption_reason(up.RESERVE, title, text, bad))

    def test_admission_requires_source_and_retains_body_tags(self):
        for kind, (title, body, copy) in CASES.items():
            with self.subTest(kind=kind):
                s = sample(title, body)
                self.assertTrue(feeds._press_candidate(title))
                self.assertEqual(quality.primary_policy_event(s), kind)
                self.assertEqual(ed._is_hard_blocked(s), (False, ''))
                self.assertTrue(ed.matches_keywords(s, [], [], []))
                self.assertTrue(ed._is_hard_blocked(dict(s, article_text='기타 기관 보고서'))[0])
                self.assertTrue(ed._is_hard_blocked(dict(s, _source_kind='rss_description'))[0])
                self.assertTrue(ed._is_hard_blocked(dict(s, url='https://www.blockmedia.co.kr/news'))[0])
                self.assertTrue(ed._is_hard_blocked(dict(s, article_text=body + ' 출처 디센터'))[0])
                self.assertIn(up.NOTES[kind], ed._scope_guidance(title))
                with patch.object(ed, '_rewrite_summary', return_value=copy):
                    msg = ed.build_message(s)
                self.assertTrue(msg, s.get('_preparation_reason'))
                main = msg.partition('🌐')[0]
                self.assertGreaterEqual(main.count('#'), 1)
                self.assertNotRegex(main, r'#(?:BTC|비트코인)\b')
                self.assertTrue(msg.endswith('#BTC #비트코인 #dooridoori #도리도리 #doorinati #도리나티'))
                self.assertTrue(quality.valid_caption(msg))
                self.assertTrue(delivery_keys(s))

    def test_pre_activation_dates_are_never_released(self):
        before = (up.ENABLED_AT - timedelta(minutes=4)).isoformat()
        for title, body, _ in CASES.values():
            s = sample(title, body)
            for key in ('pub', 'page_published_at'):
                self.assertTrue(ed._is_hard_blocked(dict(s, **{key: before}))[0], title)

    def test_measured_output_is_not_trading_or_forecasting(self):
        for t in ('USDC stablecoin price hits $2 billion in trading volume this year',
                  'Altcoin adds $2 billion in stablecoin supply in 2027',
                  'Ripple may add $1 billion in stablecoin supply this year',
                  'Stellar tokenized fund growth forecast at $1 billion this year',
                  '연준의 금리 인하 확률 80% 전망', '미국 대통령 금리 인하 가능성 시사',
                  '쿠바, 미국과 단교 예고', '쿠바 대통령의 미국 공습 규탄',
                  'Russia threatens to sever diplomatic ties with UK',
                  '해킹 피해 계속, 피해자 추가 발생', '금융권 해킹 피해 규모 공개',
                  '청와대, 핵심 시스템 보안 설명회', '주택담보대출 한도 개별 상담'):
            self.assertFalse(up.scope(t), t)
        self.assertTrue(quality.quantity_followup_reason({'title': '거래소 해킹 피해 계속'}))
        self.assertFalse(quality.quantity_followup_reason(
            {'title': CASES[up.CREDIT][0], 'desc': '중소기업 피해가 지속됐다'}))

    def test_actor_amount_direction_and_stage_are_binding(self):
        for kind, wrong in (
                (up.SUPPLY, '서클의 USDC 공급량이 올해 32억 달러 증가함'),
                (up.FUNDS, '토큰화 펀드가 올해 스텔라에서 30억 달러 증가함'),
                (up.SHARING, '금융위원회가 은행 위협정보 공유 플랫폼 운영을 시작함'),
                (up.REQUEST, '연준이 기준금리 인하를 확정함'),
                (up.REQUEST, '트럼프 대통령이 연준에 금리 인상을 요구함'),
                (up.TIES, '러시아가 영국과 외교 관계를 복원함'),
                (up.CREDIT, '정부가 중소기업 대출제도 개편안을 확정함')):
            title, body, _ = CASES[kind]
            self.assertTrue(up.caption_reason(kind, title, body, wrong), wrong)
        self.assertTrue(up.evidence_reason(up.SUPPLY, CASES[up.SUPPLY][0], 'Circle announced a payment partnership.'))
        self.assertTrue(up.evidence_reason(up.REQUEST, CASES[up.REQUEST][0],
                                           '전문가들은 연준의 금리 인하 가능성을 전망했다.'))

    def test_fund_values_period_and_direction_are_not_interchangeable(self):
        title, body, copy = CASES[up.FUNDS]
        swapped = copy.replace('30억', 'X억').replace('20억', '30억').replace('X억', '20억')
        self.assertTrue(up.caption_reason(up.FUNDS, title, body, swapped))
        self.assertTrue(up.caption_reason(up.FUNDS, title, body, copy.replace('증가', '감소')))
        self.assertTrue(up.evidence_reason(up.FUNDS, title.replace('annual', '2029 Q2'),
                                          body.replace('Annual', '2029 Q3')))
        self.assertFalse(up._period_conflict('2029 Q1', '2029년 1분기'))
        self.assertTrue(up._period_conflict('2029 H1', '2029년 하반기'))

    def test_only_category_refusals_can_be_reconsidered(self):
        story = sample(*CASES[up.SUPPLY][:2])
        rejection = dict(summary='', reason='지정 코인 핵심맥락 없음')
        self.assertTrue(up.retry_category_refusal(story, rejection))
        self.assertFalse(up.retry_category_refusal(story, dict(rejection, summary='통과')))
        self.assertFalse(up.retry_category_refusal(story, dict(rejection, reason='금지 매체, 허용 범주 외')))
        self.assertFalse(up.retry_category_refusal(sample('이번 주 코인 시황'), rejection))

    def test_reporting_deadline_may_follow_one_linked_sentence(self):
        title = 'EU 가상자산 과세 정보 수집 기간 종료'
        body = '유럽연합의 가상자산 과세 정보 보고 제도가 시행됐다. EU의 거래 정보 수집 기간은 이달 말 종료된다.'
        self.assertFalse(events.digital.evidence_reason(title, body))
        self.assertTrue(events.digital.evidence_reason(title, body.replace('EU의', '영국의')))
        self.assertTrue(events.digital.evidence_reason(title, body.replace('EU의 거래 정보', 'EU의 여론 조사')))
        self.assertTrue(events.digital.evidence_reason(title, body.replace('EU의', '새로운 스포츠 속보. EU의')))

    def test_formal_bond_and_bank_data_require_original_release(self):
        bond = sample('내년 개인투자용 국채 4조 발행',
                      '재정경제부는 내년 개인투자용 국채 4조원을 발행할 계획이라고 밝혔다. 지난해 국고채에 자금이 순유입됐다.')
        rates = sample('7월 은행 주담대 금리 3.9%로 하락',
                       '한국은행이 7월 금융기관 가중평균금리를 발표했다. 은행 주담대 금리는 3.9%다.')
        for s in (bond, rates):
            self.assertTrue(feeds.domestic_economy(s['title']))
            self.assertEqual(ed._is_hard_blocked(s), (False, ''))
            self.assertTrue(ed._is_hard_blocked(dict(s, article_text='개별 은행 상품 금리표'))[0])
        self.assertFalse(feeds.domestic_economy('시중은행 주담대 금리 상단 7% 돌파'))
        self.assertFalse(feeds.domestic_economy('내년 개인투자용 국채 3조 발행 전망'))

    def test_same_action_is_held_across_languages_not_a_military_followup(self):
        s = sample(*CASES[up.TIES][:2])
        def history(title):
            return {'fixture': dict(title=title, ts=s['pub'])}
        self.assertTrue(events.repeated_announcement(s, {}, history('Russia severs diplomatic ties with UK')))
        self.assertFalse(events.repeated_announcement(s, history('러시아, 영국 군사기지 공습')))
        self.assertFalse(events.repeated_announcement(s, history('영국 러시아와 외교관계 복원')))
        self.assertFalse(events.repeated_announcement(s, history('러시아, 독일과 단교')))
        self.assertTrue(delivery_keys(s) & delivery_keys(dict(s, title='UK and Russia cut diplomatic relations',
                                                             url='https://example.com/other')))

    def test_translated_announcements_preserve_distinct_actions(self):
        for original, related, distinct in (
                ('Trump calls Fed the most dangerous enemy, demands rate cuts',
                 '#트럼프, 미국 최대의 적은 #연준 … #금리 인하 압박',
                 '트럼프, 연준에 금리 인하 촉구'),
                ('Azerbaijan parliament passes law to ban crypto payments',
                 '#아제르바이잔 의회, #암호화폐 결제 금지법 의결',
                 '아제르바이잔 의회 통과 암호화폐 결제 금지법 시행'),
                ('예금자보호법 국회 통과…저축은행 특별계정 1년 연장',
                 '#저축은행 구조조정 특별계정 1년 연장법 본회의 가결',
                 '저축은행 특별계정 1년 연장법 국회 상임위 통과')):
            with self.subTest(title=original):
                s = sample(original)
                row = {'id': dict(ts=s['pub'], title=related)}
                self.assertTrue(events.repeated_announcement(s, {}, row))
                self.assertFalse(events.repeated_announcement(sample(distinct), {}, row))
                row['id']['ts'] = (datetime.now(timezone.utc) - timedelta(hours=76)).isoformat()
                self.assertFalse(events.repeated_announcement(s, {}, row))
        for title in ('러시아, 영국과 단교 계획', 'Russia may sever diplomatic ties with UK',
                      'Fed president demands rate cuts', '미국 부통령, 연준에 금리 인하 요구',
                      '트럼프, 연준 금리 인하 요구를 철회'):
            self.assertFalse(up.scope(title), title)
            self.assertIsNone(up.announcement(title), title)

    def test_overlapping_names_are_not_always_the_same_transaction(self):
        common = 'asset_btc | entity_스트래티지 | action_purchase | action_sell | object_corporate_crypto_purchase'
        before = common + ' | amount_usd_120000000'
        after = common + ' | amount_usd_90000000'
        self.assertTrue(ed._same_event(before, after))
        token = quality.approval_stage_tokens('Treasury firm raises $90 million, buys zero Bitcoin')
        self.assertIn('treasury_no_purchase', token)
        self.assertFalse(ed._same_event(before, after + ' | treasury_no_purchase'))
        row = dict(title='Company skips bitcoin purchases, reports share buyback', signature=before)
        marked = quality.historical_key(row, 'signature')
        self.assertTrue(ed._same_event(marked, after + ' | treasury_no_purchase'))
        self.assertFalse(ed._same_event(marked, after))
        self.assertEqual(row['signature'], before)
        self.assertEqual(quality.historical_key(dict(row, title='Firm buys 12 BTC'), 'signature'), before)
        fund = 'asset_btc | entity_코인베이스 | entity_블랙록 | object_fund | action_support'
        transfer = fund + ' | action_transfer | amount_btc_750'
        security = fund + ' | action_upgrade | action_audit'
        self.assertFalse(ed._same_event(transfer, security))
        self.assertFalse(ed._same_event(security, transfer))
        self.assertTrue(ed._same_event(transfer, transfer))

    def test_same_week_buyback_reprints_do_not_escape_the_no_purchase_marker(self):
        s = sample('Strategy buys no Bitcoin, discloses financing')
        s['desc'] = 'The cash was deployed in preferred stock buybacks.'
        prior = {'a': dict(title='Strategy skips Bitcoin purchases, buys back STRC', ts=s['pub'])}
        self.assertTrue(events.repeated_announcement(s, prior))
        self.assertFalse(events.repeated_announcement(dict(s, title='Strategy bought 200 BTC'), prior))
        self.assertFalse(events.repeated_announcement(dict(s, desc='The company kept the cash.'), prior))
        self.assertTrue(events.repeated_announcement(
            s, {}, {'b': dict(title='#스트래티지, BTC 추가 매입 없이 우선주 재매입', ts=s['pub'])}))
        prior['a']['ts'] = (datetime.now(timezone.utc) - timedelta(days=7)).isoformat()
        self.assertFalse(events.repeated_announcement(s, prior))

    def test_reporting_period_unit_and_subjects_in_cross_language_keys(self):
        year = datetime.now(timezone.utc).year
        s = sample(f'Circle adds $2.1 billion in stablecoin supply in {year}')
        def covered(story, title):
            return events.repeated_announcement(story, {}, {'item': dict(title=title, ts=story['pub'])})
        self.assertTrue(covered(s, '#서클, 올해 #스테이블코인 공급량 21억 달러 증가'))
        for different in ('서클, 지난해 스테이블코인 공급량 21억 달러 증가',
                          '서클, 올해 스테이블코인 공급량 21억 달러 감소',
                          '테더, 올해 스테이블코인 공급량 21억 달러 증가',
                          '서클, 올해 3분기 스테이블코인 공급량 21억 달러 증가',
                          '서클, 올해 스테이블코인 공급량 21억 원 증가'):
            self.assertFalse(covered(s, different), different)
        pair = sample(f'Stellar beats Ethereum by $1 billion in {year} tokenized fund growth')
        self.assertTrue(covered(pair, '#스텔라 올해 토큰화 펀드 증가액 30억 달러, #이더리움 보다 10억 달러 많아'))
        self.assertFalse(covered(pair, '스텔라 올해 토큰화 펀드 증가액 30억 달러, 솔라나보다 10억 달러 많아'))
        bonds = sample('내년 개인투자용 국채 4조 발행 계획 발표')
        self.assertTrue(covered(bonds, f'재정경제부 {year+1}년 개인투자용국채 4조 원 이상 발행'))
        self.assertFalse(covered(bonds, f'재경부 {year+1}년 7월 개인투자용 국채 4조 발행'))
        self.assertFalse(covered(bonds, f'재경부 {year+1}년 개인투자용 국채 4조 발행 연기'))

    def test_distinct_reporting_and_operational_milestones(self):
        s = sample('EU 가상자산 과세 정보 수집 첫해 종료')
        record = {'a': dict(title='유럽연합 DAC8 첫 거래정보 수집 기간 마감', ts=s['pub'])}
        self.assertTrue(events.repeated_announcement(s, {}, record))
        for title in ('EU 가상자산 과세 첫 수집 기간 종료 연기', 'EU 가상자산 과세 첫 자동 정보 교환',
                      'EU 가상자산 과세 정보 수집 2년차 종료'):
            self.assertFalse(events.repeated_announcement(dict(s, title=title), {}, record))
        sharing = sample('금융감독원, 위협정보 공유 플랫폼 가동')
        sharing['desc'] = '금융권 해킹 의심 정보를 공유하는 FIRST 시범 운영'
        record = {'a': dict(title='금감원 금융권 위협정보 공유 플랫폼 시범운영', ts=s['pub'],
                            summary='FIRST 금융보안 통합관제시스템을 고도화')}
        self.assertTrue(events.repeated_announcement(sharing, record))
        self.assertFalse(events.repeated_announcement(
            dict(sharing, title='금융감독원, 위협정보 공유 플랫폼 정식 가동'), record))

    def test_policy_headline_and_description_must_identify_the_same_passage(self):
        law = sample('Thailand passes bill barring crypto payments',
                     "Thailand's parliament passed a law prohibiting crypto payments.")
        law['desc'] = law['article_text']
        approved = {'a': dict(title='#태국 의회, #암호화폐 결제 금지법 의결', ts=law['pub'])}
        self.assertTrue(events.repeated_announcement(law, {}, approved))
        for description in ("Thailand's parliament may pass the law.",
                            "Malaysia's parliament passed a bill.", "A private survey."):
            self.assertFalse(events.repeated_announcement(dict(law, desc=description), {}, approved))
        self.assertFalse(events.repeated_announcement(dict(law, title='Thailand crypto payment ban takes effect'),
                                                       {}, approved))
        self.assertFalse(events.digital.evidence_reason(law['title'], law['article_text']))
        headline = '저축은행 특별계정 운영기한 2년 연장'
        body = '금융위원회는 저축은행 특별계정 운영기한을 2년 연장하는 예금자보호법 개정안이 국회를 통과했다고 밝혔다.'
        scheme = sample(headline, body)
        scheme['desc'] = body
        self.assertTrue(feeds._press_candidate(headline))
        self.assertFalse(ed._is_hard_blocked(scheme)[0])
        self.assertTrue(ed._is_hard_blocked(dict(scheme, article_text='금융위원회가 예금자보호법 시행을 설명했다.'))[0])
        for years, expect in ((1, False), (2, True)):
            record = {'a': dict(title=f'저축은행 특별계정 {years}년 연장안 국회 통과', ts=scheme['pub'])}
            self.assertEqual(events.repeated_announcement(scheme, record), expect)

    def test_same_article_media_reused_without_skipping_image_checks(self):
        url = 'https://example.org/report'
        page = ('<meta property="og:image" content="/cover.jpg">'
                '<article><img src="https://blockmedia.co.kr/default.jpg">'
                '<aside><img src="/ad.jpg"></aside><img src="/news.jpg"></article>')
        links = pictures.article_images(url, page)
        s = dict(url=url, title='금융위원회 브리핑', _article_images=(url, links))
        self.assertEqual(pictures.image_candidates(s, lambda *a: self.fail('redundant page load')),
                         ['https://example.org/cover.jpg', 'https://example.org/news.jpg'])
        self.assertEqual(pictures.image_candidates(dict(s, url=url+'2'), lambda *a: b''), [])
        picture, attempts = pictures.select_image(s, '', None, None, fetch=lambda *a: b'bad')
        self.assertIsNone(picture)
        self.assertEqual(len(attempts), 2)

    def test_missing_cover_can_use_a_lazy_loaded_article_photo_only(self):
        url = 'https://example.org/report'
        page = ('<meta property="og:image" content="https://[broken/">'
                '<main><img src="/masthead.jpg"><div itemprop="articleBody">'
                '<img src="/placeholder.png" data-original="/assembly.jpg" alt>'
                '<div class="related"><img data-src="/irrelevant.jpg"></div>'
                '<img data-lazy-src="/committee.jpg" src="data:image/gif,none">'
                '<aside><img data-src="/banner.jpg"></aside></div>'
                '<img src="/unrelated.jpg"></main>')
        self.assertEqual([u for u, _ in pictures.article_images(url, page)],
                         ['https://example.org/assembly.jpg', 'https://example.org/committee.jpg'])
