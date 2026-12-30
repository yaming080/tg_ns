"""Recognize registry records and banking rails without inferring asset adoption."""
from datetime import datetime, timezone
from functools import lru_cache
import re

from news_dec26_scope import _all
from news_finance_events import BANK_ALIASES
from news_financial_disclosures import DATE, dates, names


ENABLED_AT = datetime(2026, 12, 30, 8, 15, tzinfo=timezone.utc)
REGISTER = '디지털자산 기업 신탁은행의 감독기관 영업 명단 등재'
RAIL = '은행 관계자의 실시간 결제망과 블록체인 상호운용 설명'
NETWORK = '은행의 블록체인 결제망 참여와 실제 송금 범위'
PERMIT = '가상자산 거래소의 현지 금융당국 심사 통과'
FUND = '의회·당국의 거래소 이용자 보호기금 또는 보험 제안'
NOTES = {
    REGISTER: '기관명과 감독기관, 영업 중인 신탁은행 명단에 올랐다는 사실을 쓴다. 감독기관이 갱신한 명단에서 처음 확인한 구체적 영업 상태를 보도할 수 있다. 명단 기준일을 표시하고 인가 효력일과 구별한다. 같은 명단의 재보도는 제외한다. 신규 인가, 예금보험, 연준 계좌나 결제망 접근으로 해석하지 않는다.',
    RAIL: '실명 관계자가 실시간 결제망과 블록체인의 상호운용 방식을 설명한 최근 발언만 심사한다. 원문에서 실제 발언 시점을 확인한다. 오래된 행사 영상이나 원발언일이 불명확한 재공유는 제외한다. 새 연결·제휴 발표로 쓰지 않는다. 실제 수탁은 원문에 명시된 경우만 별도 문장에 쓴다. 토큰이 결제망에 직접 연결되거나 결제에 채택됐다고 쓰지 않는다.',
    NETWORK: '참여 은행과 운영사를 구분해 실제로 연결된 블록체인 결제망과 이체 범위만 쓴다. 향후 확장 지역, 망 전체 누적액, 코인 채택 추정은 빼고 시범 사업은 구분한다.',
    PERMIT: '현지 법인과 관할 당국, 심사를 통과한 사실에 집중한다. 이전에 인수한 회사의 등록과 신규 승인을 구분하고 개시 예정인 거래 서비스를 이미 개시했다고 쓰지 않는다.',
    FUND: '의회나 금융당국이 거래소 부담의 고객자산 보호기금 또는 보험을 제안한 사실만 쓴다. 해킹·도난에 대한 보호와 투자 손실을 구분한다. 제안·권고를 의무화나 보상 확정으로 바꾸지 않는다.',
}
TOPICS = {
    REGISTER: ('미국', '통화감독청', 'OCC', '신탁은행', '리플', '서클', '비트고', '코인베이스', '디지털자산', '뉴욕'),
    RAIL: ('BNY', '연준', '페드나우', 'FedNow', '결제망', '블록체인', '토큰화', '수탁', 'XRP', 'RLUSD'),
    NETWORK: ('중국', '초상은행', '앤트인터내셔널', '스탠다드차타드', 'JP모건', '블록체인', '결제망', '국제송금', '홍콩', '싱가포르', '실시간', '송금'),
    PERMIT: ('일본', '금융청', '게이트재팬', '게이트', '코인베이스', '크라켄', '바이낸스', '거래소', '금융당국', '가상자산', '암호화폐', '영업승인'),
    FUND: ('인도', '의회', '재정위원회', '금융위원회', '금융당국', '거래소', '이용자', '해킹', '도난', '보호기금', '보상기금', '보험', '가상자산', '암호화폐'),
}
EXCHANGES = {
    'gate': r'게이트(?:재팬|그룹|아이오)?|\bGate(?:\.io| Japan| Group)?\b',
    'coinbase': r'코인베이스|\bCoinbase\b', 'kraken': r'크라켄|\bKraken\b',
    'binance': r'바이낸스|\bBinance\b', 'crypto.com': r'크립토닷컴|\bCrypto\.com\b',
    'bitstamp': r'비트스탬프|\bBitstamp\b', 'robinhood': r'로빈후드|\bRobinhood\b',
    'upbit': r'업비트|\bUpbit\b', 'gemini': r'제미니|\bGemini\b',
}
TRUSTS = {
    **EXCHANGES, 'ripple': r'리플|\b(?:Ripple|RNTB)\b', 'paxos': r'팍소스|\bPaxos\b',
    'circle': r'서클|\bCircle\b', 'anchorage': r'앵커리지|\bAnchorage\b',
    'bitgo': r'비트고|\bBitGo\b', 'fidelity': BANK_ALIASES['피델리티'],
}
BANKS = {
    **BANK_ALIASES, 'bny': r'뉴욕\s*멜[론런]\s*은행|뉴욕은행|\bBank of New York Mellon\b|(?<![A-Za-z])BNY(?![A-Za-z])',
    'cmb': r'(?:중국\s*)?초상은행|자오상은행|\bChina Merchants Bank\b',
    'hsbc': r'홍콩상하이은행|(?<![A-Za-z])HSBC(?![A-Za-z])',
    'dbs': r'(?<![A-Za-z])DBS(?![A-Za-z])', 'citi': r'씨티은행|\bCiti(?:bank)?\b',
    'ubs': r'(?<![A-Za-z])UBS(?![A-Za-z])', 'santander': r'산탄데르|\bSantander\b',
}
RAILS = {'fednow': r'페드\s*나우|(?<![A-Za-z])Fed\s*Now(?![A-Za-z])',
         'swift': r'스위프트|\bSWIFT\b', 'rtp': r'\bRTP\b', 'fedwire': r'페드와이어|\bFedwire\b'}
