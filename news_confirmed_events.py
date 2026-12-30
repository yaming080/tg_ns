"""Public decisions, warnings and measured financial activity with article-level proof."""
from datetime import datetime, timezone
from decimal import Decimal
from functools import lru_cache
import re

from news_asset_scope import outside_metric_reason
from news_dec26_scope import _all
from news_digital_policy import PLACE
from news_industry_evidence import _amounts

ENABLED_AT = datetime(2026, 12, 29, 14, 12, tzinfo=timezone.utc)
ELIGIBILITY = '공공 투자제도의 디지털자산 납입 기준'
ACCESS = '금융당국의 AI 계좌정보 공유 경고'
FRAUD = '보안기관의 가상자산 탈취 사기 경보'
SANCTION = '디지털 결제업체의 자금세탁방지 제재'
BALLOT = '주요 네트워크 보안 전환의 공식 표결'
TRANSFERS = '기간별 스테이블코인 이동 총액'
DIVIDEND = '토큰화 증권의 스테이블코인 배당 지급'
OIL = '정부가 발표한 원유 도입 물량 확보'
NOTES = {
    ELIGIBILITY: '정부가 투자 시민권·거주권 요건으로 디지털자산 납입을 인정하는지와 시행 시점을 쓴다. 국가 전체의 결제 금지나 시민권 제도 폐지로 확대하지 않는다.',
    ACCESS: '금융당국이 계좌정보를 AI에 제공하지 말라고 경고한 사실과 대상을 밝힌다. 권고를 법적 금지나 실제 피해 사건으로 바꾸지 않는다.',
    FRAUD: '기관명과 사칭 수단, 이용자 주의사항을 중심으로 쓴다. 피해가 확인되지 않았으면 피해 규모나 서비스 자체가 해킹됐다고 쓰지 않는다. 공격 절차와 링크는 제외한다.',
    SANCTION: '감독기관, 결제·지갑 회사, 현지 통화가 붙은 제재 금액, 자금세탁방지 의무 위반을 명시한다. 자금세탁 범행으로 단정하지 않는다.',
    BALLOT: '네트워크·의결 주체와 보안 개선안의 투표 일정 자체가 새 사건이다. 투표 예정, 가결, 실제 적용을 반드시 구분한다. 기술적 공격 방법이나 가격 해석은 생략한다.',
    TRANSFERS: '보고서 주체와 집계 기간, 스테이블코인 이동·이체 총액을 밝힌다. 시가총액·공급량·실결제액·거래소 거래대금과 구분한다. 포트폴리오 외 특정 체인의 네트워크 성과라면 제외한다. 통계를 시장 전체의 실적으로 바꾸지 않는다.',
    DIVIDEND: '어느 회사의 주식 배당을 어느 토큰화 사업자가 무슨 스테이블코인으로 지급했는지 밝힌다. 주식 발행사가 코인으로 직접 지급했다고 쓰지 않는다. 지갑 소유자 추정, 네트워크 홍보는 제외한다.',
    OIL: '정부 발표 기준으로 대상 기간, 도입 물량, 비교 기준을 쓴다. 수요 대비와 과거 평균 대비를 구별하고 유종별 수치를 섞거나 가격 변동으로 바꾸지 않는다.',
}
TOPICS = {
    ELIGIBILITY: ('시민권', '영주권', '투자이민', '투자금', '경제부', '가상자산', '디지털자산', '암호화폐', '아르헨티나'),
    ACCESS: ('금융감독청', '금융당국', '금융감독원', 'FCA', '영국', 'AI', '인공지능', '은행', '계좌정보', '비밀번호'),
    FRAUD: ('카스퍼스키', '안드로이드', 'VPN', '고플러스', '구글문서', '구글독스', '보안업체', '피싱', '지갑', '가상자산', '암호화폐', '악성코드', '사기'),
    SANCTION: ('금융관리국', '금융당국', 'HKMA', '홍콩', '자금세탁방지', 'AML', '전자지갑', '과징금', '제재'),
    BALLOT: ('라이도', '이더리움', '검증자', '스테이킹', '양자내성암호', '보안', '거버넌스', '투표', 'DAO'),
    TRANSFERS: ('스테이블코인', '이동액', '이체액', '전송액', '보고서', '블록체인', '네트워크', '결제', 'USDC', 'USDT'),
    DIVIDEND: ('배당금', '배당', '토큰화', '주식', '스테이블코인', '서클', '시큐리타이즈', '애플', 'USDC', 'USDT'),
    OIL: ('정부', '한국', '산업통상부', '원유', '나프타', '도입량', '비축유', '에너지', '공급망'),
}

