"""Evidence-based notices about financial institutions, policy and service changes.

A headline only admits a candidate for review. Match the actor and action in
the article, then validate the edited claim before the usual fact, channel,
image and delivery checks. No URL, article ID or historical post is approved.
"""
from datetime import datetime, timezone, timedelta
from functools import lru_cache
import re

from news_dec26_scope import _all
from news_material_events import (
    BANK, COLD, COUNTRIES, CRYPTO, DATE, DENIAL, MOVE, NETWORK, NOISE, REPORT,
    Rule, VENUES,
)

ENABLED_AT = datetime(2026, 12, 31, 14, 30, tzinfo=timezone.utc)

INQUIRY = '법원의 가상자산 재산조회 규칙안'
DEFERRAL = '감독당국의 송금 제한 시행일 변경'
INCIDENT = '거래소의 고객 정보 영향 공지'
PROTECTION = '거래소의 수탁 보안 강화'
REVIEW = '의회 위원회의 디지털자산 세제 영향평가 권고'
NODES = '지정 네트워크의 운영자 필수 업데이트 기한'
FX = '외환당국의 시장안정 실적 공시'
FUEL = '정부의 석유 공급가격 상한 결정'
ACCESS = '은행의 모바일뱅킹 기기 보호 조치'
SUNSET = '지정 자산 지갑의 지원 종료 공지'
CREDIT = '은행권의 신용대출 취급 제한 조정'
REBUTTAL = '주요 인사의 보도 내용에 대한 공개 반박'
APPEAL = '금융감독기관의 파생상품 결정 불복 입장'
MIGRATION = '거래소의 핫월렛 복구 이전 공지'
ONLENDING = '은행권 협업 정책대출 추진'
GUARANTEE = '주택금융기관의 정비사업 보증 신설 계획'
PAYMENTS = '결제사업자의 가맹점 이용 실적'

EXCHANGES = {**VENUES, 'mexc': r'\bMEXC\b|엠이엑스씨|멕스씨',
             'gate': r'\bGate(?:\.io)?\b|게이트(?:아이오)?',
             'cryptocom': r'\bCrypto\.com\b|크립토\s*닷컴',
             'okx': r'\bOKX\b|오케이엑스', 'bitget': r'\bBitget\b|비트겟'}
