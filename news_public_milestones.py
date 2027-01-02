"""Evidence-based review of policy actions and exceptional annual statistics."""
import re
from datetime import datetime, timezone
from functools import lru_cache

from news_asset_scope import outside_coin_reason
import news_dec26_scope as institutional

ENABLED_AT = datetime(2027, 1, 2, 8, 20, tzinfo=timezone.utc)

TRANSFER = '국경 간 불법자금 이동 규제'
REPORT = '암호자산 거래정보 보고 제도'
BASKET = '중앙은행 환율지수 구성 변경'
EMERGENCY = '사이버 공격 관련 비상조치'
BRIEFING = '국제 분쟁에 대한 당국의 위협 평가'
SAFETY = '인공지능 안전사고 신고제'
PRIVACY = '서비스 운영자의 정보 공유 인정'
RESERVES = '정부 보유 디지털자산 연간 집계'
DEVELOPMENT = '주요 블록체인 개발 활동 기록'
SUPPLY = '기업의 연간 매입과 신규 발행 비교'
CASH = '공식 현금 유통 통계 기록'
TRADE = '국가별 무역수지 기록'
JOBS = '정부 고용 지원계획'
MINING = '연간 채굴 난이도 기록'
ETF = '현물 ETF 첫 연간 수급 전환'

ASSET = r'비트코인|이더리움|리플|엑스알피|\b(?:BTC|ETH|XRP|XLM|BNB|TRX|USDT|USDC|ADA|BCH|ETC|SHIB)\b|bitcoin|ethereum|stellar'
CRYPTO = ASSET + r'|암호(?:화폐|자산)|가상(?:자산|화폐)|디지털자산|코인|crypto|virtual currenc|digital assets?'
TAX = r'과세|세무|납세|세금|조세|국세청|tax|CARF'
CYBER = r'사이버|해킹|랜섬웨어|전산망 공격|cyber|hack|ransomware'
AI = r'(?<![A-Za-z])AI(?![A-Za-z])|인공지능|artificial intelligence'
TIME = r'지난해|작년|연간|한 해|전년|1년|20\d\d년|annual|last year|year.on.year|in 20\d\d'
RECORD = r'역대|사상|처음|최초|최다|최고|최대|기록|돌파|record|first|all.time|year high|highest|largest'
FLOW = r'순유입|순유출|net (?:sales|withdrawals|outflows?|inflows?)'
COIN_SUPPLY = r'채굴|신규\s*(?:발행|공급)|mined|issuance|new supply'
NUMBER = r'\d'
STOP = re.compile(
    r'가격.{0,6}(?:전망|상승|하락|예측)|목표가|시세|시황|매수\s*추천|고래|청산|차트|(?<![가-힣])주가|홍보|광고|전망|것인가|예상|유력|가능성|루머|미확인|소문|경품|아니면|협찬|재조명|과거\s*발언'
    r'|\b(?:price|whales?|liquidations?|forecast|prediction|rumou?r|speculat\w*|might|could|sponsored|presale|giveaway|rally|bullish|bearish)\b', re.I)

