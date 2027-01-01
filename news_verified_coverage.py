"""Evidence for network records, financial disclosures and public decisions.

A headline chooses the evidence to look for. It never supplies missing source
facts, relaxes the portfolio rules or grants permission to send a message.
"""
from datetime import datetime, timezone
from decimal import Decimal
from functools import lru_cache
import re

import news_market_rules as markets
import news_financial_disclosures as disclosures
import news_bank_events as banking
import news_exchange_oversight as oversight
import news_reported_actions as actions
import news_material_events as material
import news_public_actions as notices
import news_event_evidence as evidence
import news_economic_scope as economy

from news_coverage import coverage_scope
from news_dec26_scope import _all
from news_industry_evidence import _amounts
from news_world_policy import PARTIES


ENABLED_AT = datetime(2026, 12, 29, 20, 4, tzinfo=timezone.utc)
RECORD = '주요 네트워크의 첫 거래 건수 기록'
ASSETS = '지정 네트워크의 토큰화 실물자산 잔액'
STAKE = '대형 금융기관의 디지털자산 기업 지분 변동'
NOTICE = '토큰화 증권 분배에 따른 이용자 일정'
CLOSE = '가상자산 데이터 서비스의 실제 종료'
IMPERSONATION = '지갑 서비스 사칭 도구에 대한 공식 대응'
APPEAL = '국제기구의 무력 충돌 대응'
TALKS = '분쟁 당사국 정상의 직접 협상 발언'
RELIEF = '정부의 대출이자 지원 또는 금융규제 기한 변경'
TRADE = '정부가 발표한 월간 상품무역수지'
NOTES = {
    **economy.NOTES,
    **evidence.NOTES,
    **notices.NOTES,
    **material.NOTES,
    **actions.NOTES,
    **markets.NOTES,
    **disclosures.NOTES,
    **banking.NOTES,
    **oversight.NOTES,
    RECORD: '일반 거래량 집계와 구분해 최초 돌파·종전 기록 경신을 확인한다. 집계 기관·기준일·거래 건수를 밝힌다. 사용자 수, 결제 건수, 투자 수요로 해석하지 않는다.',
    ASSETS: '해당 원장에 올라간 토큰화 실물자산 잔액의 출처·기간·금액을 명시한다. 기초자산의 범위를 설명하고 신규 자금 유입·코인 시세로 바꾸지 않는다. 펀드 증감액과 구분한다.',
    STAKE: '투자 기관, 투자 대상 기업, 비교 기간과 주식 수 또는 지분 변화를 밝힌다. 주가 등락, 당일 매수나 코인 직접 보유로 바꾸지 않는다.',
    NOTICE: '토큰화 증권 분배 관련 입출금 중단과 잔액 확인 시간을 구별한다. 시간대와 일자를 명시한다. 분배 여부가 미정이면 조건부임을 밝힌다. 일반 상장·수익 홍보는 제외한다.',
    CLOSE: '사업자와 실제 종료된 가상자산 데이터 서비스를 명시한다. 일부 사업 종료를 법인 전체의 폐업으로 쓰지 않는다.',
    IMPERSONATION: '공식 지갑을 사칭한 도구와 제공사의 대응을 함께 설명한다. 공식 서비스 침해 부인을 빠뜨리지 않는다. 확인되지 않은 고객 피해나 공격 방법은 쓰지 않는다.',
    APPEAL: '국제기구 책임자의 긴급회의 발언과 요청 사항을 귀속한다. 무력 충돌 발생 및 안보리 결의 채택과 구분한다.',
    TALKS: '당사국 정상의 새 발언으로 귀속한다. 상대국 의사를 추정한 발언을 합의·종전 사실 또는 상대국 발표로 바꾸지 않는다.',
    RELIEF: '정부가 변경한 이자 지원 또는 금융규제 조치, 대상과 새 기한을 명시한다. 기준금리 변경과 구분한다.',
    TRADE: '통계기관, 해당 월, 상품수지 흑자·적자와 금액을 명시한다. 잠정·수정 여부 및 서비스 포함 여부를 구분한다. 근거 없는 역대 최대 표현은 생략한다.',
}
TOPICS = {
    **economy.TOPICS,
    **evidence.TOPICS,
    **notices.TOPICS,
    **material.TOPICS,
    **actions.TOPICS,
    **markets.TOPICS,
    **disclosures.TOPICS,
    **banking.TOPICS,
    **oversight.TOPICS,
    RECORD: ('온체인', '거래', '거래건수', '트랜잭션', '코인메트릭스', '블록체인', '신기록', '이더리움'),
    ASSETS: ('XRP레저', '이더리움', '스텔라', '토큰화', '실물연계자산', '실물자산', 'RWA', '스테이블코인'),
    STAKE: ('모건스탠리', 'JP모건', '골드만삭스', '블랙록', '피델리티', '뱅가드', '스트래티지', '비트마인', '주식', '지분', '미국'),
    NOTICE: ('바이낸스', '크라켄', '토큰화', '증권', '주식', '비스톡스', '엑스스톡스', '입출금', '분배금', 'USDT'),
    CLOSE: ('토큰터미널', '아르테미스', '암호화폐', '가상자산', '온체인', '데이터', '블록체인', '인수'),
    IMPERSONATION: ('비트겟월렛', '월렛', '지갑', 'AI', '가상자산', '보안', '사칭', '악성코드'),
    APPEAL: ('유엔', '안보리', '구테흐스', '국제법', '미국', '이란', '쿠바', '우크라이나', '러시아', '이스라엘', '공습'),
    TALKS: ('트럼프', '미국', '이란', '이스라엘', '러시아', '우크라이나', '쿠바', '종전', '휴전', '협상', '민주당', '공화당'),
    RELIEF: ('중국', '한국', '금융당국', '금융위원회', '금융감독원', '재정부', '인민은행', '대출이자', '중소기업', '부동산', 'PF', '금융규제'),
    TRADE: ('미국', '한국', '중국', '일본', '상품수지', '상품무역', '무역수지', '인구조사국', '관세청', '수입', '수출'),
}

