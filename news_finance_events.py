"""Source-backed changes to financial services, public policy and network software."""
from datetime import datetime, timezone
from functools import lru_cache
import re

from news_dec26_scope import _all
import news_digital_policy as digital
from news_verified_events import BANKS

# The existing release guard checks both the feed and the original page date.
ENABLED_AT = datetime(2026, 12, 28, 19, 10, tzinfo=timezone.utc)
SERVICE = '금융기관 가상자산 서비스 출시'
RESUME = '거래소 서비스 재개'
DEAL = '금융기관 디지털자산 기업 인수·매각'
TAX = '디지털자산 세무당국 지침'
FX = '공식 외환스와프 조치'
SECURITY = '금융권 핵심 시스템 보안 전환'
POLICY = '한국은행 공식 통화정책 운용 방향'
RELEASE = '주요 네트워크 소프트웨어 배포'

NOTES = {
    SERVICE: '기관·기능·고객 범위를 명시한다. 보유 자산 조회와 실제 거래·수탁을 구분한다. 투자 권유, 예금 상품 광고는 제외한다.',
    RESUME: '거래소와 재개된 기능을 적는다. 입출금과 매매, 일부 종목과 전체, 예정과 실제 재개를 구분한다. 가격 반응은 생략한다.',
    DEAL: '인수·매각 주체와 대상 회사, 알려진 지분과 거래 단계를 적는다. 단독 보도는 보도 주체를 밝히고 방침이나 계약을 거래 완료로 바꾸지 않는다.',
    TAX: '국가·세무당국과 적용 대상을 명시하고 면제·감면 조건과 시행 시점을 보존한다. 기존 세제 해석을 신규 세금 도입으로 쓰지 않는다.',
    FX: '외환당국과 상대방, 체결·연장·한도 변경을 구분한다. 계약 한도와 실제 집행액을 구별하며 환율 전망은 생략한다.',
    SECURITY: '금융당국과 대상 결제망·은행 시스템을 명시한다. 단계별 계획과 실제 적용을 구별한다. 코인 상장 심사와 혼동하지 않는다.',
    POLICY: '한국은행의 공식 운용 방향과 물가 판단을 한국은행에 귀속한다. 물가 목표와 전망·실측치를 구별하고 금리 결정으로 단정하지 않는다.',
    RELEASE: '네트워크와 실제 배포한 클라이언트나 노드 소프트웨어를 밝힌다. 업데이트 배포와 메인넷 활성화, 예정과 완료를 구분한다.',
}
TOPICS = {
    SERVICE: ('가상자산', '디지털자산', '거래소', '통합조회', '수탁', '지갑', '포트폴리오', 'NH올원뱅크'),
    RESUME: ('거래소', '가상자산', '입출금', '매매', '출금'),
    DEAL: ('가상자산', '디지털자산', '인수', '매각', '노무라홀딩스', '레이저디지털', '마렉스'),
    TAX: ('토큰화', '가상자산', '암호화폐', '펀드', '과세', '거래세', '인지세', '세무당국', '국세청', 'HMRC', 'SDRT'),
    FX: ('한국은행', '외환당국', '재정경제부', '국민연금', '국민연금공단', '외환스와프', '통화스와프', '외환시장'),
    SECURITY: ('금융위원회', '금융당국', '금융권', '인터넷뱅킹', '카드결제', '양자내성암호', '결제망', '보안'),
    POLICY: ('한국은행', '기준금리', '통화정책', '물가상승률', '물가', '금융안정'),
    RELEASE: ('클라이언트', '소프트웨어', '업그레이드', '메인넷', '노드', '업데이트', '테스트넷'),
}