# A headline is only a reason to fetch and examine the original source.
# Each rule also needs a short, attributable passage with the actual action.
HEAD = {
    TRANSFER: (CRYPTO, r'도박|자금세탁|불법송금|gambling|money laundering', r'이체|송금|결제|전송|transfer|payment', r'규정|규제|단속|제한|rule|regulat|restrict|crackdown'),
    REPORT: (CRYPTO, TAX, r'거래정보|고객정보|정보|보고|report|data', r'의무|시행|적용|도입|채택|발효|takes? effect|mandatory|require|adopt|implement'),
    BASKET: (r'통화\s*바스켓|환율지수|currency basket|yuan basket|currency index', r'가중치|비중|weight', r'조정|변경|축소|확대|인상|인하|줄여|개편|adjust|cut|raise|lower|rebalanc'),
    EMERGENCY: (CYBER, r'비상사태|비상조치|주방위군|국가비상|state of emergency|national guard|emergency decree', r'선포|발령|동원|대응|가동|declar|deploy|mobiliz'),
    BRIEFING: (r'정보당국|정보기관|국방부|국방장관|정보국|intelligence|defen[cs]e ministry', r'공습|미사일|드론|침공|무력|군사|airstrike|missile|drone|invasion|military', r'위협|임박|위험|위해|threat|imminent'),
    SAFETY: (AI, r'사고|위해|피해|incident|harm', r'신고|보고|report', r'의무|법안|시행|규제|regulat|mandatory|requir|law'),
    PRIVACY: (r'이용자|고객|사용자|개인정보|users?|customer|chat|private data', r'정보|제목|위치|기록|data|titles?|location|records?', r'공유|제공|전달|유출|노출|shar|disclos|expos', r'사과|(?<![가-힣])(?:인정|시인)|apologi|admit|acknowledg'),
    RESERVES: (ASSET, r'정부|국가별|governments?|sovereign', r'보유|비축|holdings?|reserves?', TIME, NUMBER),
    DEVELOPMENT: (ASSET, r'개발|기여자|커밋|오픈소스|develop|contributor|commit|open.source', r'역대|사상|최다|최고|record|all.time|year high', NUMBER),
    SUPPLY: (ASSET, COIN_SUPPLY, TIME, r'매입|매집|매수|매수량|purchase|bought|accumulat', r'보다|대비|웃돌|초과|추월|넘어|outpac|exceed|more than|surpass'),
    CASH: (r'지폐|현금|banknote|cash',r'인출|유통액|withdrawal|circulation',RECORD),
    TRADE: (r'무역|경상수지|trade balance|trade surplus|trade deficit',r'흑자|적자|surplus|deficit',RECORD+ r'|전환|만에|turns',NUMBER),
    JOBS: (r'일자리|고용지원|직업훈련|employment|job training',r'대책|지원|예산|투입|창출|funding|budget|support plan',r'\d[\d,.]*\s*(?:조|억|billion|million)'),
    MINING: (r'비트코인|bitcoin|\bBTC\b',r'채굴\s*난이도|mining difficulty',r'연간|annual',RECORD),
    ETF: (ASSET,r'ETF|상장지수펀드',r'연간|annual|calendar year',r'처음|첫|최초|first',FLOW),
}
PROOF = {
    TRANSFER: (CRYPTO,r'도박|자금세탁|불법송금|gambling|laundering',r'은행|금융기관|결제업체|bank|payment provider',r'제한|정지|중단|차단|restrict|suspend|block'),
    REPORT: (TAX,r'거래|고객|customer|transaction',r'사업자|거래소|중개|provider|exchange',r'수집|확인|보고|collect|report|identify'),
    BASKET: (HEAD[BASKET][0],HEAD[BASKET][1],r'달러|유로|위안|엔화|통화|dollar|euro|yuan|currency',r'\d+(?:\.\d+)?\s*%'),
    EMERGENCY: HEAD[EMERGENCY],
    BRIEFING: (HEAD[BRIEFING][0],HEAD[BRIEFING][2],r'평가|보고|판단|분석|브리핑|brief|found|assess|evidence|report'),
    SAFETY: (AI,HEAD[SAFETY][1],HEAD[SAFETY][2],r'\d+\s*[- ]?(?:시간|일|hours?|days?)'),
    PRIVACY: (HEAD[PRIVACY][0],HEAD[PRIVACY][1],HEAD[PRIVACY][2],r'업체|외부|제3자|협력사|third.party|vendor|partner|provider|with [A-Z]'),
    RESERVES: (ASSET,HEAD[RESERVES][1],HEAD[RESERVES][2],NUMBER,r'집계|보도|기준|자료|reported|data|according|tracker'),
    DEVELOPMENT: (ASSET,r'개발자|기여자|developers?|contributors?',r'프로젝트|코드|커밋|projects?|code|commits?',NUMBER),
    SUPPLY: (ASSET,HEAD[SUPPLY][3],TIME,NUMBER),
    CASH: (HEAD[CASH][0],r'유통|발행|circulation',r'중앙은행|은행권|통계|central bank|bank of',NUMBER),
    TRADE: (HEAD[TRADE][0],HEAD[TRADE][1],r'\d[\d,.]*\s*(?:억|조|만|달러|billion|million)',TIME+r'|분기|월|quarter'),
    JOBS: (HEAD[JOBS][0],HEAD[JOBS][2],r'정부|부처|노동부|고용부|기재부|정부안|government|ministry',r'예산|지원|투입|배정|편성|훈련|spend|train|allocat'),
    MINING: (HEAD[MINING][0],HEAD[MINING][1],TIME,r'\d+(?:\.\d+)?\s*%'),
    ETF: (ASSET,HEAD[ETF][1],r'현물|spot',FLOW,TIME+r'|20\d\d',NUMBER),
}