NOISE = (r'루머|미확인|가능성|전망|예측|예상|시황|시세|가격|주가|추천|시총|시가총액|광고|사설|고래|분석가|'
         r'\b(?:price|forecast\w*|rumou?rs?|could|might|predict\w*|whales?|airdrop|sponsored|presale|analysts?|market cap)\b')
DENIAL = (r'사실무근|오보|확인되지|철회|연장하지|돌파하지|넘지\s*못|부인했|조작된|'
          r"\b(?:false report|unconfirmed|hoax|did not|hasn.t|wasn.t|failed to|retracted)\b")
REPORT = r'따르면|집계|발표|자료|통계|공시|공개|밝혔|보고서|\b(?:per|according to|figures|data|filing|reported|released|disclosed|announced|statement)\b'
NETWORK = material.NETWORK
TRANSACTION = r'거래\s*(?:건\s*수|수|\d[\d,.]*\s*만?\s*건)|트랜잭션|\btransactions?\b'
INTERVAL = r'일일|하루|일간|하루\s*동안|하루에|누적|24시간|\b(?:daily|one day|single day|24 hours?|cumulative)\b'
REACHED = r'처음|최초|신기록|기록\s*경신|역대\s*최|사상\s*최|\b(?:first|record|new high|all.time high|milestone|previous peak)\b'
RWA = r'토큰화(?:된)?\s*(?:실물(?:연계)?\s*자산|RWA)|실물(?:연계)?\s*자산.{0,9}토큰화|tokeni[sz]ed (?:real.world assets?|RWAs?)\b'
GROWTH = r'증가|달성|넘어|돌파|성장|기록|\b(?:reache[sd]|hits?|topped|surge\w*|grew|grown|surpass\w*|record)\b'
PERIOD = r'연초|올해|전년|분기|작년|지난해|전월|\d+월|기간|\b(?:this year|year.to.date|ytd|quarter\w*|Q[1-4]|last year|annual\w*)\b'
BANKS = {
    'ms': r'모[건간]\s*스탠리|\bMorgan Stanley\b', 'jpm': r'JP\s*모[건간]|제이피모건|\bJP\s*Morgan\b',
    'gs': r'골드만\s*삭스|\bGoldman Sachs\b', 'br': r'블랙록|\bBlackRock\b',
    'fid': r'피델리티|\bFidelity\b', 'vg': r'뱅가드|\bVanguard\b',
    'ubs': r'\bUBS\b', 'citi': r'씨티그룹|\bCitigroup\b',
}
TARGET = {
    'mstr': r'스트[래레]티지|\b(?:MSTR|MicroStrategy|(?-i:Strategy))\b',
    'bmnr': r'비트마인|\b(?:Bitmine|BMNR)\b', 'metaplanet': r'메타플래닛|\bMetaplanet\b',
    'strive': r'스트라이브|\bStrive\b', 'mara': r'마라홀딩스|\bMARA Holdings\b',
}
SHARES = r'주식|지분|보유\s*주|\b(?:stake|equity|shares?)\b'
DIRECTIONS = {
    'up': r'늘렸|확대|늘어|증가|매입|\b(?:adds?|boost\w*|rais\w*|increas\w*|grew|expanded)\b',
    'down': r'감소|축소|줄였|줄어|\b(?:cut[s]?|reduc\w*|trim\w*|decreas\w*|fell)\b',
}
SECURITIES = r'비스톡스|엑스스톡스|토큰화\s*(?:증권|주식)|\b(?:[bx]Stocks|tokeni[zs]ed (?:securities|stocks|shares))\b'
SCHEDULE = r'분배|배당|기준일|잔액\s*확인|스냅샷|입출금|\b(?:deadlines?|snapshot|distributions?|dividends?|deposits?)\b'
VENUE = {'bn': r'바이낸스|\bBinance\b', 'kr': r'크라켄|\bKraken\b', 'by': r'바이비트|\bBybit\b'}
DATA = r'(?:가상자산|암호화폐|온체인|블록체인)(?:\(암호화폐\))?\s*데이터|\b(?:crypto|blockchain|on.chain) (?:data|analytics)\b'
CLOSURE = r'(?:사업|서비스|운영|플랫폼).{0,15}(?:종료|중단)|\b(?:shut[s]? down|closed|winds? down|sunsets?)\b'
WALLET = r'월렛|지갑|\bwallet\b'
FAKE = r'사칭|가짜|위장|위조|\b(?:fake|impersonat\w*|counterfeit)\b'
TOOL = r'도구|패키지|악성\s*(?:앱|코드|프로그램)|확장\s*프로그램|\b(?:tools?|packages?|extensions?|apps?)\b'
DENIES = r'침해.{0,9}(?:없|부인|않)|해킹.{0,8}부인|\b(?:denie[sd]|unaffected|not compromised)\b'
UN = r'유엔|안보리|국제연합|\b(?:UN|United Nations|Guterres|Security Council)\b'
CONFLICT = r'공습|침공|무력|군사|전쟁|휴전|종전|\b(?:war|military|airstrikes?|ceasefire|invasion)\b'
REQUEST = r'자제|규탄|촉구|요구|호소|\b(?:urge[ds]|condemn\w*|appeal\w*|calls? for)\b'
LEADER = r'트럼프|푸틴|젤렌스키|네타냐후|(?<!부)대통령|(?<!부)총리|\b(?:president|prime minister|Trump|Putin|Zelensk\w*|Netanyahu)\b'
TALK = r'협상|휴전안|합의|종전안|평화회담|\b(?:negotiations?|peace talks?|ceasefire talks?|deal)\b'
QUOTE = r'밝혔|말했|주장|강조|전했|덧붙였|밝힘|설명|언급|\b(?:said|says|stated|told|wrote|claimed)\b'
AUTHORITY = r'정부|당국|금융위|금감원|금융감독원|재정부|인민은행|금융위원회|\b(?:government|ministry|regulator|authorities)\b'
SUPPORT = r'대출\s*이자.{0,9}(?:보조|지원)|이차보전|loan interest subsid'
PROJECT = r'부동산\s*(?:PF|프로젝트\s*파이낸싱)|real estate project financ'
RELAX = r'규제\s*완화|한시적?\s*조치|regulatory relief'
EXTEND = r'연장|기한.{0,4}늘리|\bextend\w*\b'
TERM = r'(?:20\d{2}년|내년|올해|\d{1,2}월).{0,15}까지|\b(?:until|through) [^.!]{0,18}20\d{2}'
GOODS = r'상품\s*(?:무역|수지)|\b(?:goods trade|trade in goods|goods deficit|goods surplus)\b'
BALANCE = {'deficit': r'적자|\bdeficit\b', 'surplus': r'흑자|\bsurplus\b'}
STATS = r'인구조사국|통계청|통계국|관세청|세관총서|산업통상|재무성|상무부|\b(?:Census Bureau|customs|statistics office)\b'
MONTH = (r'(?<!\d)(?:1[0-2]|0?[1-9])월|\b(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|'
         r'Jul(?:y)?|Aug(?:ust)?|Sept?(?:ember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\b')


