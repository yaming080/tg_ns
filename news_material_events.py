"""Editorial routes for enacted policy, published figures and concrete service changes.

A headline is only a lead. Require a reported action in a single sentence,
nearby support, and a caption preserving the relevant conditions. This module
never sends a post or overrides the source, freshness, asset or duplicate gates.
"""
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from functools import lru_cache
import re
from typing import NamedTuple

from news_dec26_scope import _all
from news_digital_policy import PLACES

ENABLED_AT = datetime(2026, 12, 31, 8, 40, tzinfo=timezone.utc)

QUOTE = '거래소 결제통화 전용 시장 개설'
BUDGET = '지자체 디지털화폐 사업의 집행 변경'
KIOSK = '가상자산 현금인출기 규제 시행'
PROBE = '가상자산 사업자 외환법 조사'
CAPACITY = '지정 네트워크의 처리 용량 변경 계획'
CUSTODY = '거래소의 고객 자산 보호 목적 내부 이전'
TAX = '정부의 국세 수입 실적 발표'
MALWARE = '보안업체가 확인한 가상자산 지갑 위협'
PMI = '공식 월간 구매관리자지수 발표'
LENDING = '시중은행의 가계대출 취급 기준 변경'
HOLDERS = '토큰화 주식 보유 지갑 수 변화'
SUPPORT = '서민 정책금융 지원 조건 변경'
GUIDANCE = '정부의 암호체계 전환 지침 발표'
STANDARD = '금융업권의 AI 결제 공동 기준 마련'
TRADE = '통상 규제 법률 서명 및 시행 조건'

DATE = (r'\d+\s*(?:월|일|분기|년)|이날|내년|새해|올해|'
        r'\b(?:20\d\d|Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+\d')
PERIOD = r'\d+\s*(?:월|분기|년)|연초|올해|지난해|\b(?:20\d\d|year|quarter|YTD|Q[1-4])\b'
REPORT = r'공식|발표|공개|밝[혔히힌힘]|전했|따르면|보고서|입장문|announc|confirm|statement|reported|according to'
CRYPTO = r'가상자산|가상화폐|암호화폐|디지털\s*자산|비트코인|crypto|bitcoin|digital assets?'
NETWORK = {
    'btc': r'비트코인(?!\s*캐시)|\b(?:Bitcoin(?! Cash)|BTC)\b',
    'eth': r'이더리움(?!\s*클래식)|\b(?:Ethereum(?! Classic)|ETH)\b',
    'xrpl': r'XRP\s*레저|리플\s*원장|\b(?:XRPL?|XRP Ledger)\b',
    'xlm': r'스텔라|\b(?:XLM|Stellar)\b', 'bnb': r'BNB\s*(?:체인|Chain)',
    'trx': r'트론|\b(?:TRX|Tron)\b', 'ada': r'카르다노|에이다|\b(?:ADA|Cardano)\b',
}
VENUES = {
    'upbit': r'업비트|\bUpbit\b', 'bithumb': r'빗썸|\bBithumb\b', 'coinone': r'코인원|\bCoinone\b',
    'korbit': r'코빗|\bKorbit\b', 'gopax': r'고팍스|\bGopax\b', 'coinbase': r'코인베이스|\bCoinbase\b',
    'binance': r'바이낸스|\bBinance\b', 'kraken': r'크라켄|\bKraken\b', 'hashkey': r'해시\s*키|\bHashKey\b',
    'coinswitch': r'코인스위치|\bCoinSwitch\b', 'bybit': r'바이비트|\bBybit\b',
}
VENUE = '|'.join(VENUES.values())
QUOTE_UNITS = {'usdt': r'테더|USDT', 'usdc': 'USDC', 'btc': r'비트코인|BTC'}
COUNTRIES = {**PLACES, 'cn': r'중국|(?<!\w)中(?![가-힣])|\bChina\b',
             'us': r'미국|(?<!\w)美(?![가-힣])|\b(?:US|U\.S\.|United States)\b'}
STATES = (r'미네소타|Minnesota', r'텍사스|Texas', r'뉴욕|New York', r'캘리포니아|California',
          r'플로리다|Florida', r'애리조나|Arizona', r'일리노이|Illinois', r'뉴저지|New Jersey')