PLATFORMS = {'ant': r'앤트\s*(?:그룹|인터내셔널)|\bAnt(?: International| Group)?\b|\bWhale (?:platform|blockchain)',
             'kinexys': r'키넥시스|\bKinexys\b', 'partior': r'파티오르|\bPartior\b',
             'onyx': r'오닉스|\bOnyx\b', 'sterling': r'스털링\s*에프엔에이엘리티|\bSterling Fnality\b'}
AUTHORITIES = {'jp': r'일본\s*(?:금융청|금융당국)|日\s*금융청|Japan(?:ese|.s)?.{0,10}(?:FSA|Financial Services Agency)',
               'sg': r'싱가포르\s*통화청|Monetary Authority of Singapore|\bMAS\b',
               'uk': r'영국\s*금융감독청|Financial Conduct Authority|\bFCA\b',
               'hk': r'홍콩\s*증권선물위원회|\bSFC\b', 'ae': r'두바이\s*가상자산규제청|\bVARA\b',
               'kr': r'금융정보분석원|\bKoFIU\b'}
JURISDICTIONS = {'in': r'인도(?!네시아)|\bIndian?\b', 'kr': r'한국|국내|국회|\b(?:South )?Korean?\b',
                 'us': r'미국|美\s*의회|\bUnited States\b|\bUS Congress\b', 'jp': r'일본|\bJapan(?:ese)?\b',
                 'gb': r'영국|\b(?:British|UK)\b', 'au': r'호주|\bAustralia\w*\b', 'eu': r'유럽연합|\bEU\b'}