# Open-ended title detection; aliases only make a cross-language match stronger.
ACTORS = {
    '고팍스': r'고팍스|\bGopax\b', '업비트': r'업비트|\bUpbit\b', '빗썸': r'빗썸|\bBithumb\b',
    '코인원': r'코인원|\bCoinone\b', '코빗': r'코빗|\bKorbit\b', '크라켄': r'크라켄|\bKraken\b',
    '바이낸스': r'바이낸스|\bBinance\b', '코인베이스': r'코인베이스|\bCoinbase\b',
    '바이비트': r'바이비트|\bBybit\b', 'OKX': r'오케이엑스|\bOKX\b',
}
BANK_ALIASES = {
    'NH농협은행': r'(?:NH\s*)?농협은행|\b(?:NH\s+)?NongHyup Bank\b',
    'KB국민은행': r'(?:KB\s*)?국민은행|\b(?:KB\s+)?Kookmin Bank\b',
    '신한은행': r'신한은행|\bShinhan Bank\b', '하나은행': r'하나은행|\bHana Bank\b',
    '우리은행': r'우리은행|\bWoori Bank\b', 'JP모건': r'JP\s*모[건간]|\bJP\s*Morgan\b',
    '노무라': r'노무라|\bNomura\b', '피델리티': r'피델리티|\bFidelity\b',
    '스탠다드차타드': r'스탠다드차타드|\bStandard Chartered\b',
    '블랙록': r'블랙록|\bBlackRock\b', 'SBI': r'에스비아이|(?<![A-Za-z])SBI(?![A-Za-z])',
}
NETWORKS = {
    '이더리움': r'이더리움(?!\s*클래식)|\bEthereum\b(?! Classic)',
    '비트코인': r'비트코인(?!\s*캐시)|\bBitcoin\b(?! Cash)',
    'XRP레저': r'XRP\s*레저|리플\s*원장|\b(?:XRPL|XRP Ledger)\b',
    '솔라나': r'솔라나|\bSolana\b', '스텔라': r'스텔라|\bStellar\b',
    '카르다노': r'카(?:르다|다)노|\bCardano\b', '트론': r'트론|\bTron\b',
    'BNB체인': r'BNB\s*(?:체인|Chain)', '플레어': r'플레어\s*네트워크|\bFlare Network\b',
}
TOPICS[RESUME] += tuple(ACTORS)
TOPICS[SERVICE] += tuple(BANK_ALIASES)
TOPICS[DEAL] += tuple(BANK_ALIASES)