MARKET = r'(?:테더|USDT|USDC|비트코인|BTC)\s*(?:전용\s*)?(?:마켓|시장|markets?)'
OPEN = r'개설|오픈|출범|신설|opens?|launch(?:es|ed)?'
LOCAL = r'(?:서울|부산|인천|대구|대전|광주|울산|세종|경기|제주|강원|전남|전북|경남|경북|충남|충북)(?:특별자치)?(?:시|도|지사)?|지자체|지방정부'
PROJECT = r'스테이블코인|디지털\s*화폐|예금토큰|CBDC|디지털\s*지역화폐'
RESEARCH = r'연구\s*용역|용역비|실증\s*사업|시범\s*사업|도입\s*연구'
CHANGE = r'중단|일시\s*정지|이월|재개|보류|전액\s*삭감|집행\s*중지'
ATM = r'(?:가상자산|암호화폐|비트코인|crypto|bitcoin)\s*(?:ATM|키오스크|현금인출기|kiosk)'
REMOVE = r'철거|운영\s*금지|폐쇄|remov(?:e|al)|shut down|operating ban'
FX = r'외환(?:관리)?법|외국환거래법|\bFEMA\b|foreign exchange (?:law|regulation|rule)'
INVESTIGATION = r'조사|수사|수사기관|prob(?:e|ing)|investigat'
THROUGHPUT = r'블록(?:당)?\s*(?:처리\s*)?용량|가스\s*(?:한도|상한)|block (?:gas limit|capacity|size)|gas limit'
RAISE = r'확대|상향|늘[리려]|높[이일]|인상|rais(?:e|ing)|increas|expan'
COLD = r'콜드\s*(?:월렛|지갑|스토리지)|cold (?:wallet|storage)'
MOVE = r'이동|이체|이전|옮[기겼긴]|transfer|mov(?:e|ing)|migrat'
NO_LOSS = (r'(?:고객|이용자|사용자).{0,22}(?:피해|손실|유출).{0,7}(?:없|아니|아님|발생하지)|'
           r'no (?:customer|user|client) (?:losses|funds (?:were )?(?:lost|stolen))')
REVENUE = r'국세\s*수입|국세.{0,15}걷[혀었]|세수\s*실적'
THREAT = r'악성\s*(?:코드|프로그램|앱)|멀웨어|malware|\bstealer\b'
DEVICE = r'아이폰|iPhone|iOS|맥OS|맥(?:에서|용|\s)|macOS|\bMacs?\b|안드로이드|Android|윈도우|Windows'
WALLET = r'지갑|복구\s*문구|시드\s*문구|\bwallets?\b|recovery phrase|seed phrase'
INDEX = r'구매\s*관리자\s*지수|PMI'
SECTOR = r'(?:비)?제조업|서비스업|manufacturing|services'
BANK = r'(?:국민|하나|신한|우리|농협|기업|카카오|토스|케이|부산|경남|광주|전북|제주)은행|KB국민|NH농협|시중은행'
LOAN = r'가계\s*대출|신용\s*대출|주택\s*담보대출|주담대|모기지|마이너스\s*통장|전세\s*대출'
ADJUST = r'완화|재개|해제|강화|축소|확대|중단|폐지|풀[기어린는]'
STOCKS = (r'토큰화(?:된)?\s*(?:미국\s*)?주식|tokeni[sz]ed (?:US )?(?:stock|equiti|shares?)|'
          r'tokens? representing shares')
WALLETS = r'(?:보유|보유한|담은)\s*(?:주소|지갑)|지갑\s*수|\b(?:wallets?|holders?|addresses)\b'
CREDIT_SCORE = r'신용(?:\s*점수|\s*평점)?(?:가|이|은|는)?\s*'
LOW_CREDIT = r'저신용|저소득|서민금융|취약\s*차주|햇살론|' + CREDIT_SCORE + '하위'
CREDIT_LIMIT = CREDIT_SCORE + r'(하위|상위)\s*(\d+(?:\.\d+)?)\s*(?:%|퍼센트)'
INCOME_LIMIT = (r'연\s*(?:간\s*)?소득(?:이|은|기준은)?\s*(?:(\d+)\s*천\s*)?(\d*)\s*만\s*원'
                r'\s*(이하|미만|이상|초과)')