NOTES = {
    TRANSFER: '규제 당국과 제한 대상 거래를 명시한다. 의심 거래 제한을 전면 금지로 쓰지 않는다.',
    REPORT: '해당 지역, 대상 사업자, 수집 개시와 최초 보고 시점을 구분한다. 과거 법안 소개는 제외한다.',
    BASKET: '지수 산정 기관과 바뀐 통화 비중을 쓴다. 보유 외환이나 환율 변동으로 해석하지 않는다.',
    EMERGENCY: '행정기관이 실제 선포한 비상조치와 대응만 쓴다. 배후와 공격 수단은 추정하지 않는다.',
    BRIEFING: '평가를 공개한 당국과 보도 출처를 명시한다. 위협의 유무와 임박 여부를 혼동하지 않는다.',
    SAFETY: '법 적용 주체, 사고 기준과 신고 기한을 적고 법안과 시행을 구분한다.',
    PRIVACY: '공개한 기업명, 정보 범위와 상대방을 적고 제목 공유를 대화 전문 유출로 확대하지 않는다.',
    RESERVES: '집계처·기준일·보유량을 밝힌다. 압류 자산을 정부 매수로 표현하지 않는다.',
    DEVELOPMENT: '출처를 명시하고 개발 참여자 수와 코드 변경 건수를 구분한다. 가격 전망은 생략한다.',
    SUPPLY: '기관명과 기간, 순매수와 신규 발행량의 비교만 적는다. 이론상 공급량에는 가정을 밝힌다.',
    CASH: '통계 출처와 기간을 적고 지폐 유통액을 개인 인출액이나 뱅크런으로 단정하지 않는다.',
    TRADE: '기간과 교역 상대, 수지와 잠정 여부를 명시한다. 기존 전체 통계와 구분한다.',
    JOBS: '정부 예산의 대상과 계획 단계를 적는다. 훈련 참여자를 신규 채용 인원으로 계산하지 않는다.',
    MINING: '연간 최초 또는 기록적 변화와 집계처만 요약한다. 개별 조정과 연간 변동률을 구분한다.',
    ETF: '출시 후 첫 연간 전환에 한해 기간과 집계처를 밝힌다. 일간 수급과 가격 전망은 제외한다.',
}