EXCHANGE = '|'.join(EXCHANGES.values())
OFFICES = {
    'fincen': r'FinCEN|금융범죄단속(?:망|네트워크)',
    'fsc': r'금융위(?:원회)?|\bFSC\b', 'fiu': r'금융정보분석원|\bFIU\b',
    'cftc': r'상품선물거래위원회|CFTC', 'sec': r'증권거래위원회|\bSEC\b',
    'fca': r'금융행위감독청|\bFCA\b', 'ofac': r'해외자산통제국|OFAC',
}
OFFICE = '|'.join(OFFICES.values())
SPEAKERS = {
    'scaramucci': r'스카라무치|Scaramucci', 'saylor': r'세일러|Saylor',
    'armstrong': r'브라이언\s*암스트롱|Brian Armstrong',
    'garlinghouse': r'갈링하우스|Garlinghouse', 'sun': r'저스틴\s*선|Justin Sun',
    'teng': r'리처드\s*텅|Richard Teng', 'musk': r'일론\s*머스크|Elon Musk',
    'cramer': r'짐\s*크레이머|Jim Cramer', 'cz': r'자오창펑|창펑자오|\bCZ\b',
}
SPEAKER = '|'.join(SPEAKERS.values())
MEDIA = {
    'wsj': r'월스트리트\s*저널|Wall Street Journal|\bWSJ\b',
    'bloomberg': r'블룸버그|Bloomberg', 'ft': r'파이낸셜타임스|Financial Times|\bFT\b',
    'reuters': r'로이터|Reuters', 'nyt': r'뉴욕타임스|New York Times|\bNYT\b',
}
REPLY_TARGET = {**SPEAKERS, **MEDIA}
CHAINS = '|'.join(NETWORK.values())
PROPOSAL = r'개정안|입법예고|추진|제안|propos|draft|consultation'
COURT = r'법원|재판소|court|judiciary'
DEBT = r'채무자|강제집행|debtor|civil enforcement'
TRACE = r'재산\s*조회|조회|추적|trace|inquir|information about|look into|access to'
DEFERRAL_ACT = r'유예|연기|미뤘|미루|늦추|연장|extension|extend|postpon|delay|reprieve'
TRANSFER = r'송금|이체|transfer|transmittal|remittance'
LIMIT = r'금지|제한|차단|제재|ban\b|restrict|prohibit|sanction'
TIME = DATE + r'|내일|다음\s*달|\d+[- ]days?|\d+[./]\d+'
DATA = r'(?:회원|이용자|고객|거래)\s*(?:정보|데이터|내역)|(?:customer|user|client|transaction)\s+(?:data|information|records?)'
SECURITY = r'보안\s*(?:문제|사고|침해)|정보\s*유출|해킹|security incident|cyberattack|breach|data exposure'
AFFECTED = r'영향|통지|연락|알림|통보|유출|노출|affect|impact|notifi|contact|expos'
POSSIBLE = r'가능성|우려|수\s*있|잠재|potential|possible|may|might|could'
QUANTUM = r'양자[ -]*(?:내성|컴퓨|보안)|quantum'
STORAGE = COLD + r'|수탁|커스터디|custody'
UPGRADE = r'강화|개선|고도화|도입|적용|업데이트|업그레이드|upgrad|improv|strengthen|implement|migrat'
PANEL = r'의회|국회|재정위원회|상임위|parliament|congressional|finance committee'
TAX = r'과세|세제|세율|원천징수|소득세|세금|\btax(?:es|ation)?\b|\bTDS\b'
ASSESS = r'검토|평가|재검토|영향\s*조사|분석|review|assess|study|reexamine|evaluate'
REQUEST = r'권고|제안|요청|촉구|urge|ask|recommend|call(?:s|ed)? for'
NODE = r'노드|\bnodes?\b'
OPERATOR = r'운영자|운영사|운영진|operators?|validators?'
MANDATE = r'필수|의무|기한|마감|완료\s*요청|mandatory|deadline|must|required'
FX_AUTH = r'외환\s*당국|한국은행|기획재정부|재정경제부'
FX_TRADE = r'순매[수도]|순매입|사들였|팔았'
QUARTER = r'[1-4]\s*분기|Q[1-4]'
FUEL_TYPE = r'휘발유|등유|경유|석유제품'
CAP = r'최고\s*가격|가격\s*상한|상한제'
DECISION = r'해제|동결|인하|인상|폐지|유지|재도입|시행|연장|변경'
DEVICE = r'휴대(?:전화|폰)|단말기|기기|스마트폰'
LOGIN = r'로그인|접속|모바일뱅킹'
WALLET = r'월렛|지갑|\bwallets?\b'
CLOSE = r'종료|중단|폐쇄|shut(?:ting)? down|closures?|discontinu|cease|wind(?:ing)? down|end(?:ing|s)? (?:operations|support)'
LOAN = r'신용\s*대출|마이너스\s*통장'
RELAX = r'완화|확대|해제|재개|풀기|푼다|풀기로|증액|축소|강화'
REBUT = r'반박|일축|반론|이의\s*제기|reject|dismiss|rebuts?|push(?:es|ed)? back|disputes?|refut'
PERP = r'무기한\s*(?:선물|계약|파생)|perpetual'
APPEAL_ACT = r'항고|항소|불복|appeal|second circuit'
HOT = r'핫\s*(?:월렛|지갑)|hot wallets?'
REPAIR = r'보안|복구|인프라|안전|정비|교체|restor|recover|secur|infrastructure'
PLAN = r'추진|준비|예정|계획|목표|방침|신설할|도입할|하기로|밝힘'
HOUSING_AGENCIES = {'hf': r'주택금융공사|주금공', 'hug': r'주택도시보증공사|\bHUG\b'}
HOUSING = '|'.join(HOUSING_AGENCIES.values())
PROJECT = r'재개발|재건축|정비사업'
MERCHANT = r'가맹점\s*결제(?:액|금액|건수|규모)|merchant (?:payment|transaction)s?(?: volume)?'
PROVIDERS = {**EXCHANGES, 'paypal': r'페이팔|PayPal', 'stripe': r'스트라이프|Stripe'}
PAY_PROVIDER = '|'.join(PROVIDERS.values())
PERIOD = r'\d+\s*(?:월|분기|년)|전년|year.on.year|quarter|\b20\d\d\b'
PERCENT = r'\d+(?:\.\d+)?\s*%'
RULES = {
    INQUIRY: Rule((COURT, CRYPTO, DEBT, TRACE), (COURT, CRYPTO, TRACE), (DEBT, PROPOSAL),
                  (COURT, CRYPTO, TRACE, PROPOSAL),
                  ('법원행정처', '법원', '채무자', '가상자산', '예치금', '재산조회', '입법예고'),
                  '법원 규칙 개정의 제안 단계다. 예치금별 기준과 가상자산의 조회 요건은 구분한다.'),
    DEFERRAL: Rule((OFFICE, EXCHANGE, TRANSFER, DEFERRAL_ACT), (OFFICE, EXCHANGE, DEFERRAL_ACT),
                   (TRANSFER, LIMIT, TIME), (OFFICE, EXCHANGE, TRANSFER, LIMIT, DEFERRAL_ACT, TIME),
                   ('금융범죄단속네트워크', 'FinCEN', '송금', '시행일', '금융위원회', '금융정보분석원'),
                   '시행일과 제한 대상만 전달한다. 시행 유예를 제재 철회나 이미 시행된 금지로 바꾸지 않는다.'),
    INCIDENT: Rule((EXCHANGE, SECURITY, DATA), (EXCHANGE, SECURITY), (DATA, AFFECTED),
                   (EXCHANGE, DATA, AFFECTED), ('보안사고', '고객정보', '거래정보', '거래내역', '개인정보', '보안'),
                   '회사 통지로 정보 영향 가능성이 확인된 경우 그 범위와 안내를 보도한다. 유출·자금 손실로 단정하지 않는다.'),
    PROTECTION: Rule((EXCHANGE, STORAGE, QUANTUM, UPGRADE), (EXCHANGE, STORAGE, QUANTUM),
                     (UPGRADE, REPORT + r'|작업|진행|착수|working on'), (EXCHANGE, STORAGE, QUANTUM, UPGRADE),
                     ('수탁', '양자내성', '양자컴퓨터', '콜드월렛', '콜드스토리지', '보안'),
                     '고객 자산 보호 조치와 진행 단계를 전달한다. 가입자·준비금 지표나 홍보는 생략한다.'),
    REVIEW: Rule((PANEL, CRYPTO, TAX, ASSESS), (PANEL, TAX, ASSESS), (REQUEST, CRYPTO),
                 (PANEL, TAX, ASSESS, REQUEST, CRYPTO), ('의회', '재정위원회', '가상자산', '암호화폐', '소득세', '원천징수'),
                 '위원회가 권고한 세제 영향 평가다. 거래 차익 과세와 원천징수 기준을 구분하고 배경 피해액은 뺀다.'),
    NODES: Rule((CHAINS, NODE, MANDATE, UPGRADE), (NODE, OPERATOR, UPGRADE), (TIME, MANDATE),
                (NODE, OPERATOR, UPGRADE, TIME, MANDATE), ('노드', '운영자', '업그레이드', '업데이트', '메인넷'),
                '운영자의 필수 업데이트 기한은 운영 공지다. 후속 표결이 필요한 기능을 구분한다. 전체 네트워크 중단이나 보유자 행동으로 확대하지 않는다.'),
    FX: Rule((FX_AUTH, QUARTER, FX_TRADE), (FX_AUTH, FX_TRADE, r'달러'), (QUARTER, r'공개|실적|안정|발표|따르면'),
             (FX_AUTH, QUARTER, r'순매[수도]|순매입', r'달러'), ('한국은행', '외환당국', '외환시장', '순매수', '순매도'),
             '한국 외환당국이 공시한 분기별 시장안정 조치의 순매매 방향과 금액에 집중한다. 시세 예측은 생략한다.'),
    FUEL: Rule((FUEL_TYPE, CAP, DECISION), (FUEL_TYPE, CAP, DECISION), (r'정부|산업부|산업통상|당국', TIME),
               (FUEL_TYPE, CAP, DECISION), ('산업통상부', '산업부', '휘발유', '경유', '등유', '최고가격제'),
               '당국이 정한 공급가격 상한 적용 품목과 시행일이다. 주유소 판매가나 전망과 구분한다.'),
    ACCESS: Rule((BANK, DEVICE, LOGIN, r'등록|제한|차단'), (BANK, DEVICE, LOGIN), (r'등록|제한|차단', r'도입|시행|실시|적용|출시'),
                 (BANK, LOGIN, DEVICE, r'등록|제한|차단'), ('모바일뱅킹', '로그인', '명의도용', '금융사기', '본인인증'),
                 '새 기기 로그인 보호 서비스의 적용 요건을 전달한다. 신청 방식이면 신청자만 해당한다고 명시한다.'),
    SUNSET: Rule((CHAINS, WALLET, CLOSE), (WALLET, CLOSE), (TIME, r'지원|운영|업데이트|유지보수|support|updat|maintenance|operations'),
                 (WALLET, CLOSE, TIME), ('지갑', '월렛', '기술지원', '업데이트', '운영종료'),
                 '지갑 개발사의 운영이나 기술 지원 종료다. 기존 앱 사용 가능 여부와 자산 소유권을 구분한다.'),
    CREDIT: Rule((BANK + r'|은행권|은행들', LOAN, r'한도|제한|접수', RELAX), (BANK, LOAN, RELAX), (TIME, r'한도|제한|접수'),
                 (BANK, LOAN, RELAX), ('신용대출', '마이너스통장', '비대면', '가계대출'),
                 '은행별 신용대출 한도와 비대면 접수·대환의 시행일을 따로 대조한다. 이미 보도한 은행만 반복하지 않는다.'),
    REBUTTAL: Rule((SPEAKER, CHAINS, REBUT), (SPEAKER, REBUT), (CHAINS, r'보도|기사|신문|주장|발언|reply|respond|newspaper|headline|wrote'),
                   (SPEAKER, REBUT, CHAINS), ('월스트리트저널', '로이터', '블룸버그', '파이낸셜타임스', '뉴욕타임스', '스카이브리지'),
                   '지정 자산에 대한 실명 인사의 공개 반론이다. 반박 대상과 본인의 판단을 구분하며 가격 목표·매매 권유를 제외한다.'),
    APPEAL: Rule((OFFICE, PERP, APPEAL_ACT), (OFFICE, PERP, APPEAL_ACT), (r'법원|판사|court|judge|판결|금지명령',),
                 (OFFICE, PERP, APPEAL_ACT), ('상품선물거래위원회', 'CFTC', '증권거래위원회', '무기한선물', '항소'),
                 '감독기관이 법원 결정에 불복할 의사를 밝힌 것인지 실제 접수한 것인지 정확히 구분한다.'),
    MIGRATION: Rule((EXCHANGE, HOT, MOVE), (EXCHANGE, HOT, MOVE), (REPAIR, r'발표|공지|밝[혔힘]|announc|confirm|notice'),
                    (EXCHANGE, HOT, MOVE, REPAIR), ('핫월렛', '지갑', '보안', '복구', '자산이전'),
                    '회사 발표에 근거한 지갑 복구용 내부 이전이다. 추정 출금·신규 피해·부수적인 타 체인 이름은 넣지 않는다.'),
    ONLENDING: Rule((r'은행', r'저축은행', r'온렌딩|협업|돈\s*대고|공동\s*대출'), (r'저축은행', r'대출|빌려', r'협업|온렌딩|공급'),
                    (r'중저신용|저신용|포용', PLAN), (r'저축은행', r'협업|온렌딩|자금\s*공급', PLAN),
                    ('은행', '저축은행', '온렌딩', '정책대출', '중저신용자'),
                    '협업 금융상품의 목표 시점과 자금 공급 구조를 설명한다. 목표 금리·출시일을 확정하지 않는다.'),
    GUARANTEE: Rule((HOUSING, PROJECT, r'보증', r'도입|신설|추진|마련'), (PROJECT, r'대출\s*보증|사업비\s*보증', r'도입|신설|추진|마련'),
                    (r'금융|공급|자금',), (HOUSING, PROJECT, r'보증', PLAN),
                    ('한국주택금융공사', '주택금융공사', '주택도시보증공사', '재건축', '재개발', '대출보증'),
                    '공공기관의 실제 정비사업 자금 보증 계획에 한정한다. 대출 접수나 대상 확정으로 쓰지 않는다.'),
    PAYMENTS: Rule((PAY_PROVIDER, MERCHANT + r'|(?:주식|원자재).{0,18}무기한\s*선물\s*거래액.{0,35}전통\s*금융'),
                   (PAY_PROVIDER, MERCHANT, PERCENT, PERIOD), (r'증가|감소|늘|줄|grew|fell|increase|decrease',),
                   (PAY_PROVIDER, MERCHANT, PERCENT, PERIOD), ('가맹점', '결제액', '결제건수', '결제', '바이낸스페이', '페이팔'),
                   '원문에서 회사가 따로 공개한 가맹점 결제액·건수와 비교 기간만 보도한다. 선물 거래액·시세·거래소 홍보 제외.'),
}
NOTES = {kind: rule.note for kind, rule in RULES.items()}
TOPICS = {kind: rule.tags for kind, rule in RULES.items()}