GOV = r'금융위원회|금융위|금융당국|서민금융진흥원|정부|재정경제부|기획재정부'
AGENCY = r'국립표준기술연구소|국가안보국|미국\s*정부|연방정부|\b(?:NIST|NSA|CISA)\b|National (?:Security Agency|Institute of Standards)'
TRANSITION = r'암호\s*체계|양자\s*내성|암호(화)?\s*알고리즘|cryptograph|post.quantum'
PAYMENTS = r'여신(?:금융)?협회|카드업계|은행연합회|금융결제원|금융위원회|카드사'
AI = r'(?:인공지능(?:\(AI\))?|AI)\s*(?:에이전트|대리인)|에이전트\s*결제'
STANDARD_SET = r'공동\s*(?:기준|표준|규격)|공통\s*(?:기준|규격)|표준안'
TRADE_LAW = r'금지법|규제법|보안법|수입\s*금지|수출\s*통제|수입\s*제한'
SIGNED = r'서명(?!\s*(?:이\s*남|할|예정|예고|촉구|을?\s*앞두|을?\s*기다))|법률로\s*확정|공포했다'

NOISE = re.compile(
    r'협찬|보도자료\s*광고|광고성|경품|리워드|에어드롭|이벤트|증정|사전판매|수익률|상장|추천|시세|주가|시황|전망|예측|목표가|'
    r'차트|가능성|추측|추정|검토|논의|루머|미확인|확인되지|관측|미정|무산|오보|예상|[?？]|가격|'
    r'\b(?:sponsored|sponsor|presale|promo\w*|airdrop|giveaway|rewards?|listing|price|prediction\w*|forecast\w*|'
    r'target price|rumou?r\w*|may(?!\s+\d)|could|might|would|speculat\w*|unconfirmed|fake news|analysis|outlook)\b', re.I)
DENIAL = re.compile(
    r'사실무근|사실이\s*아니|하지\s*않|무산|가짜뉴스|취소했|부인했|철회했|루머|검토\s*중|'
    r'\b(?:did not|never|no plans?|hoax|false report|denied|unconfirmed|reportedly considering)\b', re.I)


class Rule(NamedTuple):
    title: tuple       # all headline conditions
    clause: tuple      # all in a single source sentence
    evidence: tuple    # supporting details in the same or adjacent sentences
    caption: tuple     # mandatory after translation
    tags: tuple
    note: str