def _key(patterns, text):
    matches = [key for key, pat in patterns.items() if re.search(pat, text, re.I)]
    return matches[0] if len(matches) == 1 else ''


def _countries(text):
    return {code for code, p in PARTIES.items() if p.search(text)}


def _money(text):
    # Standardize mixed Korean units and the full-width currency suffix.
    text = re.sub(r'(\d[\d,]*)억\s*(\d[\d,]*)만\s*달러',
                  lambda m: str(Decimal(m[1].replace(',', '')) + Decimal(m[2].replace(',', ''))/10000) + '억 달러',
                  text.replace('＄', '달러'))
    return {int(v) for unit, v in _amounts(text) if unit == 'USD'}


def _changes(text):
    return {v.replace(',', '') for v in re.findall(r'(\d[\d,]*(?:\.\d+)?)\s*%', text)}


def _shares(text):
    return {int(a or 0)*10000 + int(b or c or 0) for a, b, c in re.findall(
        r'(?<!\d)(?:(\d+)\s*만\s*(\d*)|(\d+))\s*(?:주(?![가식간])|shares?\b)', text.replace(',', ''), re.I)}


def _subject(patterns, title, text):
    key = _key(patterns, title)
    return key and re.search(patterns[key], text, re.I)


def _same_direction(title, text):
    return _subject(DIRECTIONS, title, text)