# Scope translations to these subjects to avoid accidental mentions elsewhere.
BANK_NAMES = (('우리은행', 'Woori Bank'), ('신한은행', 'Shinhan Bank'),
              ('하나은행', 'Hana Bank'), ('KB국민은행', 'KB Kookmin Bank'))
NAMES = {
    CREDIT: BANK_NAMES, ACCESS: BANK_NAMES,
    INCIDENT: (('크립토닷컴', 'CryptoCom'), ('실라DB', 'ScyllaDB')),
    PROTECTION: (('게이트', 'Gate'),),
    DEFERRAL: (('MEXC', 'MEXC'),), SUNSET: (('비터', 'Bither'), ('일렉트럼', 'Electrum'),
                                          ('트레저', 'Trezor'), ('레저라이브', 'Ledger Live')),
    REBUTTAL: (('앤서니스카라무치', 'Anthony Scaramucci'), ('마이클세일러', 'Michael Saylor'),
               ('브래드갈링하우스', 'Brad Garlinghouse'), ('리처드텅', 'Richard Teng')),
    APPEAL: (('마이클셀리그', 'Michael Selig'), ('상품선물거래위원회', 'CFTC')),
}


# Evidence must come from a named source, never an analyst's guess about an
# outflow, a product advertisement, a price prediction or a volume ranking.
UNKNOWN = re.compile(r'추측|예측|가능할까|설\s*확산|할\s*수도|검토\s*중|예상|관측|예정설|'
                     r'지갑\s*추적|고래|통계만|영향\s*없|단순\s*의혹|지지선|급등|급락|상승장|폭락|'
                     r'whale|tracker|unverified|rumou?r|may be considering|on.chain sleuth|price target', re.I)