RULES = {
    QUOTE: Rule(
        (VENUE, MARKET, OPEN), (VENUE, MARKET, OPEN), (DATE, REPORT), (VENUE, MARKET, OPEN, DATE),
        ('빗썸', '업비트', '거래소', '테더마켓', '테더', 'USDT', 'USDC', '스테이블코인', '이더리움', 'XRP'),
        '거래소·결제통화·개설 일시와 적용 범위만 전한다. 예정과 개설을 구분하고, 거래 이벤트와 수수료 혜택은 빼라.'),
    BUDGET: Rule(
        (LOCAL, PROJECT, RESEARCH, CHANGE), (LOCAL, PROJECT, RESEARCH), (CHANGE, r'의회|예산|입찰|공시|원|밝혔'),
        (LOCAL, PROJECT, RESEARCH, CHANGE),
        ('경기도', '서울시', '부산시', '제주도', '스테이블코인', '디지털화폐', '연구용역비', '연구용역', '예산', '명시이월', '시범사업'),
        '지자체의 용역·예산 집행 단계와 근거를 밝힌다. 이월과 삭감, 일시 중단과 발행 취소를 구분한다.'),
    KIOSK: Rule(
        (ATM, REMOVE, r'시행|기한|의무|금지|deadline|ban|must'), (ATM, REMOVE),
        (DATE, r'법|주정부|주법|의무|명령|required|prohibit|law|must|operators'), (ATM, REMOVE, DATE),
        ('미국', '미네소타주', '암호화폐', '가상자산', 'ATM', '현금인출기', '철거'),
        '관할, 시행일 또는 철거 기한, 적용 장소를 밝힌다. 기존 영업 금지와 신규 철거 의무를 구분한다.'),
    PROBE: Rule(
        (VENUE + r'|가상자산\s*거래소|crypto exchange', FX, INVESTIGATION),
        (FX, INVESTIGATION), (CRYPTO, r'당국|집행국|수사기관|국회|regulator|authorit|government|parliament'),
        (FX, INVESTIGATION, CRYPTO, r'여부|의혹|혐의|조사\s*중'),
        ('인도', '코인스위치', '외환관리법', '외환법', '거래소', '가상자산', '암호화폐', '조사'),
        '조사 주체와 공개 사실, 의혹 단계와 사업자 반론을 반드시 명시한다. 조사 대상 거래액을 손실액·위반 확정액으로 쓰지 않는다.'),
    CAPACITY: Rule(
        (THROUGHPUT, RAISE, r'로드맵|내년|분기|계획|가스\s*한도|roadmap|gas limit'),
        (THROUGHPUT, RAISE), (r'\d', r'로드맵|공식|제안서|개발진|roadmap|developer|official'),
        (THROUGHPUT, RAISE, r'계획|발표|로드맵|제안|방침|예정'),
        ('BNB체인', '이더리움', 'XRP레저', '카르다노', '트론', '스텔라', '로드맵', '가스한도', '블록', '네트워크', '처리용량'),
        '공식 로드맵의 네트워크와 처리 용량, 변경 일정만 전한다. 계획을 이미 달성한 성능으로 쓰지 말고 시세·목표가·기대효과는 제외한다.'),
    CUSTODY: Rule(
        (VENUE, MOVE, NO_LOSS + r'|콜드\s*월렛|cold wallet', r'보안|고객|양자|security|quantum|customer'),
        (VENUE, COLD, MOVE), (NO_LOSS, REPORT), (VENUE, COLD, MOVE, NO_LOSS, r'설명|밝[혀힘혔]|발표|따르면'),
        ('해시키', '거래소', '콜드월렛', '이더리움', '내부이전', '보안', '양자컴퓨터', '고객자산'),
        '거래소의 공식 설명으로 귀속한다. 보안 목적 내부 이전과 고객 유출 부인을 함께 전하고, 추정 지갑 잔액·순유출 통계나 매도설은 빼라.'),
    TAX: Rule(
        (REVENUE, r'\d+\s*월', r'\d+(?:\.\d+)?\s*(?:조|억|%)'), (REVENUE, r'\d+\s*월', r'\d+(?:\.\d+)?\s*(?:조|억)'),
        (r'기획재정부|재정경제부|기재부|재경부|국세청|재무부', REPORT), (REVENUE, r'\d+\s*월', r'(?:조|억|만)\s*원'),
        ('재정경제부', '기획재정부', '국세청', '국세수입', '국세', '법인세', '소득세', '부가가치세', '세수'),
        '정부 발표 기관, 집계 월, 국세 수입과 전년 대비 변화를 쓴다. 누계와 당월을 구분하고 추경 예상치와 실적을 혼동하지 않는다.'),
    MALWARE: Rule(
        (THREAT, DEVICE, CRYPTO + '|' + WALLET, r'사칭|탈취|감염|숨[긴겨]|steal|infect|disguis|targets?'),
        (WALLET, r'암호화폐|가상자산|탈취|노리|노린|복구|crypto|recovery|steal'),
        (THREAT, DEVICE, r'보안\s*(?:업체|회사|기업|연구)|보고서|발견|security firm|researchers?|threat labs|reported|discovered'),
        (DEVICE, THREAT, WALLET, r'발견|분석|경고|발표|따르면|밝힘'),
        ('아이폰', '아이베리파이', '잼프', '맥', '맥OS', '크롬', '안드로이드', '윈도우', '암호화폐', '지갑', '악성코드', '보안'),
        '새로 발견된 위협을 보고한 보안업체, 플랫폼, 대상과 피해 확인 범위만 전한다. 공격 절차·실행 명령·링크·누적 피해 재집계는 쓰지 않는다.'),
    PMI: Rule(
        (SECTOR, INDEX, r'\d+\s*월|\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\b', r'\d{2}(?:\.\d)?'),
        (SECTOR, INDEX, r'\d{2}(?:\.\d)?'), (r'통계국|통계청|통계부|통계원|statistics bureau|bureau of statistics|statistics office', REPORT),
        (SECTOR, INDEX, r'\d+\s*월', r'\d{2}(?:\.\d)?'),
        ('중국', '미국', '일본', '국가통계국', '통계청', '제조업', '비제조업', '서비스업', '구매관리자지수', 'PMI'),
        '발표기관, 국가, 해당 월과 부문, 실제 발표 수치를 넣는다. 전월치·예상치와 구분하고 지수의 포인트를 퍼센트로 쓰지 않는다.'),
    LENDING: Rule(
        (BANK, r'대출|모기지', ADJUST), (BANK, LOAN, ADJUST), (DATE, r'한도|보증|보험|대상|조건|차주'),
        (BANK, LOAN, ADJUST, DATE),
        ('KB국민은행', '국민은행', '하나은행', '우리은행', '신한은행', '농협은행', '가계대출', '신용대출', '주택담보대출', '마이너스통장'),
        '해당 은행별로 바뀌는 대출의 대상·한도나 보증, 시행 날짜를 구분한다. 단순 대출 금리 비교나 상품 권유는 제외한다.'),
    HOLDERS: Rule(
        (STOCKS, WALLETS, PERIOD, r'\d+(?:\.\d+)?\s*(?:만|배|명|개|x|million|thousand)'),
        (STOCKS, r'지갑|주소|wallets?|addresses', r'\d'), (r'집계|통계|데이터|according to|data|report', PERIOD),
        (STOCKS, r'주소|지갑', PERIOD, r'집계|기준|따르면|보고서|발표'),
        ('토큰화', '주식', '지갑', '주소', '토큰터미널', '블록체인', '온체인', '보유지갑'),
        '집계 기관, 토큰화 주식 보유 지갑 수와 기간을 전한다. 고유 투자자나 이용자 수로 단정하지 않고 가격과 수익률은 쓰지 않는다.'),
    SUPPORT: Rule(
        (LOW_CREDIT, r'대출|햇살론|정책금융', r'\d+(?:\.\d+)?%|한도|상환|금리|이자'),
        (GOV, LOW_CREDIT, r'지원|출시|도입|시행|신설|개편|변경'), (DATE, r'대출|금리|상환|정책금융|크레딧'),
        (GOV, LOW_CREDIT, r'대출|정책금융|햇살론', DATE),
        ('금융위원회', '금융위', '서민금융진흥원', '정책대출', '정책금융', '저신용자', '신용평점', '신용점수', '연소득',
         '햇살론', '민생지킴크레딧', '서민금융', '금리'),
        '지원 기관과 시행 시점, 자격, 금리와 한도를 명시한다. 같은 상품에 신용 등급과 연소득 요건이 함께 나오면 '
        '하위 비율과 소득 상한을 모두 쓴다. 최초 금액, 성실 상환 기간, 추가 대출 조건을 분리한다.'),
    GUIDANCE: Rule(
        (AGENCY, TRANSITION, r'지침|전환|공개|권고|names?|identifies|guidance|advisory'),
        (AGENCY, r'성명|지침|권고|공개|발표|statement|notice|guidance|advisory|announc'),
        (TRANSITION, r'전환|권고|폐지|유예|기한|phas(?:e|ing) out|transition|migrat|move away|post.quantum'),
        (AGENCY, TRANSITION, r'공동성명|지침|권고|전환'),
        ('미국', '국립표준기술연구소', 'NIST', '국가안보국', '양자내성암호', '보안', '암호체계'),
        '정부의 공개된 방어 지침, 발행기관, 전환 대상과 일정만 요약한다. 기술적 공격 설명과 코인 위기 추측은 제외한다.'),
    STANDARD: Rule(
        (PAYMENTS, AI, r'결제', STANDARD_SET, r'수립|마련|제정|도입|추진|개발'), (AI, r'결제', STANDARD_SET),
        (PAYMENTS, r'계획|발표|밝혔|신년사|방침|추진|연설|하겠습니다'), (PAYMENTS, AI, r'결제', STANDARD_SET),
        ('여신금융협회', '여신협회', '은행연합회', '금융결제원', '카드업계', 'AI에이전트', '결제', '공동기준', '스테이블코인'),
        '협회·금융당국의 공동 기준 추진 계획을 발언자에게 귀속한다. 인프라 검증과 실제 서비스 시행을 구별한다.'),
    TRADE: Rule(
        (TRADE_LAW, SIGNED, r'수입|수출|관세|무역|판매\s*금지', r'대통령|트럼프|백악관|정부'),
        (r'대통령|총리|백악관|정부', TRADE_LAW, SIGNED), (r'수입|수출|금지|시장\s*진입|관세|제한',),
        (TRADE_LAW, SIGNED, r'수입|수출|관세|규제|시장\s*진입'),
        ('미국', '중국', '트럼프', '백악관', '관세', '정련구리', '포고문', '수입규제', '수출통제', '자동차', '반도체', '수출', '수입'),
        '서명한 법의 대상과 설계·제조 조건, 예외 승인과 시행 유예를 보존한다. 다른 포고문의 관세율과 발효일을 법 적용일과 섞지 않는다.'),
}
NOTES = {kind: rule.note for kind, rule in RULES.items()}
TOPICS = {kind: rule.tags for kind, rule in RULES.items()}