def _financial_kind(text):
    if re.search(SUPPORT, text, re.I):
        return 'interest'
    if _all(text, PROJECT, RELAX):
        return 'pf'
    return ''


@lru_cache(maxsize=2048)
def scope(title):
    if not title:
        return ''
    documented = (oversight.scope(title) or banking.scope(title) or disclosures.scope(title)
                  or material.scope(title))
    if documented:
        return documented
    notice = notices.scope(title)
    if notice:
        # Preserve existing, narrower rules and their intake dates for
        # confirmed breaches and explicit rebuttals of fraud allegations.
        if notice in (notices.REBUTTAL, notices.INCIDENT) and not re.search(NOISE, title, re.I):
            prior = actions.scope(title, NETWORK)
            if prior in (actions.REBUTTAL, actions.BREACH) and not coverage_scope({'title': title}):
                return prior
        return notice
    decision = economy.scope(title)
    if decision:
        return decision
    # Only the product name is exempt from the prediction-word filter.
    neutral = markets.without_market_name(title)
    if not re.search(NOISE, neutral, re.I):
        market = markets.scope(title)
        if market:
            return market
    if re.search(NOISE, title, re.I):
        return ''
    action = actions.scope(title, NETWORK)
    # Keep prior public-interest reporting on its original route (including
    # international multi-agency investigations) at both intake and editing.
    if action and not coverage_scope({'title': title}):
        return action
    if (_key(VENUE, title) and _all(title, SECURITIES, SCHEDULE, r'\d|분배|배당|distribution|snapshot')
            and not re.search(r'상장|매수|수익률|검토|buy now|giveaway|airdrop|rumou?r|\b(?:could|might|may)\b', title, re.I)):
        return NOTICE
    if re.search(r'[?？]|소문|미정|검토|볼까|할까|\b(?:may|might|would|potential)\b', title, re.I):
        return ''
    if _key(NETWORK, title):
        if (_all(title, TRANSACTION, INTERVAL, REACHED, r'\d')
                and not re.search(r'거래액|거래량|거래소|수수료|volume|fee|exchange', title, re.I)):
            return RECORD
        if _all(title, RWA, GROWTH) and _money(title):
            return ASSETS
    if (_key(BANKS, title) and _key(TARGET, title) and _key(DIRECTIONS, title)
            and re.search(SHARES, title, re.I) and (_changes(title) or _shares(title))):
        return STAKE
    if _all(title, DATA, CLOSURE) and not re.search(r'예정|계획|계속|일시|will |plans? to|temporar', title, re.I):
        return CLOSE
    if _all(title, WALLET, FAKE, TOOL, DENIES):
        return IMPERSONATION
    countries = _countries(title)
    if countries and _all(title, UN, CONFLICT, REQUEST):
        return APPEAL
    if (len(countries) >= 2 and _all(title, LEADER, TALK, CONFLICT, QUOTE + r'|["“”]')
            and not re.search(r'전\s*대통령|전직|해설|가정|former|commentator', title, re.I)):
        return TALKS
    if ((countries or re.search(AUTHORITY, title, re.I)) and _financial_kind(title)
            and re.search(EXTEND, title, re.I) and not re.search(r'요청|촉구|요구|주장|제안|건의|검토|urge|request', title, re.I)):
        return RELIEF
    if countries and _key(BALANCE, title) and _all(title, GOODS, MONTH) and _money(title):
        return TRADE
    return ''