OCC = r'통화감독청|통화감독국|(?<![A-Za-z])OCC(?![A-Za-z])|Comptroller of the Currency'
TRUST = r'신탁\s*은행|트러스트\s*뱅크|\btrust banks?\b'
LIST = r'등재|명단.{0,20}포함|목록.{0,20}포함|이름을\s*올|명부.{0,12}등록|\b(?:listed|listing|appears?|appeared|added|included|joins?)\b'
ACTIVE = r'영업\s*중|운영\s*중|활성|가동\s*중|\bactive\b'
OFFICIAL = r'공식|명단|목록|명부|\b(?:list|records|directory|register|roster)\b'
CHAIN = r'블록체인|분산원장|토큰화|blockchain|distributed ledger|tokeni[sz]ed'
LINK = r'연결|연계|연동|상호\s*운용|함께\s*(?:활용|운영)|connect\w*|interoperab\w*|work with|alongside|integrat\w*'
SPEECH = r'발언|설명|언급|강조|소개|논의|밝혔|\b(?:said|described|discussed|explained|spoke|referenced|highlighted)\b'
JOIN = r'참여|참가|합류|가입|연결|연동|\b(?:joins?|joined|connected|integrates?|integrated)\b'
SETTLE = r'송금|이체|결제|정산|지급|\b(?:payments?|settlements?|transfers?|remittances?)\b'
APPROVE = r'승인|인가\s*(?:취득|획득)|심사.{0,4}통과|허가\s*획득|\b(?:approves?|approved|approval|licensed|granted|cleared)\b'
CRYPTO = r'가상자산|디지털자산|암호화폐|크립토|\bcrypto\w*|\bdigital assets?\b|\bvirtual assets?\b'
VENUE = r'거래소|\bexchanges?\b'
LOSS = r'해킹|도난|탈취|보호|피해|\b(?:hacks?|theft|protect\w*|security breaches)\b'
PROPOSE = r'제안|권고|요구|촉구|추진|\b(?:propos\w*|urge\w*|asks?|asked|wants?|recommend\w*)\b'
COVER = r'기금|보험|보상|배상|\b(?:fund(?:ed|ing)?|insurance|compensation|insure)\b'
PUBLIC = r'의회|국회|위원회|금융당국|정부|감독원|\b(?:government|parliament\w*|committee|regulator|lawmakers)\b'
NEGATIVE = (r'철회|거부|거절|거짓|오보|탈퇴|부인|하지\s*않|하지\s*못|제외|취소|불허|'
            r'\b(?:denied|failed to|not (?:yet )?(?:listed|approved|active|joining)|does not|did not|not been|never (?:joined|approved|listed)|removed|withdrawn|rejected|fake)\b')
NEW_STAGE = (r'신청|예비|조건부|심사\s*중|대기|계획|유예|연기|검토|보류|철회|취소|갱신|정정|추가\s*인가|'
             r'\b(?:appl(?:y|ies|ied|ication)|preliminary|conditional|pending|seeks?|awaits?|plans?|renewal|revoked|revis\w*)\b')
NOISE = r'전망|예측|시세|가격|단순\s*통계|사기\s*피해액|모음|루머|추측|광고|\b(?:price|prediction|rumou?rs?|forecast|sponsored|airdrop|presale)\b|[?？]'


def one(patterns, text):
    found = names(patterns, text)
    return next(iter(found)) if len(found) == 1 else None


@lru_cache(maxsize=4096)
def _key(title):
    # Key the actor and particular action, never a ticker or generic partner.
    if not title or re.search(NEGATIVE + '|' + NOISE, title, re.I):
        return None
    if (_all(title, TRUST, LIST, OCC + r'|미국.{0,10}감독|\bUS banking regulator\b')
            and not re.search(NEW_STAGE, title, re.I)):
        issuer = one(TRUSTS, title)
        if issuer:
            return REGISTER, issuer
    rail = one(RAILS, title)
    bank = one(BANKS, title) if rail or re.search(CHAIN, title, re.I) else None
    if (bank and rail and re.search(LINK + '|' + SPEECH, title, re.I)
            and not re.search(r'신규\s*개시|운영\s*개시|서비스\s*출시|launch(?:es|ed)?|goes live', title, re.I)):
        return RAIL, bank, rail
    network = one(PLATFORMS, title) if bank else None
    if bank and network and _all(title, CHAIN, JOIN, SETTLE) and not re.search(NEW_STAGE, title, re.I):
        return NETWORK, bank, network
    authority = one(AUTHORITIES, title)
    venue = one(EXCHANGES, title) if authority else None
    if authority and venue and re.search(APPROVE, title, re.I) and not re.search(NEW_STAGE, title, re.I):
        return PERMIT, venue, authority
    country = one(JURISDICTIONS, title) if re.search(VENUE, title, re.I) else None
    if country and _all(title, CRYPTO, VENUE, LOSS, PROPOSE, COVER):
        return FUND, country
    return None


def scope(title):
    key = _key(title)
    return key[0] if key else ''


def announcement(title, summary=''):
    # A later adoption, loss of status, decision, or launch needs its own review.
    if re.search(NEW_STAGE + r'|발효|개시|상용화|의결|시행|도입|정식\s*출시|승인\s*이후|'
                 r'\b(?:launch\w*|enact\w*|adopts?|rolls? out|effective|revers\w*)\b', title, re.I):
        return None
    key = _key(title)
    if key and key[0] == FUND:
        full = title + ' ' + (summary or '')
        if re.search(r'의회|국회|parliament\w*|lawmakers?|congress\w*', full, re.I):
            return (*key, 'legislature')
        if re.search(r'금융당국|감독원|regulat(?:or|ory)', full, re.I):
            return (*key, 'regulator')
        return None
    return key