def _has(pattern, text):
    return bool(re.search(pattern, text, re.I))


def _unique(text, patterns):
    names = [key for key, pattern in patterns.items() if _has(pattern, text)]
    return names[0] if len(names) == 1 else ''


def _quote_unit(text):
    market = re.search(MARKET, text, re.I)
    return _unique(market[0], QUOTE_UNITS) if market else ''


@lru_cache(maxsize=2048)
def scope(title):
    if not title or NOISE.search(title) or DENIAL.search(title):
        return ''
    for kind, rule in RULES.items():
        if not _all(title, *rule.title):
            continue
        if kind == QUOTE and _has(r'거래쌍|거래\s*페어|신규\s*종목|[/_-](?:USDT|USDC|BTC)|trading pair', title):
            continue
        if kind == CAPACITY:
            if not _unique(title, NETWORK) or _has(r'수수료|시총|가스비|fees?', title):
                continue
        if kind == HOLDERS and not _has(r'늘|증가|감소|돌파|달해|기록|grow|surge|rise|climb|reach|jump', title):
            continue
        if kind == MALWARE and _has(r'누적|추가\s*피해|피해액|ongoing|additional losses|more stolen', title):
            continue
        return kind
    return ''


def _month(text):
    m = re.search(r'(?<!\d)(1[0-2]|0?[1-9])\s*월', text)
    if m:
        return int(m[1])
    months = ('january', 'february', 'march', 'april', 'may', 'june', 'july', 'august',
              'september', 'october', 'november', 'december')
    m = re.search(r'\b(' + '|'.join(month + '|' + month[:3] for month in months) + r')\b', text, re.I)
    return next((i for i, month in enumerate(months, 1) if month.startswith(m[1].lower())), None) if m else None