def _counts(text):
    compact = text.replace(',', '')
    compact = re.sub(r'(\d+)만\s*(\d{1,4})(?=\s*건)', lambda m: str(int(m[1])*10000 + int(m[2])), compact)
    result = {int(v) for v in re.findall(r'(?:previous peak|previous record) of (\d+)', compact, re.I)}
    for count, unit in re.findall(
            r'(?<![\d.$])(\d+(?:\.\d+)?)\s*(만|억|million|billion)?\s*'
            r'(?:(?:daily|bitcoin|ethereum|on-chain|xrpl|일일|거래|하루)\s*){0,3}(?:건|transactions?\b|트랜잭션)', compact, re.I):
        result.add(int(Decimal(count)*{'만': 10000, '억': 10**8, 'million': 10**6, 'billion': 10**9, '': 1}[unit.lower()]))
    return result


def period_conflict(a, b):
    """Only reject explicit conflicting dates, never infer a year from the clock."""
    for pattern in (r'(?<!\d)(20\d{2})(?!\d)', r'(?:\bQ\s*([1-4])|([1-4])\s*분기)',
                    r'(?:\bH\s*([12])|([상하])반기)'):
        def labels(value):
            return {''.join(match.groups('')).replace('상', '1').replace('하', '2')
                    for match in re.finditer(pattern, value, re.I)}
        left, right = labels(a), labels(b)
        if left and right and left.isdisjoint(right):
            return True
    return False


def _parts(title, body):
    # Keep attributions next to their figures. Never stitch the headline or
    # unrelated footnotes into the supporting evidence.
    body = re.sub(r'\b(U\.S|Dr|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\. ', r'\1 ', body[:6000])
    lines = []
    for sentence in re.split(r'(?<=[.!?])\s+|\n+', body):
        sentence = sentence.strip()
        if not sentence or sentence == title.strip() or len(sentence) > 700:
            lines.append('')
            continue
        lines.append(sentence)
    for start in range(max(1, len(lines) - 2)):
        context = lines[start:start+3]
        passage = ' '.join(context)
        for sentence in context:
            if sentence:
                yield sentence, passage if all(context) else sentence


