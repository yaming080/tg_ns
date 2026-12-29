"""Official Korean releases and enacted policy steps, across publishers."""
import re
from datetime import datetime, timezone

BANK_ENABLED_AT = datetime(2026, 12, 25, 16, 15, tzinfo=timezone.utc)
ENABLED_AT = datetime(2026, 12, 25, 15, 50, tzinfo=timezone.utc)
RATES = '한국 통화정책 결정'
DATA = '한국 공식 경제지표 발표'
POLICY = '한국 주요 경제·금융정책 조치'
PENSION = '국민연금 자산배분 의결'
FORECAST = (r'예상|전망|관측|가능성|확률|전문가|기대감|우려|사설|칼럼|예측|'
            r'유력|하나[?]|검토|추정치|설문|루머|미확인|[?？]|\b(?:forecast|could|may|expected|likely|prediction)\b')
TICKER = (r'코스피|코스닥|주가|종목|목표가|환율.{0,16}(?:돌파|마감|급등|급락|상승|하락)|'
          r'장중|증시|수혜주|관련주|시황|투자전략|순매수|순매도|매수세|매도세|상한가|하한가|'
          r'추천주|시세|광고|협찬|에어드롭|브리핑|주간\s*전망|뉴욕증시|[가-힣]+주\s*급등')
AUTH = (r'한국은행|(?<!신)한은(?!행)|금통위|금융통화위원회|기획재정부|재정경제부|기재부|재경부|금융위|'
        r'금융당국|금감원|금융감독원|국토부|국토교통부|국회|정부|외환당국|국무회의')
STATS = (r'통계청|국가데이터처|한국은행|(?<!신)한은(?!행)|관세청|산업통상부|산업부|산업통상자원부|고용노동부|'
         r'기재부|재경부|재정경제부|금융위|금감원')
PERIOD = r'(?:\d{1,2}월|\d분기|[상하]반기|지난달|지난해|작년|전년\s*(?:동기|대비)|전월\s*대비|전분기\s*대비)'
NUMBER = r'\d[\d,.]*\s*(?:%|퍼센트|[만억조천]\s*(?:달러|원|명|개|弗)|명|포인트)'
METRIC = (r'국내총생산|\bGDP|경제\s*성장률|소비자\s*물가|생산자\s*물가|근원\s*물가|물가상승률|'
          r'\bCPI|실업률|고용률|취업자[수\s]|수출입|수출(?:액|실적|증가율)?|수입액|무역수지|경상수지|'
          r'외환보유액|산업생산|소매판매|설비투자|가계신용|가계대출\s*잔액')
DECISION = r'발표|공표|도입|시행|확정|의결|통과|공포|강화|완화|인하|인상|동결|발동|공급|확대|축소|폐지|개정|발의'
RATE = r'기준\s*금리|지급\s*준비율|지준율'
BANK = r'한국은행|(?<!신)한은(?!행)|금통위|금융통화위원회'
MEASURE = (r'가계부채|가계대출|대출\s*규제|주택담보대출|주담대|총부채원리금상환비율|DSR|LTV|'
           r'외환시장\s*안정|외환\s*(?:건전성|유동성)|통화스와프|통화\s*스와프|'
           r'경기\s*부양|추가경정예산|추경|금융시장\s*안정|채권시장\s*안정|유동성\s*공급|'
           r'통안증권|통화안정증권|외국환거래법|주택\s*공급\s*대책|부동산\s*대책')


REGIONAL = (r'(?:서울|부산|울산|인천|대구|대전|광주|세종|제주|강원|경북|경남|충북|충남|전북|전남|'
            r'경기도|경기지역|충청|수도권|부울경|호남|영남|도내|시내|지방청|지역본부)')