FUND = r'토큰화(?:된)?\s*(?:증권|펀드|자산|채권|주식)|\btokeni[sz]ed (?:funds?|shares?|securities|bonds?|assets?)\b'
ASSET = digital.ASSET.pattern + '|' + FUND + r'|비트코인|이더리움|\b(?:BTC|Bitcoin|Ethereum)\b'
EXCHANGE = '|'.join(ACTORS.values()) + r'|가상자산\s*거래소|암호화폐\s*거래소|\bcrypto(?:currency)? exchange\b'
BANK = '|'.join(BANK_ALIASES.values()) + r'|은행|뱅크|증권사|금융그룹|금융지주|자산운용|\b(?:bank|asset manager|financial group|securities)\b'
TRACK = r'조회|한눈에|포트폴리오|\b(?:view|track\w*|portfolio|aggregat\w*)\b'
PRODUCT = TRACK + r'|수탁|커스터디|지갑|거래\s*서비스|결제\s*서비스|\b(?:custody|wallet|trading service|payments? service)\b'
LAUNCH = r'출시|지원|도입|선보|개시|오픈|시작|연동|\b(?:launch\w*|rolls? out|introduc\w*|enables?|unveil\w*|adds?|starts?)\b'
REOPEN = r'재개|다시\s*열|정상화|복구|\b(?:resum\w*|reopen\w*|restor\w*|restart\w*|back online)\b'
SERVICE_RESTART = r'(?:일부|전체|부분)\s*(?:거래소\s*)?서비스|\b(?:limited|crypto|exchange) services?\b'
OPERATIONS = r'입출금|입금|출금|매매|주문|거래\s*(?:재개|서비스)|\b(?:deposits?|withdrawals?|trading|orders?)\b'
UNIT = r'자회사|계열사|사업부|지분|전문기업|수탁사|거래소|운용사|업체|\b(?:subsidiary|business|division|unit|stake|exchange|firm|custodian|company|platform)\b'
SALE = r'인수|매각|매각키로|사들인다|\b(?:acquir\w*|acquisition|divest\w*|sells?|sold|sale of|buys?|bought|takeover)\b'
SELL = r'매각|\b(?:sell\w*|sold|sale|divest\w*)\b'
TAX_ASSET = ASSET
TAX_TERMS = r'과세|세금|세제|세법|거래세|인지세|소득세|부가세|납세|세무|비과세|면세|\b(?:tax\w*|stamp duty|SDRT|VAT)\b'
TAX_OFFICE = r'국세청|재무부|조세당국|세무\s*당국|과세\s*당국|관세청|기재부|재정경제부|\b(?:HMRC|IRS|treasury|revenue service|tax authorit\w*|revenue & customs)\b'
TAX_STEP = r'명확|구체화|개정|확정|지침|유권해석|시행|신설|면제\s*조건|제출\s*의무|발표|\b(?:clarif\w*|guidance|exemption|revis\w*|updat\w*|finali[sz]\w*|enact\w*|applies|publishe[ds]|issues?|implements?)\b'
PLACES = digital.PLACE.pattern + r'|(?<![가-힣])[英美日](?=[ ,])'
FX_AUTH = BANKS['한국은행'] + r'|외환\s*당국|재정경제부|기재부|중앙은행|국민연금|\b(?:central bank|NPS|National Pension Service|FX authorities)\b'
SWAP = r'(?:외환|통화|외화)\s*스(?:와프|왑)|\b(?:FX|currency|foreign exchange) swaps?\b'
FX_STEP = r'연장|재계약|체결|갱신|신설|한도.{0,8}(?:확대|축소|조정)|\b(?:extend\w*|renew\w*|sign\w*|establish\w*|expand\w*)\b'
SECTOR = r'금융(?:권|위|당국|사|기관|감독원)|금감원|은행권|결제망|인터넷뱅킹|카드\s*결제|\b(?:financial (?:sector|regulators?|institutions?)|banking|card payments?|payment networks?)\b'
PQC = r'양자\s*내성|양자\s*컴퓨터.{0,20}암호|PQC|post.quantum|quantum.resistant'
CONTROL = PQC + r'|다중\s*인증|이중\s*인증|보안\s*(?:표준|인증|기준)|multi.factor authentication|security standards?'
SEC_STEP = r'단계적|전환|도입|적용|추진|의무화|바꾼|\b(?:migrat\w*|adopt\w*|introduc\w*|mandat\w*|rolls? out|transition\w*)\b'
DIRECTION = r'통화(?:신용)?\s*정책\s*(?:운영|운용)\s*방향|고물가.{0,22}금리\s*결정|(?:물가상승률|물가\s*상승률).{0,12}(?:목표|웃돌|상회)'
CLIENT = r'클라이언트|노드\s*(?:소프트웨어|업데이트|버전)|코어\s*(?:버전|v?\d)|\b(?:clients?|node software|core v?\d|node upgrade|validator software)\b'
DISTRIBUTE = r'배포|공개|정식\s*출시|업데이트\s*(?:제공|발표|완료)|\b(?:releases?|released|rolls? out|shipped|ships|publishe[ds]|deploy(?:s|ed))\b'
EXCLUDE = (r'전망치|목표가|차트|시세|주가|속보\s*모음|가격\s*전망|급등|급락|추천|에어드롭|이벤트|프로모션|'
           r'관측|가능성|불투명|미확인|루머|풍문|가짜|사칭|단순\s*검토|가능할까|광고성|[?？]|'
           r'\b(?:price|rally|surge[sd]?|plunge[sd]?|rumou?rs?|unconfirmed|airdrop|sponsored|giveaway|'
           r'how to|could|might|forecast|opinion|explainer|preview|roundup|predictions?)\b')
DENIED = (r'사실무근|무산|철회|부인|취소|연기|보류|미정|재개\s*불가|재개하[지진]\s*않|'
          r'\b(?:denies|denied|refutes?|cancelled|canceled|postpon\w*|not yet|no plans? to|will not|did not)\b')

RULES = {
    RESUME: (EXCHANGE, OPERATIONS + '|' + SERVICE_RESTART, REOPEN),
    SERVICE: (BANK, ASSET, PRODUCT, LAUNCH),
    DEAL: (BANK, ASSET, UNIT, SALE),
    TAX: (TAX_ASSET, TAX_TERMS, TAX_STEP, TAX_OFFICE + '|' + PLACES),
    FX: (SWAP, FX_AUTH, FX_STEP),
    SECURITY: (CONTROL, SECTOR, SEC_STEP),
    POLICY: (BANKS['한국은행'], DIRECTION),
    RELEASE: (CLIENT, '|'.join(NETWORKS.values()), DISTRIBUTE),
}