TOPICS = {
    TRANSFER: ('은행','암호화폐','결제','송금','자금세탁','도박','규제'),
    REPORT: ('OECD','CARF','국세청','거래정보','과세','세무당국','암호자산'),
    BASKET: ('환율지수','통화바스켓','위안화','유로화','중앙은행','달러','원화'),
    EMERGENCY: ('사이버공격','비상사태','주방위군','사이버보안','해킹','전산망'),
    BRIEFING: ('정보당국','국방부','의회','드론','미사일','공습','군사시설'),
    SAFETY: ('인공지능','AI','안전사고','신고','개발사','규제'),
    PRIVACY: ('개인정보','위치정보','고객정보','대화','공유','사과','유출'),
    RESERVES: ('정부','보유량','국가별','준비금','보유','재무부'),
    DEVELOPMENT: ('개발자','오픈소스','코드','프로젝트','블록체인','네트워크'),
    SUPPLY: ('순매수','발행량','채굴량','반감기','공급량','채굴'),
    CASH: ('중앙은행','지폐','현금','유통액','은행','통계'),
    TRADE: ('산업통상부','무역수지','무역','반도체','수출','흑자','적자'),
    JOBS: ('정부','일자리','교육훈련','직업훈련','고용','예산'),
    MINING: ('채굴','난이도','해시레이트','채굴업체','멤풀스페이스'),
    ETF: ('현물','ETF','순유출','순유입','파사이드','자산운용사'),
}

LABELS = ('캐나다', '싱가포르', '쿠바', '뉴욕주', '버지니아주', '앤트로픽', '클로드', '시프트',
          '레이즈법', '핀볼드', '갤럭시리서치', '중국외환거래센터', '파사이드', '글래스노드', '멤풀스페이스')

# Distinct sources and different stages still pass the normal event comparison.
ACTORS = (r'중국|대중국|對中|China|Chinese',r'쿠바|Cuba',r'싱가포르|Singapore',r'홍콩|Hong Kong',
          r'캐나다|Canada|Canadian',r'뉴욕주|New York',r'버지니아|Virginia',
          r'앤트로픽|Anthropic',r'스트래티지|스트레티지|\bStrategy\b',r'비트코인|BTC|bitcoin',
          r'이더리움|\bETH\b|ethereum',r'XRP|엑스알피',r'일본|Japan')
DENIAL = re.compile(r'사실무근|미확정|철회|무산|무효|부결|(?:선포|공유|시행|확정|발표|적용|도입|동원|제출|매입|매수)(?:을|를)?\s*(?:취소|보류|하?지\s*않|되지\s*않|한 바 없)|\b(?:denies|cancelled|did not (?:declare|announce|implement))\b',re.I)


def match(text, patterns):
    return all(re.search(pattern, text, re.I) for pattern in patterns)


@lru_cache(maxsize=4096)
def scope(title):
    if not title or STOP.search(title) or DENIAL.search(title) or outside_coin_reason(title):
        return ''
    for kind, patterns in HEAD.items():
        if match(title, patterns):
            # Preserve the existing tax authority route and its original rollout.
            if kind == REPORT and institutional.scope(title) == institutional.TAX:
                return ''
            # A fact-led headline can have a secondary question, but a
            # hypothetical event must not be presented as a decision.
            if re.search(r'[?？]', title) and kind not in (DEVELOPMENT, JOBS):
                return ''
            return kind
    return ''


def evidence_reason(kind, title, parts, body):
    if outside_coin_reason(body):
        return '원문에 비지정 자산'
    if any(re.search(x,title,re.I) and not re.search(x,body,re.I) for x in ACTORS):
        return kind + ' 원문 주체 불일치'
    if kind in (RESERVES, SUPPLY, MINING, ETF) and not re.search(TIME, body, re.I):
        return kind + ' 집계 기간 누락'
    if kind in (ETF, MINING, DEVELOPMENT) and not re.search(RECORD, body, re.I):
        return kind + ' 원문 기록 근거 누락'
    if kind == SUPPLY and not re.search(COIN_SUPPLY, body, re.I):
        return '신규 공급 비교 근거 누락'
    for sentence, passage in parts:
        if not match(sentence, PROOF[kind][:2]) or DENIAL.search(passage):
            continue
        if match(passage, PROOF[kind]):
            return ''
    return kind + ' 원문 조치 또는 통계 근거 부족'