def _index(text):
    # The release level, not the change in points or another sector.
    match = re.search(r'(?:PMI|구매\s*관리자\s*지수)(?:\s*\(PMI\))?[^\d\n]{0,13}'
                      r'(\d{2}(?:\.\d+)?)(?![\d.%]|월)', text, re.I)
    return Decimal(match[1]) if match else None


def _holders(text):
    return {Decimal(value) * {'million': 1000000, '만': 10000, 'k': 1000, 'thousand': 1000, '': 1}[unit.lower()]
            for value, unit in re.findall(r'(?<![\d.])(\d+(?:\.\d+)?)\s*(million|만|k|thousand)?\s*'
                                          r'(?=wallets?\b|holders?\b|addresses\b|개|지갑|주소)',
                                          text.replace(',', ''), re.I)}


def _sector(text):
    match = re.search(r'비제조업|non.manufacturing|서비스업|services|제조업|manufacturing', text, re.I)
    if not match:
        return ''
    if _has(r'비제조업|non.manufacturing', match[0]):
        return 'non-manufacturing'
    return 'services' if _has(r'서비스업|services', match[0]) else 'manufacturing'


def _same_subject(kind, title, text):
    if kind == CAPACITY:
        name = _unique(title, NETWORK)
        return bool(name and _has(NETWORK[name], text))
    if kind in (PMI, TAX):
        if _month(title) and _month(title) != _month(text):
            return False
        if kind == PMI:
            country = _unique(title, COUNTRIES)
            return (_index(title) is not None and _index(text) == _index(title)
                    and _sector(title) == _sector(text) and (not country or _has(COUNTRIES[country], text)))
    if kind == HOLDERS:
        counts = _holders(title)
        return not counts or bool(counts & _holders(text))
    if kind in (QUOTE, CUSTODY, PROBE):
        if kind == QUOTE and _quote_unit(title) != _quote_unit(text):
            return False
        return all(_has(name, text) for name in VENUES.values() if _has(name, title))
    if kind == KIOSK:
        return all(_has(place, text) for place in STATES if _has(place, title))
    if kind == BUDGET:
        return any(_has(place, text) for place in re.findall(LOCAL, title))
    if kind == LENDING:
        banks = re.findall(BANK, title)
        return all(bank in text for bank in banks if bank != '시중은행')
    if kind == MALWARE:
        return all(_has(platform, text) for platform in PLATFORMS if _has(platform, title))
    return True