def _has(pattern, text):
    return bool(re.search(pattern, text, re.I))


def _first(table, text):
    matches = ((m.start(), key) for key, pattern in table.items() if (m := re.search(pattern, text, re.I)))
    return min(matches, default=(0, ''))[1]


def _country(text):
    if _has(r'(?<![가-힣])英(?=[ ,])|HMRC|영국|United Kingdom', text):
        return 'uk'
    if _has(r'(?<![가-힣])美(?=[ ,])|\bIRS\b|미국', text):
        return 'us'
    if _has(r'(?<![가-힣])日(?=[ ,])|일본', text):
        return 'jp'
    match = digital.PLACE.search(text)
    return match.lastgroup if match else ''


DEAL_TARGETS = {
    'laser-digital': r'레이저\s*디지털|\bLaser Digital\b',
    'bitstamp': r'비트스탬프|\bBitstamp\b',
    'coincheck': r'코인체크|\bCoincheck\b',
    'metaco': r'메타코|\bMetaco\b',
    'bitgo': r'비트고|\bBitGo\b', 'fireblocks': r'파이어블록스|\bFireblocks\b',
    'dunamu': r'두나무|\bDunamu\b',
}


def _named_deal(title):
    # An abbreviated headline can omit the sector. Require a named financial
    # institution as well as a direct sale of the named company or its shares.
    # PROOF still requires the sector, business unit, parties and transaction.
    if not _has(SALE, title) or not _first(BANK_ALIASES, title):
        return False
    target = _first(DEAL_TARGETS, title)
    if not target:
        return False
    company = '(?:' + DEAL_TARGETS[target] + ')'
    return _has(r'\b(?:sell[s]?|sold|acquire[ds]?|buys?|bought|sale of|acquisition of)\s+'
                r'(?:its\s+|a stake in\s+)?' + company +
                r'(?!\s+(?:crypto |custody |brokerage )?(?:tokens?|coins?|products?|services?|wallets?|funds?|bonds?))', title) or _has(
                    company + r'(?:의)?\s*(?:지분\s*(?:전량|일부|\d+(?:\.\d+)?%)?\s*)?(?:을|를)?\s*(?:매각|인수)', title)


@lru_cache(maxsize=4096)
def scope(title):
    if not title or _has(EXCLUDE + '|' + DENIED, title):
        return ''
    for kind, patterns in RULES.items():
        if not _all(title, *patterns) and not (kind == DEAL and _named_deal(title)):
            continue
        if kind in (SERVICE, RESUME, RELEASE, DEAL) and _has(
                r'재개\s*(?:요청|예정|계획)|검토|추측|준비\s*중|기대|전망|회복세|매수세|매도세|가격|배포\s*예정|출시\s*예정|'
                r'\b(?:will resume|will release|plans? to (?:release|resume)|expects?|may|weighs?|considers?|explores?|seeks?|hopes?|calls for|ready to|prepares? to)\b', title):
            return ''
        if kind == SERVICE and _has(r'상장|이자율|특판|출시설|상금|리워드|\b(?:listing|betting|prediction markets?|rewards?|prize)\b', title):
            return ''
        if kind == DEAL and _has(r'보유량|목표가|자사주|매매|처분설|매각설|인수설|\b(?:rumors?|holdings of|stock price)\b', title):
            return ''
        if kind == TAX and _has(r'절세|세테크|세무사|전문가|투자법|신고법|신고\s*방법|tax tips|tax strategy', title):
            return ''
        if kind == POLICY and _has(r'금리.{0,6}(?:인상|인하|동결)|증권|전문가|설문|이코노미스트|금리\s*전망', title):
            return ''
        if kind == SECURITY and _has(r'상장\s*심사|주식|보안주|수혜|피해액|솔루션\s*판매|listing review', title):
            return ''
        return kind
    return ''