ASSET = r'디지털\s*자산|가상\s*(?:자산|화폐)|암호화폐|스테이블코인|비트코인|\b(?:crypto(?:currenc(?:y|ies))?|digital assets?|bitcoin|stablecoins?)\b'
VISA = r'투자\s*이민|시민권|영주권|거주권|국적\s*취득|\b(?:citizenship|permanent residency|golden visas?)\b'
DENY = r'불인정|제외|금지|거부|인정하지|허용하지|인정\s*안|배제|\b(?:ban(?:s|ned)?|exclud\w*|reject\w*|bar(?:s|red)?|not accept\w*|prohibit\w*)\b'
ACCEPT = r'허용|인정|포함|\b(?:accept\w*|allow\w*|recogniz\w*|permit\w*)\b'
GOV = r'정부|경제부|재무부|당국|관보|법무부|국회|\b(?:government|ministry|minister|decree|gazette|regulator|authorit\w*)\b'
BANK = r'금융(?:감독청|감독원|당국|위원회)|금감원|금융위|금융관리국|중앙은행|\b(?:FCA|HKMA|MAS|FSS|FSA|financial (?:conduct authority|regulator|watchdog)|monetary authority|central bank)\b'
AI = r'인공지능|(?:\bAI\b|AI(?=[가에의를로한와])|artificial intelligence)'
CREDENTIAL = r'로그인|비밀\s*번호|인증\s*정보|계좌\s*정보|은행\s*정보|\b(?:bank(?:s|ing)? (?:details|info\w*|credentials)|passwords?|credentials|login|PIN)\b'
WARN = r'경고|경보|주의|말라|말라고|금물|권고|\b(?:warn\w*|caution\w*|alert\w*|urg\w*|advis\w*)\b'
FRAUD_SOURCE = r'카스퍼스키|\bKaspersky\b|보안(?:업체|기업|회사|연구|팀)|보안\s*전문|사이버수사|경찰|금감원|고플러스|슬로우미스트|\b(?:GoPlus|SlowMist|CertiK|Scam Sniffer|Blockaid|security (?:firm|agency|company|team|researchers?)|police|FBI)\b'
FRAUD_METHOD = r'사칭|피싱|가짜|위장|악성|사기|탈취|\b(?:impersonat\w*|phishing|fake|malware|scams?|theft|steal\w*)\b'
VECTOR = r'채용|면접|문서|전자우편|이메일|메신저|브라우저|확장\s*프로그램|(?:악성|가짜|VPN)\s*앱|소셜미디어|구글|화상회의|\b(?:jobs?|recruit\w*|interviews?|documents?|Google Docs|extensions?|browsers?|applications?|apps?|emails?|messages?|Zoom|Telegram|Discord)\b'
AML = r'자금\s*세탁\s*방지|고객\s*확인\s*의무|\b(?:AML|anti[ -]money[ -]laundering|customer due diligence)\b'
PAYMENT = r'전자금융|전자\s*지갑|결제\s*(?:사|업체|업자)|송금업|월렛|가상자산사업자|\b(?:wallet\w*|payments?|remittance|e-money|virtual asset service provider)\b'
FINE = r'과징금|과태료|벌금|제재금|\b(?:penalt(?:y|ies)|fine[ds]?|fining)\b'
SECURE = r'보안|양자(?:내성|컴퓨터|컴퓨팅)?|안전성|서명\s*방식|\b(?:quantum|security|signatures?)\b'
VOTE = r'표결|투표|\b(?:vot(?:e[sd]?|ing)|ballot)\b'
CHAIN = r'이더리움|리플|스텔라|비트코인|카르다노|트론|\b(?:Ethereum|ETH|XRPL?|Stellar|Bitcoin|Cardano|TRON)\b'
DAO = r'스테이킹|검증(?:자|인|\s*노드)|프로토콜|거버넌스|개선안|업그레이드|\b(?:validator\w*|staking|protocol|governance|DAO|upgrade|proposal)\b'
STABLE = r'스테이블\s*코인|\bstablecoins?\b'
MOVED = r'(?:이동|이체|전송|송금)\s*(?:금?액|규모|총액|량)|\b(?:transfers?|transferred|sent|moved|transfers? volume)\b'
TERM = r'올(?:해|들어)|지난해|연간|분기|상반기|하반기|20\d{2}|\b(?:YTD|year.to.date|this year|last year|annual\w*|quarter\w*|Q[1-4]|H[12])\b'
DATA = r'보고서|집계|발표|통계|공개|데이터|밝혔|\b(?:reports?|statistics|data|published|announced|revealed|according to)\b'
CASH = r'USDC|USDT|스테이블\s*코인|\bstablecoins?\b'
PAYOUT = r'배당|분배금|\bdividends?\b'
PAID = r'지급|분배|수령|입금|\b(?:paid|pays|distribut(?:ed|es)|received)\b'
STOCK = r'토큰화|토큰\s*증권|주식\s*토큰|\b(?:tokeni[sz]ed|stock tokens?|token holders?)\b'
CRUDE = r'원유|나프타|납사|\b(?:crude oil|naphtha)\b'
SUPPLY = r'확보|비축분\s*방출|\b(?:secured|secures|has secured)\b'
IMPORT = r'도입|공급|수입|수급|수요|비축유|\b(?:imports?|deliveries|supp\w+|demand|reserves?)\b'
MEASURE = r'\d+(?:[.,]\d+)?\s*(?:%|퍼센트|(?:만|백만|천)?\s*배럴|(?:million\s+)?barrels?)'
MONTH = r'이달|내달|지난달|다음\s*달|\d{1,2}\s*월|\d\s*분기|상반기|하반기|\b(?:this month|next month|Q[1-4]|Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\w*\b'
HYPOTHESIS = r'추정|예측|목표치|관측|루머|사실무근|미확인|취소|철회|연기|희망|제안에\s*그|계획에\s*그|\b(?:rumou?rs?|hypothetical|accused|unverified|cancel\w*|postpon\w*|could|might|speculat\w*|estimat\w*)\b'
UNSETTLED = r'예정|계획|검토|추진|제안|논의|착수\s*전|지급하지|미지급|지급\s*가능|미확보|못했|\b(?:not yet|unpaid|proposes?|plans?|planning|draft|consider\w*|scheduled|upcoming|would|will|denies)\b'