NOTICE_RISK = r'영향(?:을\s*받았을|이\s*있을)?\s*가능성|유출\s*가능성'
SUBJECTS = {
    INQUIRY: (COUNTRIES,), REVIEW: (COUNTRIES,), DEFERRAL: (OFFICES, EXCHANGES),
    INCIDENT: (EXCHANGES,), PROTECTION: (EXCHANGES,), NODES: (NETWORK,),
    REBUTTAL: (SPEAKERS, NETWORK), APPEAL: (OFFICES,), MIGRATION: (EXCHANGES,),
    PAYMENTS: (PROVIDERS,), SUNSET: (NETWORK,),
}
VERSION = r'(?<![a-z0-9.])v?(\d+\.\d+\.\d+(?:\.\d+)?)(?![a-z0-9]|\.\d)'
FILED = r'항소(?:장)?(?:를|을)?\s*(?:접수|제출|제기했|했다|함\b)|filed (?:an |the )?appeal'
INTENT = r'의사|뜻|방침|항소할|계획|예고|vows?|plan(?:s|ning)? to|intends?|will appeal|looks forward'
REVISED = r'변경안\s*철회|정정|오보|번복|수정치|취소|철회|revised|corrected|retract|withdrawn'


def _has(pattern, text):
    return bool(re.search(pattern, text, re.I))