# The same actor, object and action must be reported together in the actual article.
# Do not let an RSS snippet, a title echo or a list of related stories stand in for it.
def _passages(body):
    last = ''
    for piece in re.split(r'(?<=[.!?。])\s+|\n+', body):
        piece = piece.strip()
        if piece:
            yield (last + ' ' + piece)[-850:] if last else piece[:850]
        last = piece if len(piece) < 450 else ''


def _actor(kind, text):
    if kind == RELEASE:
        return _first(NETWORKS, text)
    if kind == TAX:
        return _country(text)
    if kind == RESUME:
        operator = re.sub(r"\b[\w-]+[- ]owned\s+|[가-힣A-Za-z]+\s*(?:산하|소유의)\s+", "", text, flags=re.I)
        return _first(ACTORS, operator)
    if kind in (SERVICE, DEAL):
        return _first(BANK_ALIASES, text)
    return ''


PROOF = {
    **RULES,
    RESUME: (EXCHANGE, OPERATIONS, REOPEN),
    TAX: (TAX_ASSET, TAX_TERMS, TAX_OFFICE, TAX_STEP),
    FX: (SWAP, FX_STEP, r'외환\s*당국|중앙은행|한국은행|재정경제부|기재부|central bank|FX authorities|Bank of Korea'),
    SECURITY: (CONTROL, SECTOR, SEC_STEP, r'금융(?:위원회|위|당국|감독원)|금감원|은행연합회|중앙은행|regulators?|financial authorities|central bank'),
    POLICY: (BANKS['한국은행'], r'통화(?:신용)?\s*정책|기준금리', r'운영|운용|결정|발표|밝혔', r'물가|금융\s*안정'),
}


def _matches_action(kind, title, body):
    actor = _actor(kind, title)
    if actor and kind == TAX:
        return actor == _country(body)
    if actor:
        pattern = (NETWORKS if kind == RELEASE else BANK_ALIASES if actor in BANK_ALIASES else ACTORS)[actor]
        if not _has(pattern, body):
            return False
    if kind == RESUME:
        if _has(r'재개\s*(?:예정|계획)|재개할\s*예정|\b(?:will resume|plans? to resume|to reopen)\b', body):
            return False
        return all(not _has(term, title) or _has(term, body) for term in (TRANSFER, TRADE))
    if kind == RELEASE:
        if _has(r'배포할\s*예정|아직\s*배포하지|배포\s*(?:전|예정|계획)|\b(?:to release|will release|scheduled for release|plans? to release)\b', body):
            return False
        version = re.search(VERSION, title, re.I)
        return not version or version[1].casefold() in body.casefold()
    if kind == SERVICE and _has(TRACK, title):
        return _has(TRACK, body)
    if kind == DEAL:
        target = _first(DEAL_TARGETS, title)
        if target and not _has(DEAL_TARGETS[target], body):
            return False
        if _has(SELL, title) and not _has(SELL, body):
            return False
        return not _has(r'검토만|단순\s*검토|합의하지\s*않|no agreement', body)
    if kind == SECURITY and _has(PQC, title):
        return _has(PQC, body)
    if kind == FX:
        if _has(r'국민연금|NPS|National Pension', title) and not _has(r'국민연금|NPS|National Pension', body):
            return False
        if _has(r'연장|갱신|extend|renew', title):
            return _has(r'연장|갱신|extend|renew', body)
    return True


def evidence_reason(kind, title, body):
    for part in _passages(body[:4200]):
        if part == title or _has(DENIED, part):
            continue
        if _all(part, *PROOF[kind]) and _matches_action(kind, title, part):
            return ''
    return f'{kind} 원문에서 기관·대상·조치 확인 불가'


def swap_background(title, text):
    """Ignore only the rationale and historical origin of an official swap."""
    if _has(r'변동성|금리', title):
        return text
    text = re.sub(r'변동성\s*확대(?=\s*시\s*(?:외환)?시장\s*안정)', '변동폭 증가', text)
    # Original agreement history may mention a previous tightening cycle.
    return re.sub(r'((?:외환|통화)\s*스(?:와프|왑)[^.!\n]{0,65})금리\s*(?:인상|인하)'
                  r'(?=[^.!\n]{0,42}20\d\d년[^.!\n]{0,40}(?:처음|최초)\s*(?:시작|체결|도입))',
                  r'\1통화정책 변화', text)