def _has(pattern, text):
    return re.search(pattern, text, re.I) is not None


def _countries(text):
    return {m.lastgroup for m in PLACE.finditer(text)}


def _eligibility(text):
    return 'exclude' if _has(DENY, text) else 'accept' if _has(ACCEPT, text) else ''


def _ballot_stage(text):
    if _has(r'가결|통과|부결|승인|시행\s*완료|\b(?:passed|approved|rejected|activated)\b', text):
        return 'result'
    if _has(r'진행\s*중|투표가?\s*시작됐|\b(?:underway|started voting|voting began)\b', text):
        return 'open'
    return 'scheduled'


def _units(text):
    return {m.group().upper() for m in re.finditer(r'(?<![a-z])(?:USDC|USDT)(?![a-z])', text, re.I)}


# Only explicit cash amounts qualify a penalty. Preserve the currency when
# comparing "HK$1.4 million" with a Korean caption such as "140만 홍콩달러".
_MONEY = re.compile(
    r'(?:(?P<prefix>HK\$|US\$|S\$|HKD|SGD|USD|EUR|\$|£|€)\s*)?'
    r'(?P<number>\d[\d,]*(?:\.\d+)?)\s*'
    r'(?P<scale>만|억|천|million|billion|thousand|m\b|bn\b)?\s*'
    r'(?P<suffix>홍콩\s*달러|싱가포르\s*달러|달러|원|유로|파운드|HKD|USD|EUR|SGD)?', re.I)