def _names(text, names):
    return {name for name, pattern in names.items() if _has(pattern, text)}


def _banks(text):
    text = text.replace('KB국민', '국민').replace('NH농협', '농협')
    return set(re.findall(BANK, text)) - {'시중은행'}


def _same_subject(kind, title, passage):
    for names in SUBJECTS.get(kind, ()):
        actors = _names(title, names)
        if not actors or actors.isdisjoint(_names(passage, names)):
            return False
    if kind == GUARANTEE:
        issuer = _names(title, HOUSING_AGENCIES)
        return len(issuer) == 1 and issuer == _names(passage, HOUSING_AGENCIES)
    if kind in (ACCESS, CREDIT):
        banks = _banks(title)
        if not banks:
            return kind == CREDIT
        return not banks.isdisjoint(_banks(passage))
    if kind == FUEL:
        return bool(set(re.findall(FUEL_TYPE, title)) & set(re.findall(FUEL_TYPE, passage)))
    return True


@lru_cache(maxsize=2048)
def scope(title):
    if not title or UNKNOWN.search(title) or DENIAL.search(title) or _has(REVISED, title):
        return ''
    for kind, rule in RULES.items():
        if not _all(title, *rule.title):
            continue
        checked = title
        if kind == FUEL:
            if _has(r'오르나|내리나|얼마나|떨어지나|뛰나|기름값.{0,16}(?:상승|하락)', title):
                continue
            checked = re.sub(CAP, '공급 상한', checked)
        elif kind == INCIDENT:
            checked = re.sub(NOTICE_RISK, '영향 안내', checked)
        elif kind == REVIEW and _has(REQUEST, title):
            checked = re.sub(r'(?:재)?검토(?=.{0,6}(?:요청|권고|촉구))', '평가', checked)
        if NOISE.search(checked) or not _same_subject(kind, title, title):
            continue
        if kind in (NODES, REBUTTAL, SUNSET) and len(_names(title, NETWORK)) != 1:
            continue
        if kind in (MIGRATION, PROTECTION, INCIDENT, DEFERRAL) and len(_names(title, EXCHANGES)) != 1:
            continue
        if kind == INCIDENT and _has(r'누적|피해액|집계|피해\s*규모|총액|별도\s*집계|aggregate|losses|stolen', title):
            continue
        if kind == INQUIRY and not _has(PROPOSAL, title):
            continue
        if kind == REBUTTAL and not _has(r'보도|주장|발언|위기|평가|반론|crisis|report|claim|label|critici', title):
            continue
        if kind == SUNSET and _has(r'출금|입금|deposit|withdrawal|transfer|temporar|일시', title):
            continue
        return kind
    return ''


def _numbers(text):
    return set(re.findall(PERCENT, text.replace(' ', '')))


def _days(text):
    result = set()
    for mon, day in re.findall(r'(\d{1,2})월\s*(\d{1,2})일', text):
        result.add((int(mon), int(day)))
    months = 'jan feb mar apr may jun jul aug sep oct nov dec'.split()
    for mon, day in re.findall(r'\b([a-z]{3})[a-z]*\.?\s+(\d{1,2})\b', text, re.I):
        if mon.lower() in months:
            result.add((months.index(mon.lower()) + 1, int(day)))
    return result


