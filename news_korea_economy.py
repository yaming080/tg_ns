"""Official Korean releases and enacted policy steps, across publishers."""
import re
from datetime import datetime, timezone

ENABLED_AT = datetime(2026, 12, 25, 15, 50, tzinfo=timezone.utc)
RATES = '한국 통화정책 결정'
DATA = '한국 공식 경제지표 발표'
POLICY = '한국 주요 경제·금융정책 조치'
PENSION = '국민연금 자산배분 의결'
FORECAST = (r'예상|전망|관측|가능성|확률|전문가|기대감|우려|사설|칼럼|예측|'
            r'유력|하나[?]|검토설|추정치|설문|루머|미확인|[?？]|\b(?:forecast|could|may|expected|likely|prediction)\b')
TICKER = (r'코스피|코스닥|주가|종목|목표가|환율.{0,16}(?:돌파|마감|급등|급락|상승|하락)|'
          r'장중|증시|수혜주|관련주|시황|투자전략|순매수|순매도|매수세|매도세|상한가|하한가|'
          r'추천주|시세|광고|협찬|에어드롭|브리핑|주간\s*전망|뉴욕증시|[가-힣]+주\s*급등')
AUTH = (r'한국은행|한은|금통위|금융통화위원회|기획재정부|재정경제부|기재부|재경부|금융위|'
        r'금융당국|금감원|금융감독원|국토부|국토교통부|국회|정부|외환당국|국무회의')
STATS = (r'통계청|국가데이터처|한국은행|한은|관세청|산업통상부|산업부|산업통상자원부|고용노동부|'
         r'기재부|재경부|재정경제부|금융위|금감원')
PERIOD = r'(?:\d{1,2}월|\d분기|[상하]반기|지난달|지난해|작년|전년\s*(?:동기|대비)|전월\s*대비|전분기\s*대비)'
NUMBER = r'\d[\d,.]*\s*(?:%|퍼센트|[만억조천]\s*(?:달러|원|명|개|弗)|명|포인트)'
METRIC = (r'국내총생산|\bGDP|경제\s*성장률|소비자\s*물가|생산자\s*물가|근원\s*물가|물가상승률|'
          r'\bCPI|실업률|고용률|취업자[수\s]|수출입|수출(?:액|실적|증가율)?|수입액|무역수지|경상수지|'
          r'외환보유액|산업생산|소매판매|설비투자|가계신용|가계대출\s*잔액')
DECISION = r'발표|공표|도입|시행|확정|의결|통과|공포|강화|완화|인하|인상|동결|발동|공급|확대|축소|폐지|개정|발의'
RATE = r'기준\s*금리|지급\s*준비율|지준율'
BANK = r'한국은행|한은|금통위|금융통화위원회'
MEASURE = (r'가계부채|가계대출|대출\s*규제|주택담보대출|주담대|총부채원리금상환비율|DSR|LTV|'
           r'외환시장\s*안정|외환\s*(?:건전성|유동성)|통화스와프|통화\s*스와프|'
           r'경기\s*부양|추가경정예산|추경|금융시장\s*안정|채권시장\s*안정|유동성\s*공급|'
           r'통안증권|통화안정증권|외국환거래법|주택\s*공급\s*대책|부동산\s*대책')


def scope(title):
    has = lambda p: bool(re.search(p, title, re.I))
    if not title or has(TICKER) or has(FORECAST) or has(
            r'미국|중국|일본|유럽|영국|북한|독일|인도|베트남|유로존|연준|美|日銀|日\s|中\s|ECB|Fed|'
            r'삼성전자|현대차|SK하이닉스|개별기업|기업별|특정기업|기업\s*수출|반도체\s*수출|자동차\s*수출|수출주|주식시장|가상자산|암호화폐|코인'):
        return ''
    if has(BANK) and has(RATE) and has(r'인상|인하|동결|유지|낮춰|올려'):
        return RATES
    if has(r'국민연금|기금운용위원회') and has(r'자산\s*배분|국내\s*주식|해외\s*주식|전략적\s*허용범위') and has(
            r'결정|확정|의결|승인|조정안\s*통과|한도\s*낮춘다'):
        return PENSION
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
    if re.search(BANK, title) and re.search(RATE, title) and re.search(FORECAST + '|' + TICKER, title, re.I):
        return '통화정책 전망·시황'
    return ''


def evidence_reason(story, kind):
    body = story.get('article_text') or ''
    if not body:
        return ''
    if story.get('_source_kind') == 'rss_description':
        return '국내 경제 발표 원문 미확보'
    authority = {DATA: STATS, POLICY: AUTH, RATES: BANK, PENSION: r'국민연금|기금운용위원회|기금위'}[kind]
    if not re.search(authority, body) or (kind == DATA and not re.search(NUMBER, body)):
        return '국내 경제 발표 주체·수치 확인 불가'
    return ''


def guidance(title):
    kind = scope(title)
    if not kind:
        return ''
    return f'''
{kind}은 코인 언급 없이 검토한다. 원문에서 대한민국의 공공기관·발표 시점·지표의 대상 기간과 수치 또는 구체적 정책 조치를 확인한다.
전년 동기 대비와 전기 대비, %와 %p, 잠정치와 확정치, 발의·의결·시행을 구분한다. 단순 전망, 시황·주가 반응, 과거 수치 재인용, 기업이나 지역만의 수치, 근거 불명확 시 보류한다.
제목과 본문은 발표 주체와 조치 또는 실제 수치를 중심으로 작성하며 가격 해석이나 투자 권유를 넣지 않는다.
'''