PLATFORMS = (r'아이폰|iPhone|iOS', r'맥OS|맥(?:에서|용|\s)|macOS|\bMacs?\b',
             r'안드로이드|Android', r'윈도우|Windows')


def evidence_reason(kind, title, body, parts, period_conflict):
    rule = RULES[kind]
    for line, passage in parts:
        if not _all(line, *rule.clause) or DENIAL.search(line) or period_conflict(title, passage):
            continue
        if not _all(passage, *rule.evidence):
            continue
        if not _same_subject(kind, title, line if kind in (PMI, TAX) else passage):
            continue
        if kind == QUOTE and not _has(r'거래소|전용|가상자산|암호화폐|exchange|crypto', passage):
            continue
        if kind == PROBE and not _has(r'혐의|위반|의혹|alleg|violat', passage):
            continue
        if kind == SUPPORT and not _has(r'\d+(?:\.\d+)?%|\d+\s*만\s*원', passage):
            continue
        if kind == CUSTODY and not _has(r'양자|대비|내부|보안|internal|secur|quantum', passage):
            continue
        return ''
    return kind + ' 원문에서 주체·공식 근거·실제 변경 내용 확인 필요'


def _loan_limits(text):
    scores = {(direction, Decimal(rate)) for direction, rate in re.findall(CREDIT_LIMIT, text)}
    amounts = {(int(thousand or 0) * 1000 + int(rest or 0), bound)
               for thousand, rest, bound in re.findall(INCOME_LIMIT, text.replace(',', ''))
               if (thousand or rest) and len(thousand + rest) <= 9}
    return scores, amounts


def _loan_conditions_missing(body, text):
    # A round-up may mention other loans. Pair thresholds only when
    # the source gives both eligibility conditions in the same sentence.
    pairs = set()
    for sentence in re.split(r'(?<=[.!?])\s+|\n+', body):
        scores, amounts = _loan_limits(sentence)
        if len(scores) == len(amounts) == 1:
            pairs.add((next(iter(scores)), next(iter(amounts))))
    if not pairs:
        return False
    scores, amounts = _loan_limits(text.replace('#', ''))
    return not any(score in scores and amount in amounts for score, amount in pairs)