def supports(kind, title, line, passage):
    key = _key(title)
    if not key or key[0] != kind or re.search(NEGATIVE, line, re.I):
        return False
    if kind == REGISTER:
        return (names(TRUSTS, line) == {key[1]} and _all(line, TRUST, LIST + '|' + OFFICIAL)
                and _all(passage, OCC, ACTIVE, OFFICIAL) and not re.search(r'신청만|조건부\s*승인만|not yet active|still pending', line, re.I)
                and (dates(passage) or re.search(r'(?:인가번호|charter (?:number|no\.?))\s*#?\d{3,}', passage, re.I)))
    if kind == RAIL:
        return (key[1] in names(BANKS, passage) and key[2] in names(RAILS, line)
                and _all(passage, LINK, SPEECH, CHAIN)
                and not re.search(r'가정일\s*뿐|루머|허위|never (?:said|discussed|mentioned|spoke|confirmed)|언급하지|발언한 적 없|fabricated|rumou?r', passage, re.I))
    if kind == NETWORK:
        return (key[1] in names(BANKS, line) and key[2] in names(PLATFORMS, line)
                and _all(line, JOIN, SETTLE + '|' + CHAIN)
                and _all(passage, SETTLE, CHAIN, r'국경|국제|실시간|시간\s*이체|해외|cross.border|real.time|round.the.clock|24/7')
                and not re.search(NEW_STAGE + r'|시범|pilot|testnet|plans to|set to|will join', line, re.I))
    if kind == PERMIT:
        return (key[1] in names(EXCHANGES, line) and key[2] in names(AUTHORITIES, line)
                and _all(line, APPROVE) and _all(passage, CRYPTO, VENUE + r'|거래\s*서비스|trading')
                and not re.search(r'조건부|신청|예비|승인\s*(?:예정|기대)|pending|conditional|seeking|await|applied', line, re.I))
    if kind == FUND:
        return (key[1] in names(JURISDICTIONS, passage) and _all(line, PROPOSE, PUBLIC)
                and _all(passage, CRYPTO, LOSS, VENUE, r'보상|보험|보호\s*기금|compensation|insurance|protection fund',
                         r'부담|자체\s*조성|출연|industry.funded|bear the cost|funded by exchanges|platforms.{0,65}finance')
                and not re.search(r'통계|피해\s*집계|가짜|rumou?r|lobbyists?', line, re.I))
    return False


def _effective_roster_dates(body):
    # A filing, a charter's effective date and a list's cutoff can differ.
    days = set()
    for match in re.finditer(r'\bas of\s+(?:' + DATE + r')|(?:' + DATE + r')\s*기준', body, re.I):
        context = body[max(0, match.start() - 100):match.end() + 100]
        if re.search(OFFICIAL + '|' + TRUST, context, re.I):
            days.update(dates(match[0]))
    return days


def _roster_date_ok(body, text):
    # Never silently substitute the filing date, a later media mention or a
    # year inferred by the writer for an explicit list cutoff.
    cutoffs = _effective_roster_dates(body)
    claimed = dates(text)
    if cutoffs and (len(claimed) != 1 or not claimed <= cutoffs):
        return False
    if claimed and not cutoffs:
        return False
    if re.search(r'20\d{2}[./-]\d', text):
        return False
    for year in re.findall(r'(20\d{2})년', text):
        if not re.search(r'(?:as of\s+(?:' + DATE + r'),?\s+' + year + r'\b|'
                         + year + r'년\s*(?:' + DATE + r')\s*기준)', body, re.I):
            return False
    return True


def _registry_numbers_ok(body, text):
    # Only identifiers with an explicit matching type may reach a caption.
    found = set()
    for field in (r'인가\s*번호|차터\s*번호|charter (?:number|no\.?)', r'RSSD|금융기관\s*식별번호'):
        labels = re.findall('(?:' + field + r')[^0-9\n]{0,12}(\d{3,10})', text, re.I)
        for number in labels:
            if not re.search(r'(?:' + field + r')[^\d\n]{0,20}(?<!\d)' + number + r'(?!\d)|'
                             + r'(?<!\d)' + number + r'(?!\d)[^\d.\n]{0,23}(?:' + field + ')', body, re.I):
                return False
        found.update(labels)
    return set(re.findall(r'\d{5,}', text)) <= found