def _supports(kind, title, line, passage):
    if kind in banking.NOTES:
        return banking.supports(kind, title, line, passage)
    if kind in disclosures.NOTES:
        return disclosures.supports(kind, title, line, passage)
    if kind in markets.NOTES:
        return markets.supports(kind, title, line, passage)
    if kind == IMPERSONATION:
        return (_all(passage, FAKE, TOOL, WALLET, DENIES, r'공식|공개|확인|official|statement',
                     r'격리|차단|삭제|quarantin|removed|blocked')
                and _same_provider(title, passage))
    if re.search(DENIAL, line, re.I):
        return False
    if kind == RECORD:
        figures = _counts(passage)
        return (_subject(NETWORK, title, line) and _all(line, TRANSACTION, REACHED)
                and _all(passage, REPORT, INTERVAL, r'경신|돌파|처음|최초|종전|previous peak|new record|first|all.time high')
                and figures and _counts(title) and max(figures) >= max(_counts(title))
                and (max(_counts(title)) in figures or _all(line, r'돌파|처음|최초|first|previous peak|surpass'))
                and not re.search(NOISE + r'|목표|예정|will reach', line, re.I))
    if kind == ASSETS:
        # The network and balance must be in the same sentence.
        return (_all(passage, REPORT, GROWTH, PERIOD + '|' + REACHED)
                and _changes(title) <= _changes(passage) and _subject(NETWORK, title, line)
                and re.search(RWA, line, re.I) and _money(title) <= _money(line)
                and not re.search(NOISE + r'|목표|expected|will reach', line, re.I))
    if kind == STAKE:
        return (_subject(BANKS, title, line) and _subject(TARGET, title, line) and _same_direction(title, line)
                and _all(line, SHARES, PERIOD + r'|13F|공시', REPORT + r'|13F')
                and (_shares(line) or re.search(r'지분율|equity stake|ownership|\b13F\b', line, re.I))
                and _shares(title) <= _shares(line) and _changes(title) <= _changes(line)
                and not re.search(NOISE + r'|매수\s*권고|순유입|순유출', line, re.I))
    if kind == NOTICE:
        return (_subject(VENUE, title, passage) and _all(passage, SECURITIES, r'입출금|출금|withdrawals?',
                r'일시\s*중단|일시\s*정지|중단|pause|suspend', r'분배|배당|distribution|dividend', MONTH)
                and _all(passage, r'UTC|KST|한국시간', r'\d{1,2}(?::\d{2}|\s*시)'))
    if kind == CLOSE:
        return (_all(passage, DATA, CLOSURE, REPORT + r'|전했다|said', r'인수|창업자|공식|acqui|founder|official')
                and any(len(s) > 2 and s.casefold() in passage.casefold() for s in re.findall(
                    r'[A-Za-z가-힣]+', re.split(DATA, title, flags=re.I)[0]))
                and _all(line, r'종료했|종료됐|중단했|문을\s*닫았|has shut down|closed|shut down')
                and not re.search(r'예정|예고|일시|계획|will |temporary', line, re.I))
    if kind in (APPEAL, TALKS):
        if not _countries(title) <= _countries(passage):
            return False
        if kind == APPEAL:
            return (_all(line, UN + r'|구테흐스', REQUEST, CONFLICT)
                    and _all(passage, r'사무총장|사무총국|secretary.general', r'긴급회의|안보리|유엔|Security Council|United Nations'))
        return (_all(line, LEADER, TALK, QUOTE) and _countries(title) <= _countries(line)
                and re.search(CONFLICT + r'|타결.{0,16}(?:근접|직전)|peace talks', passage, re.I)
                and not re.search(r'추정|해석|전직|전\s*대통령|분석가|former|analyst', line, re.I))
    if kind == RELIEF:
        return (_countries(title) <= _countries(passage) and _financial_kind(title) == _financial_kind(passage)
                and _all(line, AUTHORITY, EXTEND, TERM)
                and not re.search(r'건의|제안|요청|검토|여부|촉구|미정|urge|proposal', line, re.I))
    if kind == TRADE:
        return (_countries(title) <= _countries(passage) and _subject(BALANCE, title, line)
                and _all(line, GOODS, MONTH) and _all(passage, STATS, REPORT)
                and _month(title) == _month(line) and _money(title) <= _money(line)
                and not re.search(NOISE + r'|전문가|컨센서스|예상|추정치|estimate by', line, re.I))
    return False


def _same_provider(title, text):
    label = re.search(r'([A-Za-z]{3,}|[가-힣]{2,})\s*(?:지갑|월렛|Wallet\b)', title, re.I)
    return label and label[1].lower() in text.lower()


def _month(text):
    found = re.search(MONTH, text, re.I)
    if not found:
        return 0
    value = found[0]
    if value.endswith('월'):
        return int(value[:-1])
    return 'jan feb mar apr may jun jul aug sep oct nov dec'.split().index(value[:3].lower()) + 1