_SCALE = {'만': 4, '억': 8, '천': 3, 'million': 6, 'billion': 9, 'thousand': 3, 'm': 6, 'bn': 9}
_CURRENCY = {'홍콩달러':'HKD', 'HK$':'HKD', 'S$':'SGD', '싱가포르달러':'SGD', '달러':'USD', '$':'USD',
             'US$':'USD', '파운드':'GBP', '£':'GBP', '€':'EUR', '유로':'EUR', '원':'KRW'}


def _fines(text):
    amounts = set()
    for m in _MONEY.finditer(text):
        unit = (m['prefix'] or m['suffix'] or '').replace(' ', '').upper()
        if not unit:
            continue
        value = Decimal(m['number'].replace(',', '')) * 10 ** _SCALE.get((m['scale'] or '').lower(), 0)
        amounts.add((_CURRENCY.get(unit, unit), value))
    return amounts


def _measurements(text):
    return {re.sub(r'\s|,', '', m.group()).replace('퍼센트', '%') for m in re.finditer(MEASURE, text, re.I)}


_STOCK_NAMES = {'aapl':r'애플|\b(?:Apple|AAPL)\b', 'msft':r'마이크로소프트|\b(?:Microsoft|MSFT)\b',
                'nvda':r'엔비디아|\b(?:Nvidia|NVDA)\b'}
_NETWORK_NAMES = {'eth':r'이더리움|Ethereum', 'sol':r'솔라나|Solana',
                  'trx':r'트론|\bTron\b', 'xlm':r'스텔라|Stellar', 'xrpl':r'XRP레저|XRPL'}
_AUTHORITIES = {'fca':r'FCA|(?:영국|英).{0,6}금융(?:감독청|당국)|Financial Conduct Authority',
                'hkma':r'HKMA|홍콩.{0,3}금융관리국|Hong Kong Monetary Authority',
                'fss':r'금감원|금융감독원|\bFSS\b'}


def _named(text, groups):
    keys = [key for key, pattern in groups.items() if _has(pattern, text)]
    return keys[0] if len(keys) == 1 else None


def _matches_subject(groups, a, b):
    key = _named(a, groups)
    return not key or _has(groups[key], b)


def _movement_amounts(text):
    # A nearby trading figure or the balance of the network is not a transfer.
    amounts = set()
    for sentence in re.split(r'(?<=[.!?])\s+|…|\n+', text):
        if _all(sentence, STABLE, MOVED):
            amounts.update(_amounts(sentence))
    return amounts


def _topic_overlap(a, b, pattern):
    """Require a common name where title and body specify a named party."""
    named = lambda x: {m.group().casefold().replace(' ', '') for m in re.finditer(pattern, x, re.I)}
    return named(a) <= named(b)


def _by_title(text):
    if _all(text, ASSET, VISA, r'투자|납입|invest\w*|funds?') and _eligibility(text) and _countries(text):
        return ELIGIBILITY
    if _all(text, BANK, AI, CREDENTIAL, WARN):
        return ACCESS
    if _all(text, WARN, ASSET + r'|지갑|wallet', FRAUD_METHOD, VECTOR):
        return FRAUD
    if _all(text, PAYMENT, AML, FINE):
        return SANCTION
    if _all(text, VOTE, SECURE, CHAIN + '|' + DAO) and _ballot_stage(text) == 'scheduled':
        return BALLOT
    if _all(text, STABLE, MOVED, TERM) and _amounts(text):
        return '' if outside_metric_reason(text) else TRANSFERS
    if _all(text, PAYOUT, PAID, CASH):
        return DIVIDEND
    if _all(text, CRUDE, IMPORT, SUPPLY, MEASURE):
        return OIL
    return ''


@lru_cache(maxsize=2048)
def scope(title):
    if not title or _has(HYPOTHESIS, title):
        return ''
    result = _by_title(title)
    if result and result != BALLOT and _has(UNSETTLED, title):
        return ''
    return result