def _claims(kind, title, body, parts, conflict):
    rule = RULES[kind]
    for line, passage in parts:
        if not _all(line, *rule.clause) or not _all(passage, *rule.evidence):
            continue
        if DENIAL.search(line) or _has(REVISED, line) or conflict(title, passage):
            continue
        if _has(r'하지\s*않|계획이\s*없|추측|의혹만|아직\s*안|rumou?r|unconfirmed|not planning|is not (?:moving|closing|upgrading)', line):
            continue
        if kind != GUARANTEE and not _same_subject(kind, title, passage):
            continue
        if kind in (MIGRATION, PROTECTION, DEFERRAL, INCIDENT, APPEAL, REBUTTAL, ACCESS, PAYMENTS):
            if not _same_subject(kind, title, line):
                continue
        if kind == INQUIRY and not _has(r'규칙|법안|예고|의견|개정|proposal|enforcement|rule|amendment', passage):
            continue
        if kind in (DEFERRAL, NODES, SUNSET):
            if not _days(passage) and not _has(r'\d+\s*일간|\d+[- ]days?', passage):
                continue
            if _days(title) and _days(title).isdisjoint(_days(passage)):
                continue
        if kind == INCIDENT and not _has(REPORT + r'|공개|연락|통지|입장|통보|disclos|notifi|informed', passage):
            continue
        if kind == PROTECTION and not _has(r'진행|착수|강화했|추진|도입|적용|upgrading|upgraded|implement|working|began', passage):
            continue
        if kind == REVIEW and (not _numbers(line) or not _has(REQUEST, line)):
            continue
        if kind == FX and not _has(r'\d[\d,. ]*(?:억|만)\s*달러', line):
            continue
        if kind == FUEL and not _has(r'휘발유|경유|등유', line):
            continue
        if kind == REBUTTAL and not (_names(body[:1200], REPLY_TARGET) - _names(title, SPEAKERS)):
            continue
        if kind == APPEAL and not _has(INTENT + '|' + FILED, line):
            continue
        if kind == MIGRATION and not _has(r'내부|새\s*주소|새\s*지갑|신규|복구|인프라|internal|new (?:wallet|address)|restor|recover|infrastructure', passage):
            continue
        if kind == GUARANTEE:
            # A later paragraph can omit the issuer introduced in the lead.
            attribution = passage if _has(HOUSING, passage) else body[:440]
            if not _same_subject(kind, title, attribution):
                continue
        if kind == PAYMENTS:
            # A multi-business results headline can only produce a merchant
            # report backed by a matching issuer, period and actual metric.
            if not _has(r'서한|실적\s*발표|공시|발표했|집계|보고서|reported|report\b|disclosed|letter', body[:1500]):
                continue
            if not _has(r'전년|전분기|전월|대비|year.on.year|yoy|versus|compared', line):
                continue
        yield line, passage


def evidence_reason(kind, title, body, parts, conflict):
    if next(_claims(kind, title, body, parts, conflict), None):
        return ''
    return kind + ' 원문에서 해당 기관의 구체적 근거·조치 확인 필요'


def metric_context(story):
    lines = re.split(r'(?<=[.!?])\s+|\n+', story['article_text'])
    background = r'준비금|준비율|\breserve(?:s| snapshot| ratio)\b'
    # Preserve the lead, the headline, every customer protection claim and
    # any newly reported outflow. Only ancillary reserve figures are noise.
    return '\n'.join([story.get('title') or '', story.get('desc') or '', story.get('summary') or ''] + [
        part for i, part in enumerate(lines)
        if i < 2 or not _has(background, part)
        or _has(QUANTUM + '|' + HOT + r'|순유[입출]|(?:in|out)flows?', part)
    ])


def _fuel_stages(text):
    # Associate each coordinated group of products with its own decision.
    products = []
    result = {}
    for match in re.finditer(FUEL_TYPE + '|' + DECISION, text):
        word = match[0]
        if _has(FUEL_TYPE, word):
            products.append(word)
        elif products:
            for product in products:
                result.setdefault(product, '해제' if word == '폐지' else '유지' if word == '동결' else word)
            products.clear()
    return result