RECAP = r'\d+\s*대\s*뉴스|결산|돌아본|되짚어|회고|올해의\s*뉴스|뉴스\s*모음|주간\s*동향|연말\s*특집'
# A single lender's rate sheet is not a change in national banking policy.
BANK_DATA = '국내 은행권 공식 금리·여신 통계'
BANK_RULE = '국내 은행·금융 제도 변경'
BANK_STATS = BANK + r'|은행연합회|금융감독원|금감원|금융위원회|금융위'
BANK_METRIC = (r'대출\s*(?:평균\s*)?금리|예금\s*(?:평균\s*)?금리|수신금리|여신금리|'
               r'예대금리차|예대마진|연체율|가중평균금리|코픽스|COFIX|주담대\s*금리|'
               r'주택담보대출\s*금리|가계대출(?:\s*(?:잔액|증가액|증가폭))?')
SYSTEM = r'은행권|시중은행|국내\s*은행|예금은행|전국은행|전\s*은행|5대\s*은행|인터넷전문은행|저축은행'
REGULATOR = AUTH + r'|은행연합회|예금보험공사|예보(?=[,·\s])|정책금융기관|주택금융공사'
ACTION = DECISION + r'|시작|가결|의무화|신설|변경|적용|재개|중단|상향|하향|낮춘다|올린다'
RULE = (r'예금자\s*보호|예금\s*보호\s*한도|예금보험료율|은행법|은행\s*감독규정|은행권\s*자본|'
        r'경기대응\s*완충자본|자본\s*규제|예대율|유동성\s*커버리지|지급결제\s*(?:제도|시스템|망)|'
        r'공개시장\s*운영|긴급\s*유동성|금융중개지원대출|대출\s*(?:총량|한도|규제|심사|갈아타기)|'
        r'중도상환\s*수수료|대환대출|서민금융|정책금융|정책대출|채무조정|'
        r'소상공인\s*(?:대출|채무|금융)|외환\s*시장\s*개방|외환\s*거래\s*제도|'
        r'세법\s*개정안|조세특례제한법|소득세법|법인세율|국가\s*예산안|경제정책방향|민생안정\s*대책')
NO_BANK = (r'특판|최고\s*연|우대금리|금리\s*비교|금리\s*순위|이벤트|가입자|캐시백|경품|'
           r'주담대\s*상단|은행주|은행株|은행\s*주식|주가|영업이익|순이익|실적발표|'
           r'논란|반발|촉구|설문|전문가|시장\s*반응|가능할까|관심|수혜|유망|기대(?!출)|여력|시사|시나리오|'
           r'인하론|인상론|압박|촉각|베팅|예고|할까|하나$|할\s*듯|가정|금융주|수출입은행|'
           r'(?:환율|원화|국채|채권|국고채|증권주|원·달러).{0,16}(?:상승|하락|급등|급락|반등|강세|약세|마감|↑|↓)')
SINGLE_BANK = r'(?:국민|신한|우리|하나|농협|기업|부산|광주|수협|토스|카카오|케이)\s*(?:은행|뱅크)'


def monthly_lending_stats(title):
    return bool(re.search(r'(?:\d{1,2}월|지난달)\s+(?:예금)?은행\s*(?:주담대|주택담보대출|가계대출|대출|예금)\s*금리', title)
                and re.search(r'\d+(?:\.\d+)?\s*%', title)
                and not re.search(r'상품|우대|특판|최저|최고\s*금리|상단|금리표|한도|가능성', title))


def lending_release(title, year):
    """Same published monthly rate, with the metric and observation month preserved."""
    if not monthly_lending_stats(title) or scope(title) != BANK_DATA or re.search(r'수정|정정|전망|변경', title):
        return None
    month = re.search(r'(?<!\d)(1[012]|[1-9])월\s+(?:예금)?은행', title)
    value = re.search(r'(주담대|주택담보대출|가계대출|예금)\s*금리\s*[가는도]?(?:\s*신규\s*취급액\s*기준)?'
                      r'\s*(?:연\s*)?(\d+\.\d+)\s*%', title)
    if month and value:
        item = '주담대' if value[1] == '주택담보대출' else value[1]
        return BANK_DATA, year, int(month[1]), item, value[2].rstrip('0').rstrip('.')