def app_warning(text):
    reporter = _named(text, {'kaspersky':r'카스퍼스키|Kaspersky', 'eset':r'이셋|\bESET\b',
                             'avast':r'어베스트|Avast', 'microsoft':r'마이크로소프트|Microsoft'})
    platform = _named(text, {'android':r'안드로이드|Android', 'ios':r'아이폰|iPhone|iOS'})
    if reporter and platform and _all(text, r'VPN|가상사설망', r'앱|애플리케이션|\bapp(?:lications?)?s?\b',
                                      r'위장|악성|가짜|사칭|fake|malicious|disguised', r'지갑|wallet'):
        return FRAUD, reporter, platform, 'vpn'


def _match(kind, title, part, period_conflict):
    if _has(HYPOTHESIS, part):
        return False
    if kind == ELIGIBILITY:
        return (_countries(title) <= _countries(part) and _all(part, ASSET, VISA, GOV, r'투자|납입|invest\w*|funds?')
                and _eligibility(part) == _eligibility(title) and not _has(UNSETTLED, part))
    if kind == ACCESS:
        return (_all(part, BANK, AI, CREDENTIAL, WARN, r'은행|금융|계좌|bank|account',
                     r'공유|제공|맡기|전달|알려|share|sharing|provid\w*|giv\w*|trust\w*')
                and _countries(title) <= _countries(part) and _matches_subject(_AUTHORITIES, title, part))
    if kind == FRAUD:
        app = app_warning(title)
        if app:
            return (app_warning(part) == app and _all(
                part, WARN + r'|발견|확인|탐지|\b(?:discovered|detected|identified|uncovered)\b',
                r'탈취|도난|steal|drain|theft', ASSET + r'|개인\s*키|private keys?')
                and not _has(r'오보|허위|철회|부인|발견하지|거짓|did not|not (?:found|discovered)|debunked', part))
        return (_all(part, FRAUD_SOURCE, WARN, FRAUD_METHOD, VECTOR, ASSET + r'|지갑|wallet',
                     r'탈취|악성|피싱|자격증명|malware|theft|steal|drain|phishing')
                and _topic_overlap(title, part, r'GoPlus|SlowMist|CertiK|Blockaid|Google Docs|구글\s*문서|Telegram|Discord|텔레그램'))
    if kind == SANCTION:
        return (_all(part, BANK, PAYMENT, AML, FINE, r'부과|제재했|처분|명령|fine[ds]\b|impose\w*|penali[sz]ed')
                and not _has(UNSETTLED, part) and bool(_fines(part)) and _fines(title) <= _fines(part)
                and _countries(title) <= _countries(part)
                and _topic_overlap(title, part, r'\b[A-Za-z]{2,16}\s+Wallet\b|[가-힣A-Za-z]{2,15}월렛'))
    if kind == BALLOT:
        return (_all(part, CHAIN, DAO, SECURE, VOTE,
                     r'예정|일정|시작|제안|진행한다|scheduled|proposed|planned|will vote|set to',
                     MONTH + r'|\b(?:[a-z]{1,8}[- ]\d+|proposal \d+)\b|\d+일')
                and _ballot_stage(part) == 'scheduled'
                and _topic_overlap(title, part, r'\b(?:Ethereum|Cardano|Tron|Lido|Bitcoin|[A-Z]{2,6}-\d+)\b|이더리움|라이도|카르다노|비트코인'))
    if kind == TRANSFERS:
        return (not outside_metric_reason(title, part)
                and _all(part, STABLE, MOVED, TERM, DATA, r'체인|네트워크|보고서|blockchain|network|report')
                and not period_conflict(title, part) and not _has(UNSETTLED, part)
                and _amounts(title) <= _movement_amounts(part)
                and _matches_subject(_NETWORK_NAMES, title, part))
    if kind == DIVIDEND:
        return (_all(part, STOCK, PAYOUT, PAID, CASH, r'주식|증권|주주|투자자|보유자|지갑|stock|equity|holders?|investors?|wallets?')
                and not _has(UNSETTLED, part) and _units(title) <= _units(part)
                and _matches_subject(_STOCK_NAMES, title, part))
    if kind == OIL:
        return (_all(part, CRUDE, IMPORT, SUPPLY, MONTH, GOV + r'|산업통상부|산업부',
                     r'대비|평균|수요|비교|비해|of demand|year ago|average|compared')
                and not _has(UNSETTLED, part) and _measurements(title) <= _measurements(part))
    return False