def _check_claim(kind, title, body, text, line, passage):
    if not _same_subject(kind, title, text):
        return False
    if kind in (NODES, SUNSET, DEFERRAL):
        if _days(passage) and (not _days(text) or not _days(text) <= _days(passage)):
            return False
    if kind == INQUIRY:
        if _has(r'시행(?:됨|했다|에\s*들어)|확정|강제\s*압류|조회\s*개시', text):
            return False
        if _has(r'\d+\s*만\s*원', text) and (not _has('예치금', text) or
                _has(r'\d+\s*만\s*원\s*이상(?:인|의)?\s*(?:가상자산|암호화폐)|가상자산(?:은|을|도)?\s*\d+\s*만', text)):
            return False
    if kind == DEFERRAL and _has(r'철회|취소|해제|폐지', text):
        return False
    if kind == INCIDENT:
        if _has(POSSIBLE, passage) and (not _has(POSSIBLE, text) or _has(r'유출\s*(?:확정|발생|됐다|됨|확인)|탈취|피해\s*발생', text)):
            return False
        if _has(r'자금.{0,6}안전', text) and not _has(r'자금.{0,8}안전|funds.{0,16}(?:safe|secure)', body):
            return False
    if kind in (PROTECTION, MIGRATION) and _has(r'준비금|보유량|순유[출입]|가입자|거래량|준비율|리워드', text):
        return False
    if kind == PROTECTION and _has(r'진행|추진|착수|upgrading|working|in progress', passage):
        if _has(r'완료|도입했다|전환했다|마침|성공', text):
            return False
    if kind == REVIEW and (not _numbers(text) or not _numbers(text) <= _numbers(line)
                           or _has(r'인하\s*(?:결정|확정)|폐지\s*결정|철폐|세율.{0,8}낮췄|피해액', text)):
        return False
    if kind == NODES:
        if _has(r'모든\s*(?:거래|서비스)|네트워크\s*(?:폐쇄|중단)|보유자.{0,18}(?:해야|필수)|거래\s*중단', text):
            return False
        if not set(re.findall(VERSION, text, re.I)) <= set(re.findall(VERSION, body, re.I)):
            return False
    if kind == FX:
        if not _has(r'순매[수도]|순매입', line) or ('순매도' in line) != ('순매도' in text):
            return False
        amount = r'(\d+(?:\.\d+)?억(?:\d+만)?)달러'
        if not set(re.findall(amount, re.sub('[ ,]', '', text))) & set(re.findall(amount, re.sub('[ ,]', '', line))):
            return False
    if kind == FUEL:
        announced, claimed = _fuel_stages(body[:900]), _fuel_stages(text)
        if not claimed or not claimed.items() <= announced.items():
            return False
    if kind == ACCESS and _has(r'희망|원하는\s*고객|신청|선택|동의', body):
        if not _has(r'신청|선택|희망|동의', text) or _has(r'전\s*고객|모든\s*고객|의무', text):
            return False
    if kind == SUNSET and _has(r'계속\s*(?:사용|이용)|remain usable|continue (?:using|to use)', body):
        if not _has(r'계속\s*(?:사용|이용)|기존.{0,18}(?:사용|이용)\s*가능', text):
            return False
    if kind == CREDIT:
        banks = _banks(text)
        if not banks or not banks <= _banks(body) or not _days(text) <= _days(body):
            return False
        if _has('축소|강화', text) != _has('축소|강화', line):
            return False
    if kind == REBUTTAL:
        others = _names(text, REPLY_TARGET) - _names(title, SPEAKERS)
        if not others or not others <= _names(body, REPLY_TARGET) or _has(r'매수|매도|목표가|가격\s*전망|투자\s*권', text):
            return False
    if kind == APPEAL:
        if _has(INTENT, line) and (not _has(INTENT, text) or _has(FILED, text)):
            return False
        if _has(FILED, line) and not _has(FILED, text):
            return False
    if kind == MIGRATION and _has(r'신규\s*해킹|추가\s*(?:탈취|피해)|순유출|고래|매도', text):
        return False
    if kind in (ONLENDING, GUARANTEE) and _has(r'출시했|출시\s*완료|시행\s*중|접수\s*시작|확정', text):
        return False
    if kind == PAYMENTS:
        if (_numbers(line) != _numbers(text) or ('건수' in text) != _has(r'건수|number of (?:merchant )?payments', line)
                or _has(r'무기한|선물|투자\s*기회|보상|거래액|수익|주식', text)
                or _has(r'감소|줄|fell|decrease', line) != _has(r'감소|줄', text)
                or not _has(r'발표|밝힘|집계|공개|서한', text)):
            return False
    return True


def caption_reason(kind, title, body, text, parts, conflict):
    if _all(text, *RULES[kind].caption):
        for line, passage in _claims(kind, title, body, parts, conflict):
            if not conflict(text, passage) and _check_claim(kind, title, body, text, line, passage):
                return ''
    return kind + ' 대상·수치·시행 단계가 원문과 일치하는지 확인 필요'


def _one(values):
    return next(iter(values)) if len(values) == 1 else None