def lending_background(title, raw):
    """Keep market checks intact outside the official rate commentary."""
    raw = re.sub(r'하락세(?=를\s*보인\s*(?:주담대|주택담보대출|가계대출|예금금리))', '하락', raw)
    return title + '\n' + re.sub(
        r'((?:대출|주담대|예금|수신|여신)\s*금리(?:가|는|도|의)?\s*)'
        r'(?:반등|상승\s*가능성|하락\s*가능성)', r'\1변동', raw)


def savings_account_extension(title):
    return (bool(re.search(r'저축은행.{0,15}특별\s*계정', title)) and
            bool(re.search(r'운영\s*(?:기한|기간).{0,18}\d+\s*년\s*연장', title)))


def banking_scope(title):
    has = lambda p: bool(re.search(p, title, re.I))
    if has(BANK_METRIC) and has(NUMBER) and not has(r'규제|한도|대책|지원|정책|시행|개정|신설') and (
        has(BANK_STATS) or (has(PERIOD) and has(SYSTEM)) or has(r'코픽스|COFIX') or monthly_lending_stats(title)
    ):
        return BANK_DATA
    if savings_account_extension(title) or (has(RULE) and has(ACTION) and (has(REGULATOR) or has(SYSTEM))):
        return BANK_RULE
    return ''


def decision_key(title):
    # Distinguish different instruments. Conflicting decisions need full review.
    if scope(title) != RATES:
        return None
    action = [name for name, pat in (
        ('hold', '동결|유지|묶었'), ('cut', '인하|낮춰|내렸'), ('raise', '인상|올려|올렸')
    ) if re.search(pat, title)]
    if len(action) != 1 or (re.search(r'기준\s*금리', title) and re.search('지준율|준비율', title)):
        return None
    return ('base' if re.search(r'기준\s*금리', title) else 'reserve', action[0])


def repeated_decision(story, posted):
    from news_resume import publication_time
    key = decision_key(story.get('title') or '')
    if not key:
        return False
    when = publication_time(story)
    if when:
        for item in posted.values():
            previous = publication_time({'pub': item.get('source_pub') or item.get('ts')})
            if previous and abs((when - previous).total_seconds()) <= 18 * 3600:
                title = (item.get('title') or '').replace('#', '')
                if key == decision_key(title):
                    return True
    return False


def scope(title):
    has = lambda p: bool(re.search(p, title, re.I))
    if not title or has(TICKER) or has(FORECAST) or has(
            r'미국|중국|일본|유럽|영국|북한|독일|인도|베트남|유로존|연준|美|日銀|日\s|中\s|ECB|Fed|'
            r'삼성전자|현대차|SK하이닉스|개별기업|기업별|특정기업|기업\s*수출|반도체\s*수출|자동차\s*수출|수출주|주식시장|가상자산|암호화폐|코인'):
        return ''
    if has(NO_BANK) or has(SINGLE_BANK) or has(RECAP) or has(r'지역별|지방정부|지자체|지역경제|재테크|경제\s*캘린더|알아보니'):
        return ''
    if has(BANK) and has(RATE) and has(r'인상|인하|동결|유지|낮춰|올려|묶었|내렸|올렸'):
        return RATES
    if has(r'국민연금|기금운용위원회') and has(r'자산\s*배분|국내\s*주식|해외\s*주식|전략적\s*허용범위') and has(
            r'결정|확정|의결|승인|조정안\s*통과|한도\s*낮춘다'):
        return PENSION
    if has(REGIONAL) and not has(r'전국|전\s*은행|전\s*금융권'):
        return ''
    bank = banking_scope(title)
    if bank:
        return bank
    if has(AUTH) and has(MEASURE) and (has(DECISION) or (
            has(r'통안증권|통화안정증권') and has(r'발행') and has(NUMBER))):
        return POLICY
    # Bare sector or individual company exports are not national releases.
    if has(METRIC) and has(NUMBER) and (has(STATS) or has(r'한국|국내(?!총생산)|우리나라') or (
            has(PERIOD) and has(r'물가|실업률|고용률|취업자|국내총생산|GDP|경상수지|무역수지|외환보유액|산업생산|소매판매|^.{0,10}월\s*수출'))):
        return DATA
    return ''