def _rail_caption(key, body, text):
    # A bank can be a customer of both services. Never turn its executive's
    # discussion of compatibility into a live integration with a specific coin.
    clauses = re.split(r'(?<=[.!?])\s+|\n+', text)
    if (names(BANKS, text) != {key[1]} or names(RAILS, text) != {key[2]}
            or not _all(text, CHAIN, LINK, SPEECH)
            or re.search(r'공식\s*연결|직접|직결|통합|상용화|지원\s*개시|편입|신규|정식\s*(?:연결|연동)|'
                         r'(?:연동|연결)(?:했|함|됐|됨|돼)|도입|채택|확정|발표|출시|구축|완료|사용\s*중|오늘|최근|방금', text)):
        return False
    for sentence in clauses:
        if not re.search(r'토큰(?!화)|리플|스테이블코인|비트코인|이더리움|XRP|RLUSD|USDC|USDT', sentence, re.I):
            continue
        if (names(RAILS, sentence) or not re.search('수탁|보관', sentence)
                or re.search('이체|송금|결제|공동|발행|교환|연동|이용|취급', sentence)):
            return False
        assets = re.findall(r'XRP[L]?|RLUSD|USDC|USDT|이더리움|비트코인', sentence, re.I)
        for asset in assets:
            if not any(key[1] in names(BANKS, line) and _all(line, r'\b' + asset + r'\b', r'수탁|custody', r'지원|supports?|provides?')
                       and not re.search(r'예정|계획|계약\s*검토|does not|plans to|will support', line, re.I)
                       for line in re.split(r'(?<=[.!?])\s+|\n+', body)):
                return False
    return True


def caption_reason(kind, title, body, text):
    key = _key(title)
    if not key or key[0] != kind or re.search(NOISE + r'|시세|수익률|추천|급등|수혜|사상\s*최대|곧바로|전면\s*허용|공식\s*채택|전격', text, re.I):
        return '금융기관 발표의 사실관계와 해석 구분 필요'
    if not dates(text) <= dates(body):
        return '원문에 없는 발표 일자'
    if kind == REGISTER:
        if (names(TRUSTS, text) != {key[1]} or not _all(text, TRUST, OCC, LIST, OFFICIAL)
                or not _roster_date_ok(body, text)
                or not _registry_numbers_ok(body, text)
                or re.search(r'신규|최초|새로|승인|인가(?:를|가|받|했|\s*획득|\s*발효)|직접|예금|마스터|계좌|결제망|연준|FedNow|영업\s*(?:개시|시작)|효력|획득|취득', text, re.I)):
            return '명단 등재·인가와 연준 결제망 접근 구분 필요'
    if kind == RAIL and not _rail_caption(key, body, text):
        return '은행의 상호운용 설명과 수탁 지원·실제 결제망 연결 구분 필요'
    if kind == NETWORK:
        if (names(BANKS, text) != {key[1]} or names(PLATFORMS, text) != {key[2]}
                or not _all(text, CHAIN, JOIN, SETTLE)
                or re.search(r'달러|조원|총액|시범|수혜|독점|도입할|확장할|예상', text)):
            return '참여 은행과 결제망 전체 실적 구분 필요'
    if kind == PERMIT:
        if (names(EXCHANGES, text) != {key[1]} or names(AUTHORITIES, text) != {key[2]} or not re.search(APPROVE, text)
                or re.search(r'예비|신청|검토|출시(?:함|했)|개시(?:함|했)|이미\s*운영|시작(?:함|했)|영업\s*중|거래가\s*가능|인가\s*획득', text)):
            return '현지 금융당국의 승인과 실제 서비스 개시 구분 필요'
    if kind == FUND:
        if (names(JURISDICTIONS, text) != {key[1]}
                or not _all(text, PUBLIC, CRYPTO, VENUE, COVER, PROPOSE, r'부담|출연|자체\s*조성')
                or re.search(r'의무화|확정|전액|시행|통과|원금|보장|도입함|재정\s*지원|피해액|정부\s*부담', text)):
            return '거래소 부담의 고객 보호 권고와 보상 확정 구분 필요'
    return ''