def caption_reason(kind, title, body, text):
    qualified = re.sub(r'대화 (?:전체|전문)(?:은|는|을|이)? 공유하지 않', '', text) if kind == PRIVACY else text
    if (outside_coin_reason(text) or DENIAL.search(qualified)
            or re.search(r'차트|가격\s*전망|목표가|시세|투자\s*추천|매수\s*적기|주가\s*급|평가손실', text)):
        return '비지정 자산·단순 시황 또는 미확정 내용'
    named = [actor for actor in ACTORS if re.search(actor, title, re.I)]
    if named and not any(re.search(actor, text, re.I) for actor in named):
        return '원문 주체 또는 지역 누락'
    if any(re.search(actor, text, re.I) and not re.search(actor, title + ' ' + body, re.I)
           for actor in ACTORS):
        return '원문에 없는 주체 또는 지역'
    if kind == BRIEFING and re.search(r'임박.{0,18}(?:않|없|안 해)|no evidence|not imminent', title+' '+body[:380], re.I):
        if not re.search(r'않|없|미확인|아니|안 해', text):
            return '위협 평가 부정 표현 누락'
    if kind == RESERVES and not re.search(r'집계|자료|기준|보도|따르면', text):
        return '보유량 집계 출처 또는 시점 필요'
    if kind == SUPPLY and not re.search(COIN_SUPPLY, text, re.I):
        return '신규 발행량 비교 생략'
    if kind == PRIVACY and re.search('대화 (?:전체|전문)', text) and not re.search('않|아니|제외', text):
        return '대화 정보 범위 과장 확인 필요'
    if kind == CASH and re.search(r'뱅크런\s*(?:발생|확정)|개인\s*인출액', text):
        return '공식 유통액과 개인 인출액 구분 필요'
    if kind == TRANSFER and re.search('전면 금지|모든 송금', text):
        return '거래 제한 범위 확인 필요'
    if kind in (SAFETY, BASKET, ETF, MINING, JOBS, TRADE, DEVELOPMENT, RESERVES, SUPPLY, CASH) and not re.search(NUMBER, text):
        return '근거 수치 누락'
    if kind == ETF and not match(text, (FLOW, r'현물', r'연간|한 해|20\d\d년')):
        return '현물 ETF 집계 기간 또는 수급 방향 누락'
    if kind == SAFETY:
        def deadlines(s):
            return set(re.findall(r'(\d+)\s*[- ]?(?:시간|hours?)', s, re.I))
        if not deadlines(text) <= deadlines(body):
            return '원문 신고 기한 불일치'
    if not match(text, PROOF[kind][:2]):
        return kind + ' 핵심 대상 누락'
    return ''


def announcement(title, summary):
    """Link annual milestones across feeds only with an explicit reporting year."""
    text = (title + ' ' + summary).replace('#', '')
    if re.search(r'정정|수정치|추정|전망|전환 전망|revis|correct|projected|forecast', text, re.I):
        return None
    years = set(re.findall(r'(?<!\d)(20\d\d)(?!\d)', text))
    if len(years) != 1:
        return None
    year = next(iter(years))
    if match(text, (HEAD[MINING][0], HEAD[MINING][1], r'연간|annual',
                    r'첫|처음|최초|first', r'하락|감소|declin|drop|fall|fell')):
        return MINING, year, 'first decrease'
    if not match(text, (r'현물|spot', r'ETF|상장지수펀드', r'연간|annual',
                        r'첫|처음|최초|first', r'미국|\bUS\b|U\.S\.|United States')):
        return None
    assets = [asset for asset, pat in (('BTC', r'비트코인|bitcoin|\bBTC\b'),
                                        ('ETH', r'이더리움|ethereum|\bETH\b'))
              if re.search(pat, text, re.I)]
    if len(assets) != 1 or re.search(r'순유입|net inflow|단일\s*상품|issuer', text, re.I):
        return None
    if re.search(r'순유출|net (?:outflow|withdrawal|sales)', text, re.I):
        return ETF, year, 'US', assets[0], 'first outflow'
    return None