def evidence_reason(kind, title, passages, period_conflict):
    if any(_match(kind, title, part, period_conflict) for part in passages):
        return ''
    return kind + ' 원문에서 발표 주체·행위·대상 확인 필요'


def caption_reason(kind, title, body, text, period_conflict):
    if kind == ELIGIBILITY:
        ok = (_all(text, VISA, ASSET) and _countries(title) <= _countries(text)
              and _eligibility(text) == _eligibility(title) and not _has(r'전면\s*금지', text))
    elif kind == ACCESS:
        ok = (_all(text, AI, BANK, CREDENTIAL, WARN) and _matches_subject(_AUTHORITIES, title, text)
              and not _has(r'유출됐|피해\s*발생|금지법', text))
    elif kind == FRAUD:
        app = app_warning(title)
        ok = ((app_warning(text) == app if app else _has(FRAUD_SOURCE, text))
              and _all(text, VECTOR, FRAUD_METHOD, WARN, ASSET + r'|지갑|wallet')
              and not (app and (not _has(r'위험|우려|주의|가능성|수 있', text)
                                or _has(r'피해 발생|탈취됐|빼앗겼|전액|클릭|설치 방법|다운로드 링크', text)))
              and not _has(r'해킹당|해킹됐|침해됐|유출됐|https?://', text))
    elif kind == SANCTION:
        ok = (_all(text, BANK, PAYMENT, FINE, AML) and bool(_fines(text)) and _fines(text) <= _fines(body)
              and not _has(r'자금세탁을\s*했다|자금세탁\s*범죄', text))
    elif kind == BALLOT:
        ok = (_all(text, CHAIN, SECURE, VOTE, r'예정|일정|제안|계획')
              and _ballot_stage(text) == 'scheduled' and not _has(r'도입했다|적용했|시행했다', text))
    elif kind == TRANSFERS:
        ok = (not outside_metric_reason(title, body) and not outside_metric_reason(text)
              and _all(text, STABLE, MOVED, TERM, DATA) and _amounts(title) <= _movement_amounts(text)
              and _matches_subject(_NETWORK_NAMES, title, text)
              and not period_conflict(title, text) and not _has(r'시가총액|거래소\s*유입|실제\s*결제액|가동률|매수', text))
    elif kind == DIVIDEND:
        ok = (_all(text, STOCK, PAYOUT, PAID, CASH) and _units(title) <= _units(text)
              and _matches_subject(_STOCK_NAMES, title, text)
              and not _has(UNSETTLED + r'|추정|소유주|지갑\s*주인|고래|귀속|연결된\s*지갑', text))
    elif kind == OIL:
        ok = (_all(text, CRUDE, IMPORT, SUPPLY, MONTH, r'평균|대비|수요|비교|비해', GOV + r'|산업통상부|산업부')
              and _measurements(title) <= _measurements(text) <= _measurements(body)
              and not _has(r'유가|휘발유|시세|가격', text))
    else:
        return ''
    return '' if ok else kind + ' 출처·조치·단계·수치 재확인 필요'


def _figure(amounts):
    currency, value = next(iter(amounts))
    return currency, format(value.normalize(), 'f')


def _wallet_names(text):
    names = re.findall(r'(?<![a-z0-9])([a-z]{2,14})\s*(?:월렛|wallet)(?![a-z])', text, re.I)
    return {name.upper() for name in names} - {
        'THE', 'AN', 'ITS', 'DIGITAL', 'ELECTRONIC', 'CRYPTO', 'MOBILE', 'ONLINE',
        'PAYMENT', 'STORED', 'FINES', 'FINED', 'HIS', 'HER', 'THIS', 'THAT', 'HOT', 'COLD'}