def evidence_reason(kind, title, body, period_conflict):
    if kind in economy.NOTES:
        return economy.evidence_reason(kind, title, _parts(title, body), body)
    if kind in evidence.RULES:
        if not evidence.proof(kind, title, _parts(title, body)):
            return kind + ' 원문에서 동일 주체의 조치·발표 근거 미확인'
        return ''
    if kind in notices.NOTES:
        return notices.evidence_reason(kind, title, body, _parts(title, body), period_conflict)
    if kind in material.NOTES:
        return material.evidence_reason(kind, title, body, _parts(title, body), period_conflict)
    if kind in actions.NOTES:
        return actions.evidence_reason(kind, title, body, _parts(title, body), NETWORK)
    if kind in oversight.NOTES:
        return oversight.evidence_reason(kind, title, body, _parts(title, body))
    if kind == NOTICE and not _all(body, r'스냅샷|잔액|snapshot|check[s]? balances', r'배당|분배|dividend|distribution'):
        return '분배 기준과 잔액 확인 일정 미확인'
    if any(_supports(kind, title, line, passage) and not period_conflict(title, passage)
           for line, passage in _parts(title, body)):
        return ''
    return kind + ' 원문에서 주체·기간·실제 조치 또는 수치 확인 불가'


def caption_reason(kind, title, body, text):
    if kind in economy.NOTES:
        return economy.caption_reason(kind, title, body, text)
    if kind in evidence.RULES:
        return evidence.caption_reason(kind, title, body, text, _parts(title, body))
    if kind in notices.NOTES:
        return notices.caption_reason(kind, title, body, text, _parts(title, body), period_conflict)
    if kind in material.NOTES:
        return material.caption_reason(kind, title, body, text)
    if kind in actions.NOTES:
        return actions.caption_reason(kind, title, body, text, NETWORK)
    if kind in oversight.NOTES:
        return oversight.caption_reason(kind, title, body, text)
    if kind in banking.NOTES:
        return banking.caption_reason(kind, title, body, text)
    if kind in disclosures.NOTES:
        return disclosures.caption_reason(kind, title, body, text)
    if kind in markets.NOTES:
        return markets.caption_reason(kind, title, body, text)
    if kind == RECORD:
        if (not _subject(NETWORK, title, text) or not _all(text, TRANSACTION, REACHED, INTERVAL)
                or not _counts(text) or not _counts(text) <= (_counts(body) | _counts(title))):
            return '기록의 네트워크·거래 건수·측정 주기 대조 필요'
    if kind == ASSETS:
        if (not _subject(NETWORK, title, text) or not re.search(RWA, text, re.I)
                or not _money(title) <= _money(text) <= _money(body) or not _changes(text) <= _changes(body)
                or re.search(r'순유입|신규\s*투자금|시세|가격', text)):
            return '실물자산 잔액·증감률을 신규 유입액 또는 가격과 구분 필요'
    if kind == STAKE:
        if (not _subject(BANKS, title, text) or not _subject(TARGET, title, text) or not _same_direction(title, text)
                or not re.search(SHARES, text, re.I) or not _shares(title) <= _shares(text) <= _shares(body)
                or not _changes(title) <= _changes(text) <= _changes(body)
                or re.search(r'(?:비트코인|이더리움|BTC|ETH)(?:을|를)?\s*(?:직접\s*)?(?:매입|매수|추가매입)', text, re.I)):
            return '투자 기관·대상 기업·주식 수 또는 지분 변동 대조 필요'
    if kind == NOTICE:
        if (not _subject(VENUE, title, text) or not _all(text, SECURITIES, SCHEDULE, r'한국시간|KST|UTC', MONTH)
                or re.search(r'지급\s*확정|무조건|전원\s*지급|수익\s*보장', text)):
            return '토큰화 증권 분배의 일정·조건 확인 필요'
    if kind == CLOSE and (not _all(text, DATA, CLOSURE) or re.search(r'폐업|파산|법인\s*해산', text)):
        return '종료된 서비스와 법인 전체를 구별해야 함'
    if kind == IMPERSONATION and not _all(text, WALLET, FAKE, DENIES):
        return '사칭 사실과 공식 서비스 침해 부인 동시 명시 필요'
    if kind in (APPEAL, TALKS, RELIEF, TRADE) and not _countries(title) <= _countries(text):
        return '원문 당사국 확인 필요'
    if kind == APPEAL and (not _all(text, UN, REQUEST, r'사무총장|구테흐스') or re.search(r'결의.{0,6}(?:채택|가결)', text)):
        return '국제기구 책임자의 촉구와 결의 채택 구별 필요'
    if kind == TALKS and (not _all(text, LEADER, TALK, QUOTE) or re.search(r'합의에\s*도달|타결됐|종전\s*확정', text)):
        return '정상 발언으로 귀속하고 합의로 단정하지 말 것'
    if kind == RELIEF and (_financial_kind(title) != _financial_kind(text) or not _all(text, EXTEND, TERM)
                           or re.search(r'기준금리\s*(?:변경|인하|인상)', text)):
        return '대출 지원·규제 조치의 연장 기한과 금리 결정 구별 필요'
    if kind == TRADE and (not _subject(BALANCE, title, text) or not re.search(GOODS, text, re.I)
                          or _month(title) != _month(text) or not _money(title) <= _money(text) <= _money(body)):
        return '상품수지 대상 월·적자·흑자와 금액 대조 필요'
    return ''