def caption_reason(kind, title, body, text):
    if kind not in NOTES:
        return ''
    raw = text.replace('#', '')
    if not raw or not body:
        return '금융·네트워크 원문 또는 요약 누락'
    actor = _actor(kind, title)
    if actor and kind in (RESUME, SERVICE, DEAL, RELEASE) and _actor(kind, raw) != actor:
        return '제목의 기관·네트워크와 요약 불일치'
    if kind == SERVICE and _has(TRACK, title) and (not _has(r'조회|한눈에|확인', raw) or _has(
            r'매매\s*가능|직접\s*(?:매수|거래)|거래\s*서비스\s*(?:개시|출시)', raw)):
        return '조회와 실제 거래 구분 필요'
    if kind == RESUME and (not _has(REOPEN, raw) or (
            _has(r'일부|순차|부분|select(?:ed)?|partial|phased', title + ' ' + body) and
            not _has(r'일부|순차|부분|단계|한정|\d+\s*종', raw))):
        return '서비스 재개 범위 확인 필요'
    if kind == DEAL and _has(r'인수\s*완료|매각\s*완료|거래\s*종결|넘겼|인수했|매각했', raw) and not _has(
            r'(?:인수|매각|거래)\s*(?:완료|종결)|completed (?:the )?(?:deal|sale|acquisition)|closed the deal', body):
        return '인수·매각 완료 원문 미확인'
    if kind == TAX and not _all(raw, TAX_TERMS, TAX_ASSET):
        return '과세 대상과 세제 조치 확인 필요'
    if kind == TAX and _has(r'면제|감면|비과세', raw):
        if not _has(r'경우|조건|요건|때|한해|하면|한정|대상|에만', raw):
            return '세제 특례 적용 조건 누락'
        if _all(body, r'notifi\w*', r'register', r'SDRT|stamp duty') and not _all(
                raw, r'통지|알리|알려|신고|통보', r'명부|등록부|등록\s*기록'):
            return '운용사 통지와 소유자 명부 갱신 조건 필요'
    if kind == FX and (not _has(SWAP, raw) or (_has(r'한도|ceiling|limit|up to', body) and _has(r'\d+\s*(?:억|조|달러|원)', raw) and not _has(r'한도|최대|상한', raw))):
        return '외환스와프 한도와 집행액 구분 필요'
    if kind == POLICY and (not _all(raw, BANKS['한국은행'], r'통화정책|물가|금융\s*안정') or _has(
            r'금리.{0,14}(?:인하|인상|동결|확정)|금리\s*전망|예측|목표가|매수|주가|시세|차트|환율\s*전망', raw)):
        return '한국은행의 정책 방향과 금리 결정 구분 필요'
    if kind == SECURITY and not _all(raw, CONTROL, SECTOR, SEC_STEP):
        return '금융권 보안 전환 대상 확인 필요'
    if kind == RELEASE and (not _all(raw, CLIENT, DISTRIBUTE) or _has(
            r'메인넷.{0,18}(?:완료|가동함|적용됨|활성화됨|활성화했)', raw)):
        return '소프트웨어 배포와 메인넷 활성화 구분 필요'
    return ''


# Only explicit subject, stage and counterparty/version keys can suppress an
# article before semantic review. Ambiguous cases continue to the usual review.
UPGRADES = {
    'glamsterdam': r'글[램렘]스터담|\bGlamsterdam\b',
    'fusaka': r'푸사카|\bFusaka\b', 'hegota': r'헤고타|\bHegot[aá]\b',
    'alpenglow': r'알펜글로[우]?|\bAlpenglow\b',
}
CLIENT_NAME = r'(?<![a-z])(?:geth|prysm|lodestar|lighthouse|teku|besu|nethermind|agave|rippled|reth)(?![a-z])'
VERSION = r'(?<![\w.])v?(\d+\.\d+\.\d+(?:[-+][a-z0-9.-]+)?)(?![\w.])'
TRANSFER = r'입출금|deposits? (?:and|&) withdrawals?'
TRADE = r'매매|매[수도]\s*주문|거래\s*재개|\b(?:trading|orders?)\b'