def _sanction_key(lead, summary):
    # A generic e-wallet headline can omit both the company and the penalty.
    # Never take the amount from an unrelated sentence, or merge an appeal.
    first = re.split(r'(?<=[.!?])\s+|…|\n+', summary.replace('#', '').strip()[:350], 1)[0]
    text = lead + ' ' + first
    if _has(r'항소|불복|이의\s*신청|취소|철회|추가\s*제재|정정|감면|감액|증액|미부과|부과하지|'
            r'\b(?:not|never|appeal\w*|overturn\w*|withdraw\w*|reduc\w*|revis\w*|another|second|additional)\b', text):
        return None
    names = _wallet_names(lead)
    amounts = _fines(lead)
    if not names or not amounts:
        parties, fines = _wallet_names(first), _fines(first)
        if (_has(HYPOTHESIS + '|' + UNSETTLED, first)
                or not _all(first, FINE, r'부과|처분|제재했|\bfine[ds]\b|\bimpose[ds]\b')
                or not _has(BANK, text) or len(parties) != 1 or len(fines) != 1
                or sum(_has(pattern, text) for pattern in _AUTHORITIES.values()) > 1):
            return None
        names |= parties
        amounts |= fines
    if len(names) == len(amounts) == 1:
        return SANCTION, next(iter(names)), _figure(amounts)
    return None


def announcement(kind, lead, summary, year, report_year):
    """Return only a specific repeat. Unclear pairs still go to semantic comparison."""
    text = lead + ' ' + summary.replace('#', '')[:350]
    if kind == ACCESS:
        regulator = _named(text, _AUTHORITIES)
        if regulator and _has(r'계좌|은행|bank|로그인|비밀번호|login|password', text):
            return kind, regulator, 'bank-credentials'
    if kind == FRAUD:
        if app_warning(lead):
            return app_warning(lead)
        service = _named(text, {'docs':r'구글\s*(?:문서|독스)|Google Docs', 'zoom':r'줌\s*회의|\bZoom\b',
                                'telegram':r'텔레그램|\bTelegram\b', 'discord':r'디스코드|\bDiscord\b'})
        reporter = _named(text, {'goplus':r'고플러스|GoPlus', 'slowmist':r'슬로우미스트|SlowMist',
                                 'certik':r'서틱|CertiK', 'blockaid':r'블록에이드|Blockaid'})
        if service and reporter:
            return kind, service, reporter
    if kind == ELIGIBILITY:
        countries = _countries(lead)
        if len(countries) == 1:
            program = 'citizenship' if _has(r'국적|시민권|citizenship', lead) else 'residency'
            return kind, next(iter(countries)), program, _eligibility(lead)
    if kind == BALLOT:
        proposal = re.search(r'(?<![a-z])([a-z]{1,5}IP)[- ](\d{1,6})(?!\d)', text, re.I)
        if proposal:
            return kind, proposal[1].upper(), proposal[2], _ballot_stage(lead)
    if kind == SANCTION:
        return _sanction_key(lead, summary)
    if kind == TRANSFERS:
        network = _named(lead, _NETWORK_NAMES)
        period = report_year(lead, year)
        amounts = _amounts(lead)
        if network and period and len(amounts) == 1 and not _has(r'분기|반기|quarter|[QH][1-4]', lead):
            return kind, network, period, _figure(amounts)
    if kind == DIVIDEND:
        stock = _named(text, _STOCK_NAMES)
        if stock and len(_units(lead)) == 1 and _has(r'시큐리타이즈|Securitize', text):
            return kind, stock, 'securitize', next(iter(_units(lead)))
    if kind == OIL:
        period = set(re.findall(r'(?<!\d)(?:1[012]|[1-9])월', text))
        if period and _all(text, r'원유', r'정부|산업부|산업통상부', r'평균|수요'):
            basis = 'average' if '평균' in text else 'demand'
            return kind, tuple(sorted(_countries(text) or {'kr'})), basis, tuple(sorted(period)), tuple(sorted(_measurements(lead)))
    return None