@lru_cache(maxsize=4096)
def announcement(title, summary='', year=None):
    """Use a concrete value or dated action, never a broad topic as the key."""
    if re.search(r'수정치|정정|번복|재개|철회|가결|결의안|업데이트|revised|reopens?|resum\w*|retract\w*', title, re.I):
        return None
    lead = title.replace('#', '')
    text = lead + ' ' + summary.replace('#', '')
    policy = (economy.announcement(lead, summary) or oversight.key(lead)
              or material.announcement(lead, year) or actions.announcement(lead, text, NETWORK)
              or banking.announcement(lead, summary)
              or disclosures.announcement(lead, text, year) or markets.announcement(lead, text))
    if policy:
        return policy
    if _all(lead, TRANSACTION, INTERVAL, REACHED) and _key(NETWORK, lead) and _counts(lead):
        return RECORD, _key(NETWORK, lead), 'total' if re.search('누적|cumulative', lead, re.I) else 'day', min(_counts(lead))
    if _key(NETWORK, lead) and re.search(RWA, lead, re.I) and _money(lead):
        return ASSETS, _key(NETWORK, lead), max(_money(lead))
    if _key(BANKS, lead) and _key(TARGET, lead) and re.search(SHARES, lead, re.I):
        if _key(DIRECTIONS, lead) and len(_changes(lead)) == 1 and re.search(PERIOD, text, re.I):
            return STAKE, _key(BANKS, lead), _key(TARGET, lead), _key(DIRECTIONS, lead), next(iter(_changes(lead)))
    if _all(lead, GOODS, MONTH) and _key(BALANCE, lead) and len(_countries(lead)) == 1 and _money(lead):
        return TRADE, next(iter(_countries(lead))), year, _month(lead), _key(BALANCE, lead), max(_money(lead))
    if _key(VENUE, lead) and _all(lead, SECURITIES, SCHEDULE):
        count = re.search(r'(\d+)\s*(?:종|개|[bx]stocks)', lead, re.I)
        if count and _month(text):
            return NOTICE, _key(VENUE, lead), count[1], year, _month(text)
    if _all(lead, UN, REQUEST, CONFLICT, r'사무총장|구테흐스|secretary.general|guterres') and len(_countries(lead)) >= 2:
        # The translated headline may omit the venue. Insist on the same
        # parties, attack and request, plus condemnation or a council session.
        if _all(text, r'공습|airstrikes?', r'자제|restraint', r'규탄|condemn|안보리|안전보장이사회|security council'):
            return APPEAL, tuple(sorted(_countries(lead))), 'airstrike-restraint'
    if _all(lead, r'트럼프|\bTrump\b', TALK, r'이란|Iran') and _all(text, r'민주당|분열|democrat|division', r'공화당|단결|republican|unit[ye]'):
        return TALKS, 'us-iran', 'party-unity'
    if _financial_kind(text) and re.search(EXTEND, lead, re.I):
        deadline = re.search(r'(20\d{2})년\s*(?:(\d{1,2})월\s*)?(?:말|말일|31일)까지', text)
        if deadline and len(_countries(text)) == 1:
            return RELIEF, next(iter(_countries(text))), _financial_kind(text), deadline[1], deadline[2] or '12'
    if (_all(lead, DATA, CLOSURE, r'아르테미스|\bArtemis\b')
            and re.search(r'토큰\s*터미널|Token Terminal', text, re.I)):
        return CLOSE, 'artemis', 'token-terminal'
    if _all(lead, r'비트겟|Bitget', WALLET, FAKE, TOOL, r'AI|인공지능') and re.search(DENIES, text, re.I):
        return IMPERSONATION, 'bitget', 'ai-tools-denial'
    return None