def reject_headline(title):
    # The older central-bank rule also matches quoted forecasts.
    if re.search(BANK, title) and re.search(RATE, title) and re.search(FORECAST + '|' + TICKER + '|' + NO_BANK + '|' + RECAP, title, re.I):
        return '통화정책 전망·시황'
    return ''


def evidence_reason(story, kind):
    body = story.get('article_text') or ''
    if not body:
        return ''
    if story.get('_source_kind') in ('rss_description', 'title_only'):
        return '국내 경제 발표 원문 미확보'
    authority = {DATA: STATS, POLICY: AUTH, RATES: BANK, BANK_DATA: BANK_STATS,
                 BANK_RULE: REGULATOR, PENSION: r'국민연금|기금운용위원회|기금위'}[kind]
    if not re.search(authority, body) or (kind in (DATA, BANK_DATA) and not re.search(NUMBER, body)):
        return '국내 경제 발표 주체·수치 확인 불가'
    if kind in (DATA, BANK_DATA) and re.search(r'지역본부|지방통계청|지방데이터청', body) and '전국' not in body:
        return '지역 단위 통계'
    if kind == DATA and not re.search(METRIC, body, re.I):
        return '국내 경제지표 원문 확인 불가'
    if kind == POLICY and not re.search(MEASURE, body, re.I):
        return '국내 경제정책 원문 확인 불가'
    if kind == BANK_DATA and not re.search(BANK_METRIC, body, re.I):
        return '은행 금리·통계 원문 확인 불가'
    if kind == BANK_DATA and monthly_lending_stats(story.get('title') or ''):
        if not re.search(r'가중\s*평균\s*금리|신규\s*취급액|잔액\s*기준', body):
            return '은행 금리의 공식 집계 기준 확인 불가'
    if kind == BANK_RULE and not (re.search(RULE, body) and re.search(ACTION, body)):
        return '은행·금융 제도 변경 근거 미확인'
    if kind == BANK_RULE and savings_account_extension(story.get('title') or ''):
        if not (re.search(r'예금자\s*보호법', body) and re.search(r'국회.{0,18}(?:통과|가결|의결)', body)
                and re.search(r'특별\s*계정.{0,98}연장', body)):
            return '특별계정 기한 변경의 법률·국회 의결 근거 부족'
    if kind == RATES and not (re.search(RATE, body) and re.search(r'동결|유지|인하|인상|낮췄|올렸|내렸|묶었', body)):
        return '금리 결정 원문 확인 불가'
    return ''


def guidance(title):
    kind = scope(title)
    if not kind:
        return ''
    return f'''
{kind}은 코인 언급 없이 검토한다. 원문에서 대한민국의 공공기관·발표 시점·지표의 대상 기간과 수치 또는 구체적 정책 조치를 확인한다.
전년 동기 대비와 전기 대비, %와 %p, 잠정치와 확정치, 발의·의결·시행을 구분한다. 단순 전망, 시황·주가 반응, 과거 수치 재인용, 기업이나 지역만의 수치, 근거 불명확 시 보류한다.
은행권 통계는 한국은행·금융당국·은행연합회 등의 공표만 다룬다. 신규취급액과 잔액, 대출과 예금, 지표금리와 기준금리를 구별한다.
은행 단독 상품이나 금리표, 정책 기대감, 정쟁과 논평은 제외한다. 제도 변경은 적용 대상·시행일·단계를 원문대로 쓴다.
제목과 본문은 발표 주체와 조치 또는 실제 수치를 중심으로 작성하며 가격 해석이나 투자 권유를 넣지 않는다.
'''