@lru_cache(maxsize=4096)
def announcement(title, summary='', when=None):
    """Extra exact matches inside the existing 72-hour check.

    A date or version alone cannot merge actors. Corrections, ambiguous
    attributions and stage changes are left for the normal event review.
    """
    lead = (title or '').replace('#', '')
    text = (lead + ' ' + (summary or '').replace('#', '')).strip()
    if not lead or _has(REVISED, text):
        return None
    if _has(LOAN, text) and _has('한도', text) and not _has(r'대환|주담대|주택담보|비대면|접수|추가|금리', lead):
        # Match an evidenced cap-to-income change, not a generic bank name
        # or a roundup. A newly named lender or another date must be reviewed.
        sentences = re.split(r'(?<=[.!?])\s+|\n+', text)
        current = [s for s in sentences if not re.match(r'\s*(?:앞서|이전에|종전에는)\s', s)]
        bank = _one(_banks(' '.join(current)))
        for sentence in current:
            if not bank or bank not in _banks(sentence):
                continue
            day = _one(_days(sentence))
            old = re.search(r'신용대출[^0-9.\n]{0,24}(\d+억(?:\d+만)?|\d+만)원(?:과|에서|이던)', re.sub(r'[ ,]', '', sentence))
            if (day and old and _has(r'연소득\s*(?:범위|이내|한도)', sentence)
                    and _has(r'완화|확대|변경|해제|푼다', sentence)):
                return CREDIT, bank, day, old[1], 'income'
    if _all(lead, EXCHANGE, SECURITY, DATA) and _has(POSSIBLE, text):
        company = _one(_names(text, EXCHANGES))
        vendor = _one(_names(text, {'scylladb': r'실라\s*DB|ScyllaDB', 'aws': r'AWS|아마존웹서비스',
                                    'snowflake': r'스노우플레이크|Snowflake', 'okta': r'옥타|\bOkta\b',
                                    'salesforce': r'세일즈포스|Salesforce'}))
        if company and vendor and _has(r'거래\s*(?:데이터|정보|내역)|transaction\s+(?:data|records?)', text):
            if not _has(r'확정|피해액|유출\s*확인|confirmed leak|amount stolen', text):
                return INCIDENT, company, vendor, 'potential-transaction-data'
    if _all(lead, NODE, UPGRADE) and _has(MANDATE, text):
        network = _one(_names(text, NETWORK))
        version = _one(set(re.findall(VERSION, text, re.I)))
        day = _one(_days(text))
        if network and version and day:
            return NODES, network, version, day
    if _all(lead, OFFICE, TRANSFER, DEFERRAL_ACT) and _has(LIMIT, text):
        office = _one(_names(text, OFFICES))
        venue = _one(_names(text, EXCHANGES))
        day = _one(_days(lead) or _days(text))
        if office and venue and day and not _has('해제|폐지|철회|lifted', text):
            return DEFERRAL, office, venue, day
    if _all(lead, COURT, DEBT, CRYPTO, TRACE, PROPOSAL):
        jurisdiction = _one(_names(text, COUNTRIES))
        threshold = re.search(r'(\d{1,9})\s*만\s*원|(\d[\d,]{0,15})\s*won\b', text, re.I)
        if jurisdiction and threshold and _has(r'예치금|cash deposits?', text) and not _has(r'확정|발효|시행됐|adopted', lead):
            return INQUIRY, jurisdiction, int(threshold[1] + '0000' if threshold[1] else threshold[2].replace(',', ''))
    if _all(lead, FX_AUTH, QUARTER, FX_TRADE):
        # A headline can round the figure. Use the precise reported amount.
        figures = set(re.findall(r'(\d+억(?:\d+만)?)달러', re.sub('[ ,]', '', text)))
        amount = _one({s for s in figures if '만' in s} or figures)
        period = _one(set(re.findall(QUARTER, lead)))
        if amount and period and _has(r'순매[수도]|순매입', text):
            return FX, period.replace(' ', ''), amount, '순매도' in text
    if _has(PAY_PROVIDER, lead) and _has(MERCHANT, text):
        company = _one(_names(lead, PROVIDERS))
        period = _one(set(re.findall(r'\d+\s*[~∼-]\s*\d+월|\d+\s*분기', text)))
        ratio = _one(_numbers(text))
        if company and period and ratio and _has(r'증가|감소|늘|줄', text):
            return PAYMENTS, company, period, ratio, _has(r'감소|줄', text), '건수' in text
    if _all(lead, APPEAL_ACT, OFFICE, PERP, r'개별\s*주식|단일\s*주식|single.stock|stock perp'):
        authority = _one(_names(text, OFFICES))
        if authority and _has(r'법원|재판|중단|정지|court|halt|injunction', text):
            if _has(FILED, text) and not _has(INTENT, text):
                return APPEAL, authority, 'filed'
            if _has(INTENT, text) and not _has(FILED, text):
                return APPEAL, authority, 'intention'
    if _all(lead, FUEL_TYPE, CAP, DECISION):
        day, changes = _one(_days(text)), _fuel_stages(text)
        if when and not _days(text) and '내일' in lead:
            effective = when.astimezone(timezone(timedelta(hours=9))) + timedelta(days=1)
            day = effective.month, effective.day
        if day and changes and (len(changes) > 1 or _has('산업부|산업통상부|정부', text)):
            return FUEL, day, tuple(sorted(changes.items()))
    return None