def caption_reason(kind, title, body, text):
    rule = RULES[kind]
    if not _all(text, *rule.caption) or not _same_subject(kind, title, text):
        return kind + ' 요약에서 주체·측정값·조치 확인 필요'
    if kind in (SUPPORT, TRADE):
        def percentages(value):
            return {Decimal(num) for num in re.findall(r'(\d+(?:\.\d+)?)\s*(?:%|퍼센트)', value)}
        if percentages(text) - percentages(title + ' ' + body):
            return '발표 자료에 없는 금리·적용 비율'
    if kind == QUOTE and _has(r'리워드|경품|이벤트|증정|수수료\s*혜택|보상|참여\s*신청', text):
        return '전용 시장 개설 소식에 홍보 문구 포함'
    if kind == BUDGET and _has(r'발행\s*(?:확정|취소)|사업\s*폐지|영구\s*중단', text):
        return '연구용역 집행 변경을 사업 확정·취소로 단정'
    if kind == PROBE and _has(r'위반\s*확정|확정\s*판결|유죄|과징금\s*부과|손실액|피해액', text):
        return '조사 진행과 처분·피해액 구분 필요'
    if kind == CAPACITY and _has(r'달성|이미\s*적용|적용\s*완료|가동\s*완료|가격|목표주가', text):
        return '기술 계획을 실적이나 가격 전망으로 표현'
    if kind == CUSTODY and _has(r'순유출|보유량|고래|매도설', text):
        return '공식 입장과 추정 지갑 흐름 구분 필요'
    if kind == TAX and _has(r'누계|누적|월까지', title + body[:230]) and not _has(r'누계|누적|월까지|[~∼-]\s*\d+월', text):
        return '당월과 누계 구분 필요'
    if kind == MALWARE and _has(r'https?://|명령어|실행\s*명령|코드\s*입력|악성\s*주소', text):
        return '지갑 보안 경고에 실행 방법 또는 외부 주소 포함'
    if kind == HOLDERS:
        if not _holders(body) & _holders(text) or _has(r'(?:만|억|\d)\s*명|수익률|시세', text):
            return '지갑 수, 이용자 수 또는 수익률 혼동'
    if kind == SUPPORT and _loan_conditions_missing(body, text):
        return '같은 정책대출의 신용점수 구간과 연소득 기준을 함께 확인해야 함'
    if kind == SUPPORT and _has(r'성실.{0,14}(?:상환|갚).{0,16}추가', body):
        if not _all(text, r'상환|갚', r'추가', r'\d+\s*개월', r'\d+\s*만\s*원'):
            return '최초 한도와 성실상환 후 추가 대출 조건 확인 필요'
        term = re.search(r'(\d+)\s*개월.{0,16}성실.{0,12}(?:상환|갚).{0,16}추가', body)
        if term and not _has(r'(?<!\d)' + term[1] + r'\s*개월', text):
            return '성실상환 기간 불일치'
    if kind == STANDARD and (not _has(r'계획|방침|추진|예정|하겠다|할\s*것', text)
                             or _has(r'제정\s*완료|정식\s*시행|가동\s*개시', text)):
        return '결제 공동 기준의 추진 단계 확인 필요'
    if kind == TRADE:
        for constraint in (r'유예', r'면제|예외', r'주로\s*(?:설계|제조)', r'별도.{0,6}포고문'):
            if _has(constraint, body) and not _has(constraint, text):
                return '통상 규제의 적용 범위·유예·예외 조건 확인 필요'
    return ''


def _market_day(text, when):
    match = re.search(r'(?:(?:(20\d\d)년|내년|올해)\s*)?(?:(\d{1,2})\s*월|내달|다음\s*달|이달)\s*(\d{1,2})\s*일', text)
    if not match:
        return None
    now = when.astimezone(timezone(timedelta(hours=9)))
    year = int(match[1]) if match[1] else now.year
    if '내년' in match[0]:
        year += 1
    if match[2]:
        month = int(match[2])
        if not match[1] and month == 1 and now.month == 12 and '내년' not in match[0] and '올해' not in match[0]:
            year += 1
    else:
        month = now.month + int('이달' not in match[0])
        if month > 12:
            year, month = year + 1, 1
    try:
        return date(year, month, int(match[3]))
    except ValueError:
        return None


@lru_cache(maxsize=2048)
def market_opening(title, summary, when):
    """Only a named venue, quote currency, full opening day and same stage."""
    if not when or not title or not _has(MARKET, title):
        return None
    lead = title.replace('#', '')
    if scope(lead) != QUOTE or _has(r'변경|연기|취소|확대|중단|재개|철회|정정|delayed|cancel', lead):
        return None
    venue = _unique(lead, VENUES)
    unit = _quote_unit(lead)
    day = _market_day(lead, when)
    if not day:
        for sentence in re.split(r'\n|(?<=다\.)\s+', summary.replace('#', '')[:650]):
            if _all(sentence, MARKET, OPEN):
                day = _market_day(sentence, when)
                if day:
                    break
    if venue and unit and day:
        live = _has(r'정식\s*개시|개설했|오픈했|거래\s*시작|개설\s*완료|launched|went live', lead)
        return QUOTE, venue, unit, day, live
    return None


def announcement(lead, year):
    # Avoid broad keys for investigations, proposals, or shared platforms.
    if not year or not _has(INDEX, lead) or not _month(lead) or _index(lead) is None:
        return None
    if _has(r'민간|차이신|Caixin|예비|속보치|잠정|수정치|flash|preliminary|revised', lead):
        return None
    country, sector = _unique(lead, COUNTRIES), _sector(lead)
    if country and sector:
        return PMI, country, sector, year, _month(lead), str(_index(lead).normalize())
    return None