def _release_id(title, text):
    version = re.search(VERSION, title, re.I)
    client = re.search(CLIENT_NAME, title, re.I)
    if version and client:
        return client.group().casefold(), version[1].casefold()
    # Multiple client updates for the same scheduled fork. A single vendor
    # update or an unrelated hotfix must not swallow the batch report.
    if client or version or not _has(r'업그레이드|upgrade|hard fork|하드포크', title):
        return None
    fork = _first(UPGRADES, text)
    if not fork:
        return None
    number = re.search(r'(?<!\w)(\d+|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)'
                       r'\s*(?:개\s*(?:개발)?팀|개\s*클라이언트|client(?:s|\b))', title, re.I)
    if number:
        word = number[1].casefold()
        count = int(word) if word.isdigit() else 'zero one two three four five six seven eight nine ten eleven twelve'.split().index(word)
        if count > 1:
            return fork, count
    return None


def already_covered(candidate, published):
    """A narrower reprint adds no news. The opposite order can be a new stage."""
    if not (isinstance(candidate, tuple) and len(candidate) == 3 and candidate[0] == RESUME
            and isinstance(published, tuple) and len(published) == 3 and candidate[:2] == published[:2]):
        return False
    return (candidate[2] == 'transfers' and published[2] == 'transfers+orders'
            or candidate[2] == 'limited-service' and published[2] in ('transfers', 'transfers+orders'))


def announcement(title, summary=''):
    """Identity only for specific repeated announcements. Other pairs get full review."""
    title = title.replace('#', '')
    text = title + ' ' + summary.replace('#', '')
    if _has(r'정정|철회|변경|후속|추가\s*재개|revis\w+|correction|follow.up', title):
        return None
    kind = scope(title)
    if not kind:
        return None
    actor = _actor(kind, title)
    if kind == RESUME and actor:
        if _has(r'전면|모든\s*종목|fully|all (?:services|assets)', title):
            return kind, actor, 'full'
        # A particular asset or a later rollout needs a fresh event comparison.
        if _has(r'추가|확대|신규|변경|2차|원화|비트코인|이더리움|테더|'
                r'\b(?:BTC|ETH|XRP|USDT|KRW|USD|Bitcoin|Ethereum|additional|more|expands?)\b', title):
            return None
        if _all(title, TRANSFER, r'가상자산|암호화폐|일부|부분|서비스|보안|위협|한\s*달|해킹|crypto|partial|after \d+-day'):
            orders = _has(TRADE, title) and not _has(r'추후|나중에|아직|제외|trading (?:remains|still|to follow)', title)
            return kind, actor, 'transfers+orders' if orders else 'transfers'
        if _all(title, SERVICE_RESTART, r'일부|부분|limited|partial', r'중단|해킹|위협|hack|threat|halt|suspension'):
            return kind, actor, 'limited-service'
    if kind == SERVICE and actor and _has(TRACK, title):
        return kind, actor, 'portfolio'
    if kind == FX and _all(title, r'국민연금|National Pension|NPS', r'연장|갱신|extend|renew'):
        return kind, 'kr-pension', 'extension'
    if kind == POLICY and _has(r'물가', title) and _has(r'상당 기간|웃돌|상회|고물가', title):
        return kind, 'bok', 'outlook'
    if kind == SECURITY and _all(title, PQC, r'금융권|금융위|금융당국|금감원'):
        if not _has(r'완료|시행|발효|실제\s*적용|시범|테스트베드|테스트\s*시작|솔루션|제품|시연|납품', title):
            return kind, 'finance', 'quantum-plan'
    if kind == TAX and actor and _all(text, FUND, r'0\.5\s*%|SDRT|Stamp Duty Reserve Tax'):
        if _has(r'명확|지침|해석|clarif\w*|guidance|적용\s*(?:범위|조건|기준)', title):
            return kind, actor, 'fund-transfer-guidance'
    if kind == DEAL and actor:
        target = _first(DEAL_TARGETS, title)
        if target and not _has(r'완료|종결|승인|규제당국|closed|closes|completed|approv\w*', title):
            return kind, actor, target, 'sell' if _has(SELL, title) else 'buy'
    if kind == RELEASE and actor:
        batch = _release_id(title, text)
        if batch:
            return kind, actor, *batch
    return None
