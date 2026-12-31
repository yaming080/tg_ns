"""Source-bound public decisions and measured adoption, independent of price coverage."""
from datetime import datetime, timezone
from functools import lru_cache
import re

import news_confirmed_events as confirmed
import news_verified_coverage as coverage
from news_korea_economy import lending_release
from news_dec26_scope import _all
from news_digital_policy import PLACE, payment_vote
from news_industry_evidence import AMOUNT, _amounts
from news_world_policy import PARTIES, RATE_WORD, RATE_ACTIONS

ENABLED_AT = datetime(2026, 12, 29, 10, 24, tzinfo=timezone.utc)
RESERVE_ENABLED_AT = datetime(2026, 12, 29, 12, 11, tzinfo=timezone.utc)
RESERVE = '국가의 채굴분 준비자산 편입 정책'
SUPPLY = '주요 발행사의 스테이블코인 공급 증감'
FUNDS = '네트워크별 토큰화 펀드 증감'
TIES = '국가 간 공식 외교관계 변경'
REQUEST = '정부 수반의 중앙은행 금리 조치 요구'
SHARING = '금융당국의 위협정보 공동 대응'
DEFENCE = '정부의 핵심 시스템 보안 조치'
CREDIT = '정부의 금융권 대출제도 검토 지시'
NOTES = {
    **coverage.NOTES,
    **confirmed.NOTES,
    RESERVE: '정부가 채굴한 비트코인 일부를 국가 준비자산으로 배정하는 정책을 확인한다. 사업 개시와 실제 적립 완료를 구별한다. 매수, 실제 보유량, 초기 출자액으로 해석하지 않는다. 배분율·채굴량·전기료는 생략한다.',
    SUPPLY: '주요 발행사가 발행한 결제용 스테이블코인의 기간별 실제 공급 변화를 심사한다. 리플의 RLUSD 등은 발행사와 직접 연결된 사업 지표다. 지정 코인 여부만으로 제외하지 않는다. 출처와 기간, 증가액을 밝히고 잔액·거래액·가격과 구분한다. 발행사 전체 수치를 한 상품 수치로 추정하지 않는다.',
    FUNDS: '집계 주체·기간과 네트워크별 토큰화 펀드 증감액을 보존한다. 성장액과 두 네트워크 간 격차, 잔액, 코인 시세는 각각 다르다. 매수나 가격 해석은 제외한다.',
    TIES: '당사국과 공식 단교·복교를 명시한다. 선행 군사행동의 재보도와 별개다. 협상 여부나 배경 평가는 발언자에 귀속하며 결렬·단교 예고는 확정으로 쓰지 않는다.',
    REQUEST: '정부 수반이 어느 중앙은행에 어떤 금리 조치를 새로 요구했는지 직접 인용이나 공개 발언으로 확인한다. 발언자에게 귀속하고 실제 결정·금리 전망·과거 발언 재인용과 구별한다.',
    SHARING: '당국·참여 기관·공유 대상을 명시한다. 시범 운영·구축·정식 가동을 구별한다. 침해가 실제 발생했다고 추정하지 않는다.',
    DEFENCE: '정부가 발표한 금융·통신·공공 핵심 시스템에 대한 실제 점검과 향후 보안 조치를 구분한다. 피해 집계나 일반 경고는 제외한다.',
    CREDIT: '대출제도 검토를 지시한 주체와 대상을 쓴다. 확정·시행이나 개별 주담대 상품 안내로 쓰지 않는다.',
}
TOPICS = {
    **coverage.TOPICS,
    **confirmed.TOPICS,
    RESERVE: ('카자흐스탄', '엘살바도르', '러시아', '미국', '브라질', '파키스탄', '아르헨티나',
              '준비자산', '준비금', '채굴', '정부', '중앙은행'),
    SUPPLY: ('리플', 'RLUSD', '테더', 'USDT', '서클', 'USDC', '페이팔', 'PYUSD', '스테이블코인', '토큰터미널'),
    FUNDS: ('스텔라', 'XLM', 'XRP레저', 'XRPL', '이더리움', '토큰화', '펀드', '실물자산', 'RWA', '토큰터미널'),
    TIES: ('외교관계', '단교', '복교', '미국', '쿠바', '이란', '러시아', '우크라이나', '외교부'),
    REQUEST: ('트럼프', '도널드트럼프', '연준', '중앙은행', '기준금리', '금리', '미국'),
    SHARING: ('금감원', '금융감독원', '금융보안원', '금융위원회', '금융권', '사이버보안', '위협정보', 'FIRST'),
    DEFENCE: ('청와대', '국가안보실', '금융', '통신', '사이버보안', '보안', '인공지능', 'AI'),
    CREDIT: ('대통령', '금융위원회', '대출', '부동산', '중소기업', '가계대출', '담보대출'),
}
NOISE = re.compile(
    r'루머|확인되지|미확인|전망|투자전략|해설|사설|여론조사|소문|가격|시세|주가|시황|추천|[?？]|'
    r'협찬|제휴\s*광고|광고성|선물시장|목표가|가능성|가정하|할\s*수도|예측|시총|시가총액|'
    r'\b(?:price|sponsored|forecast\w*|rumou?rs?|predic\w*|could|may|might|would|will|'
    r'potential|expected|analysis|airdrops?|betting|market cap\w*|presale)\b', re.I)
PERIOD = (r'올(?:해|들어)|금년|연간|분기|(?:20\d{2})\s*년?|지난해|상반기|하반기|'
          r'\b(?:YTD|year.to.date|this year|last year|annual\w*|quarter\w*|Q[1-4]|H[12])\b')
CHANGE = r'증가|늘었|확대|성장|감소|줄었|추가|늘어|\b(?:add(?:s|ed|ing)?|grew|growth|increas\w*|declin\w*|shrank|decreas\w*)\b'
STABLE = r'스테이블\s*코인|달러\s*연동|\bstablecoins?\b'
ISSUANCE = r'공급|발행량|발행액|순발행|공급액|\b(?:supply|issuance|issued)\b'
ISSUERS = {
    'ripple': (r'리플|\bRipple\b', r'RLUSD|리플\s*달러'),
    'circle': (r'서클|써클|\bCircle\b', r'\bUSDC\b|유에스디씨'),
    'tether': (r'테더|\bTether\b', r'\bUSDT\b|테더달러'),
    'paypal': (r'페이팔|\bPayPal\b', r'\bPYUSD\b|페이팔\s*달러'),
}
FUND = r'토큰화(?:된)?\s*(?:머니마켓|채권|국채|투자)?\s*펀드|tokeni[zs]ed\s+(?:money market |treasury |investment )?funds?\b'
NETWORKS = {
    'stellar': r'스텔라|\b(?:Stellar|XLM)\b', 'xrpl': r'XRP\s*레저|리플\s*원장|\b(?:XRPL|XRP\s*Ledger)\b',
    'eth': r'이더리움|\bEthereum\b', 'sol': r'솔라나|\bSolana\b', 'bnb': r'BNB\s*(?:체인|Chain)',
}
SOURCE = (r'집계|통계|보고서|공시|공개|자료|따르면|데이터|발표|밝혔|'
          r'\b(?:figures|data|according to|released|disclosed|reports?|reported|announced)\b')
DIPLOMACY = {
    'sever': r'단교|외교\s*관계(?:를)?\s*(?:공식\s*)?(?:단절|끊|중단)|\b(?:cuts?|sever\w*|broke|breaks?|suspend\w*)\s+(?:off\s+)?(?:all\s+)?diplomatic (?:ties|relations)\b',
    'restore': r'복교|외교\s*관계(?:를)?\s*(?:정상화|복원|회복|재개)|\b(?:resum\w*|restor\w*|normali[sz]\w*)\s+diplomatic (?:ties|relations)\b',
}
PENDING = r'검토|위협|경고|예고|요구|고려|논의|촉구|철회|부인|사실무근|않았|한다면|전이라|(?:하기|한다고)\s*전|\b(?:threat\w*|denies|denied|considers?|urges?|not|before)\b'
LEADER = r'트럼프|(?<!부)대통령|(?<!부)총리|백악관|정부\s*수반|\b(?:Trump|(?:U\.?S\.?|American|South Korean|French) president|prime minister|White House)\b'
CENTRAL = r'연방준비제도|연준|중앙은행|한국은행|일본은행|영란은행|\b(?:Fed|Federal Reserve|ECB|BoE|BoJ|central bank)\b'
URGE = r'압박|요구|촉구|주문|낮춰야|내려야|올려야|\b(?:urge[sd]?|call(?:s|ed|ing)? (?:on|for)|demand\w*|pressur\w*|push\w* for)\b'
SUPERVISOR = r'금감원|금융감독원|금융보안원|금융위원회|금융위|금융당국|은행연합회'
SHARE = r'(?:위협|해킹|침해|공격)\s*(?:의심\s*)?정보.{0,24}(?:공유|교환|전파)'
GOV = r'청와대|대통령실|국가안보실|과기정통부|과학기술정보통신부|정부|행정안전부|행안부|(?:^|[ ,])靑'
INFR = r'핵심\s*(?:시스템|인프라)|주요\s*(?:시스템|인프라)|국가\s*기반\s*시설|금융\s*전산망'
DEPLOY = r'점검|시범\s*운영|가동|투입|배치|구축|도입|개통|운영\s*시작|출범|고도화'
CREDIT_RULE = r'(?:대출|여신).{0,46}(?:차등|제도|한도|규제|심사|조건|기준)'
REVIEW = r'검토(?:를|하라고|할\s*것을)?\s*(?:지시|주문)'
NO_PURCHASE = re.compile(
    r'\b(?:buys?|bought|adds?|added|acquired)\s+(?:zero|no|0)\s+(?:more\s+)?(?:bitcoin|btc)\b|'
    r'\b(?:no|zero|skip(?:s|ped)?|halt(?:s|ed)?|pause[sd]?)\s+(?:new\s+)?(?:bitcoin|btc)\s+(?:purchases?|buys?|buying)\b|'
    r'\b(?:did not|does not|didn.t)\s+(?:buy|acquire|add)\s+(?:any\s+)?(?:bitcoin|btc)\b|'
    r'(?:비트코인|BTC).{0,14}(?:매수|매입|구매)(?:를|는|은|이|가)?\s*(?:없|중단|멈|쉬|0개|하지\s*않)', re.I)


MINED = r'채굴|\b(?:mining|mined)\b'
BTC = r'비트코인|(?<![a-z])(?:bitcoin|btc)(?![a-z])'
SOVEREIGN = (r'국가\s*(?:전략\s*)?(?:비트코인|디지털\s*자산|가상자산|암호화폐)?\s*(?:준비자산|준비금|비축금)|'
             r'\b(?:national|sovereign|state) (?:strategic )?(?:crypto(?:currency)? |bitcoin |BTC |digital asset )?reserves?\b')
ALLOCATE = (r'비축|편입|귀속|적립|배정|배분|이관|'
            r'\b(?:launch(?:es|ed)?|grow|replenish\w*|allocat\w*|channel\w*|rout(?:e|es|ed|ing)|earmark\w*|taking|adding|adds?)\b')
RESERVE_HOLD = (r'검토|예상|구상|제안|무산|부인|계획만|않|가능성|중단|철회|취소|업체|거래소|예측|사실무근|'
                r'\b(?:not|never|denies|halts?|proposal|plans? to|reportedly|considers?|seeks?|company|'
                r'private|could|might|may|should|crypto exchange)\b')


def reserve_country(text):
    """Match an allocation policy, not the value of a treasury or the cost of mining."""
    minister = _all(text, r'\b(?:minister|government|state)\b',
                    r'\b(?:adds?|adding|allocat\w*)\b.{0,45}\bmined (?:Bitcoin|BTC)\b.{0,30}\bcrypto(?:currency)? reserve\b')
    if not minister and (not re.search(SOVEREIGN, text, re.I) or not _all(text, MINED, BTC, ALLOCATE)):
        return ''
    if re.search(r'\b(?:private|corporate|company|exchange|bank) reserve\b', text, re.I):
        return ''
    if re.search(RESERVE_HOLD, text, re.I):
        return ''
    places = {m.lastgroup for m in PLACE.finditer(text)}
    return places.pop() if len(places) == 1 else ''


def _keys(patterns, text):
    return frozenset(k for k, p in patterns.items() if re.search(p, text, re.I))


def _issuers(text):
    return frozenset(k for k, pair in ISSUERS.items() if re.search('|'.join(pair), text, re.I))


def _ties(text):
    actions = _keys(DIPLOMACY, text)
    if len(actions) == 1 and not re.search(
            PENDING + r'|예정|계획|추진|가능성|논평|수년\s*전|과거|이후|여파|배경|'
            r'\b(?:plans? to|after|following|may|could|might|would|will)\b', text, re.I):
        parties = frozenset(k for k, p in PARTIES.items() if p.search(text))
        if len(parties) == 2:
            return TIES, tuple(sorted(parties)), next(iter(actions))


def _direction(text):
    if not (RATE_WORD.search(text) and _all(text, LEADER, CENTRAL, URGE)):
        return ''
    if re.search(r'요구하지|압박하지|촉구하지|요구를\s*철회|압박\s*철회|'
                 r'\b(?:former|did not|does not|denies|withdraws?|retracts?|vice president)\b', text, re.I):
        return ''
    return next((k for k, p in RATE_ACTIONS.items() if p.search(text)), '')


@lru_cache(maxsize=2048)
def scope(title):
    if not title:
        return ''
    # Only the narrow, dated customer-notice rule can match a question
    # suffix. Other categories retain the original speculative-title check.
    specific = coverage.scope(title)
    if specific == coverage.material.HOLDERS:
        # A verified wallet count may share its headline with market cap.
        # Price forecasts, promotions and single-token moves stay excluded.
        return specific
    checked = coverage.markets.without_market_name(title) if specific == coverage.markets.POSITION else title
    if specific == coverage.oversight.TAX:
        # Only the consequence of non-compliance is conditional.
        checked = re.sub(r'(미제출\s*시\s*(?:출금|거래)\s*제한)\s*가능성', r'\1', checked)
    if specific == coverage.disclosures.FX:
        return specific  # the measured portion is independently checked in the article
    if NOISE.search(checked):
        return specific if specific == coverage.NOTICE else ''
    specific = confirmed.scope(title) or specific
    if specific:
        return specific
    if reserve_country(title) and not re.search(
            r'계획|예정|보유량|잔액|변경|확대|전기료|전력|전기요금|매입|매수|'
            r'\b(?:electricity|power|tariff|fees?|energy|holdings?|balance|buys?|purchases?)\b', title, re.I):
        return RESERVE
    if _all(title, PERIOD, CHANGE) and _amounts(title):
        if _issuers(title) and _all(title, STABLE + r'|RLUSD|USDC|USDT|PYUSD',
                                    ISSUANCE + r'|발행사|\bissuers?\b'):
            return SUPPLY
        if _keys(NETWORKS, title) and re.search(FUND, title, re.I):
            return FUNDS
    if _ties(title) and not re.search(r'우려|반발|경위', title):
        return TIES
    if _direction(title) and not re.search(r'애널리스트|전문가|연구원|전\s*대통령|압박에도|요구에도|강조할|확률|'
                                            r'\b(?:analyst|ex-president|former|despite|odds)\b', title, re.I):
        return REQUEST
    if _all(title, SUPERVISOR, SHARE, DEPLOY):
        return SHARING
    if _all(title, GOV, INFR, r'보안|사이버|방어', DEPLOY):
        return DEFENCE
    if _all(title, SUPERVISOR + r'|대통령|정부', CREDIT_RULE, REVIEW):
        return CREDIT
    return ''


def _passages(title, body):
    """Only adjacent lines in the article can supply a missing actor or attribution."""
    previous = ''
    for bit in re.split(r'(?<!\bU\.S\.)(?<=[.!?])\s+|\n+', body[:6000]):
        bit = bit.strip()
        if not bit or bit == title.strip() or len(bit) > 640:
            previous = ''
            continue
        yield bit
        if previous:
            yield previous + ' ' + bit
        previous = bit


def retry_category_refusal(story, result):
    if not isinstance(story, dict) or result.get('summary') or not scope(story.get('title') or ''):
        return False
    reason = str(result.get('reason') or '')
    if re.search(r'금지|중복|사실|오류|상충|광고|근거|유료|미확인|불일치', reason):
        return False
    return bool(re.search(r'비포트폴리오|지정\s*코인|핵심\s*맥락|구체\s*사건|허용.*범주|allowed_category|요약.*명시적 제외', reason))


def _request_evidence(title, part):
    for subject in (r'트럼프|Trump', r'연준|연방준비제도|\bFed(?:eral Reserve)?\b',
                    r'한국은행|Bank of Korea', r'ECB|유럽중앙은행', r'일본은행|BoJ|Bank of Japan'):
        if re.search(subject, title, re.I) and not re.search(subject, part, re.I):
            return False
    return (_direction(title) == _direction(part)
            and not re.search(r'요구하지|압박하지|하지\s*않|사실무근|전문가.{0,24}예측|'
                              r'\b(?:denied|did not|might|would|predicted)\b', part, re.I))


def _change_sign(text):
    if re.search(r'감소|줄었|줄어|감축|축소|\b(?:declin\w*|shrank|decreas\w*)\b', text, re.I):
        return -1
    return 1 if re.search(CHANGE, text, re.I) else 0


def _period_conflict(a, b):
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


def _network_values(text):
    """Keep explicit subject → amount pairs. Skip comparative gaps and ambiguous clauses."""
    values = {}
    for name, pattern in NETWORKS.items():
        for match in re.finditer(pattern, text, re.I):
            fragment = text[match.end():match.end()+70]
            amount = AMOUNT.search(fragment)
            if not amount:
                continue
            between = fragment[:amount.start()]
            if (_keys(NETWORKS, between) or re.search(
                    r'보다|격차|차이|[.!?;\n]|\b(?:by|over|ahead|difference|lead|gap)\b', between, re.I)):
                continue
            values.setdefault(name, set()).update(_amounts(amount[0]))
    return values


def _supports(kind, title, part):
    if kind == RESERVE:
        country = reserve_country(title)
        return (bool(country) and country == reserve_country(part)
                and _all(part, r'일부|비율|\d+\s*%|\b(?:portion|share|part|fraction)\b',
                         r'착수|시작|가동|발표|밝혔|시행|확정|\b(?:launched|announced|confirmed|started|began)\b',
                         r'비축|편입|귀속|적립|배정|배분|이관|\b(?:replenish\w*|allocat\w*|channel\w*|earmark\w*|into)\b'))
    if kind in (SUPPLY, FUNDS):
        if not (_all(part, PERIOD, CHANGE, SOURCE) and _amounts(part)):
            return False
        if _period_conflict(title, part) or _change_sign(title) != _change_sign(part):
            return False
        if re.search(r'예상|전망|예측|추정치|could|forecast|projected|expected|predict', part, re.I):
            return False
        if kind == SUPPLY:
            return (_issuers(title) <= _issuers(part) and _all(part, STABLE + r'|RLUSD|USDC|USDT|PYUSD', ISSUANCE)
                    and bool(_amounts(title) & _amounts(part)))
        return (_keys(NETWORKS, title) <= _keys(NETWORKS, part) and re.search(FUND, part, re.I)
                and (bool(_amounts(title) & _amounts(part)) or len(_amounts(part)) >= 2))
    if kind == TIES:
        return _ties(part) == _ties(title)
    if kind == REQUEST:
        return _request_evidence(title, part)
    if re.search(r'무산|하지\s*않|사실무근|허위|오보|백지화', part):
        return False
    if kind == SHARING:
        return _all(part, SUPERVISOR, SHARE, DEPLOY, r'금융사|금융회사|금융권|은행|증권사|전금업')
    if kind == DEFENCE:
        return _all(part, GOV, INFR, DEPLOY, r'보안|사이버', r'금융|공공|통신|결제망|전산망')
    if kind == CREDIT:
        return _all(part, SUPERVISOR + r'|대통령|정부', CREDIT_RULE, REVIEW)
    return False


def evidence_reason(kind, title, body):
    if kind in coverage.NOTES:
        return coverage.evidence_reason(kind, title, body, _period_conflict)
    if kind in confirmed.NOTES:
        return confirmed.evidence_reason(kind, title, _passages(title, body), _period_conflict)
    if kind == RESERVE:
        # An official can describe the share in the next sentence only when
        # the preceding one already specifies asset, action, state and reserve.
        first = re.split(r'(?<=[.!?])\s+|\n+', body[:1200], maxsplit=2)
        if (len(first) > 1 and first[0].strip() != title.strip() and reserve_country(title)
                and reserve_country(title) == reserve_country(first[0]) and _all(
                    first[0], r'\b(?:has begun|started|began)\s+adding\b', r'\bmined (?:Bitcoin|BTC)\b')
                and not re.search(RESERVE_HOLD, first[1], re.I)
                and _all(first[1], r'\b(?:minister|government)\b', MINED, r'\b(?:share|portion|part)\b.{0,40}\breserve\b')
                and all(m.lastgroup == reserve_country(title) for m in PLACE.finditer(first[1]))):
            return ''
        # A mining headline and unrelated reserve paragraph cannot be joined.
        if not any(p.strip() != title.strip() and _supports(kind, title, p)
                   for p in re.split(r'(?<=[.!?])\s+|\n+', body[:6000])):
            return '국가 채굴분 편입 조치의 주체·배분 근거 부족'
        return ''
    if not any(_supports(kind, title, p) for p in _passages(title, body)):
        return kind + ' 원문에서 주체·기간·조치 확인 불가'
    return ''


def caption_reason(kind, title, body, text):
    if kind not in NOTES:
        return ''
    text = text.replace('#', '')
    if kind in coverage.NOTES:
        return coverage.caption_reason(kind, title, body, text)
    if kind in confirmed.NOTES:
        return confirmed.caption_reason(kind, title, body, text, _period_conflict)
    if kind == RESERVE:
        if (not reserve_country(title) or reserve_country(title) != reserve_country(text)
                or not re.search('일부', text)
                or re.search(r'매수|매입|전액|전량|완료|적립했|편입했|비축했|보유량|\d[\d,.]*\s*(?:%|달러|원|개|BTC)', text, re.I)):
            return '채굴분 일부 편입 방침과 실제 매입·비축량 구분 필요'
    if kind in (SUPPLY, FUNDS):
        subjects = _issuers if kind == SUPPLY else lambda s: _keys(NETWORKS, s)
        if not subjects(title) <= subjects(text):
            return kind + ' 핵심 주체 누락'
        amounts = _amounts(text)
        if not amounts or not amounts <= (_amounts(body) | _amounts(title)):
            return kind + ' 수치 원문 대조 필요'
        if not _all(text, PERIOD, CHANGE, ISSUANCE if kind == SUPPLY else FUND):
            return kind + ' 증감과 잔액 구분 필요'
        if _period_conflict(title, text) or _change_sign(title) != _change_sign(text):
            return kind + ' 기간 또는 증감 방향 불일치'
        if kind == FUNDS:
            source_values = _network_values(body[:6000])
            for name, values in _network_values(text).items():
                if source_values.get(name) and not values <= source_values[name]:
                    return kind + ' 네트워크별 수치 불일치'
        if re.search(r'시가총액|시총|코인\s*가격|매수\s*추천', text):
            return kind + ' 시세와 구분 필요'
    if kind == TIES and not any(_ties(line) == _ties(title) for line in text.splitlines()):
        return '외교관계 당사국과 조치 확인 필요'
    if kind == REQUEST and (not _request_evidence(title, text) or re.search(
            r'(?:인하|인상|동결)(?:를|을)?\s*(?:결정|단행|확정|시행)|(?:연준|중앙은행)이?.{0,24}금리.{0,6}(?:내렸|올렸|낮췄|인하함|인상함)', text)):
        return '정부 수반의 요구와 실제 정책금리 결정 구분 필요'
    if kind in (SHARING, DEFENCE):
        if not _all(text, SUPERVISOR if kind == SHARING else GOV, SHARE if kind == SHARING else INFR, DEPLOY):
            return '보안 조치의 주체와 대상 누락'
        if kind == SHARING and '시범' in body and '시범' not in text:
            return '시범 운영 단계 누락'
        if kind == DEFENCE and re.search(r'투입.{0,5}(?:예정|계획|하기로)|투입하기로', body) and '투입' in text and not re.search(r'예정|계획|방침|하기로|예고', text):
            return '보안 조치 계획과 실제 시행 구분 필요'
    if kind == CREDIT and (not _all(text, CREDIT_RULE, REVIEW) or re.search(r'시행|확정|시작함', text)):
        return '대출제도 검토와 시행 구분 필요'
    return ''


def treasury_buyback(title, summary=''):
    """Require both the no-BTC disclosure and the preferred-share allocation."""
    if not (NO_PURCHASE.search(title) and re.search(
            r'스트래티지|스트레티지|\b(?:MicroStrategy|Strategy|MSTR)\b', title)):
        return None
    if re.search(r'재개|정정|예정|계획|전망|반박|재차|다음\s*주|'
                 r'\b(?:resum\w*|next week|plans?|will|may|could|would|denies|correction)\b', title, re.I):
        return None
    if re.search(r'\b(?:buybacks?|repurchases?|buys? back|bought back|puts?.{0,32}into)\b.{0,30}\bSTRC\b|\bSTRC\b.{0,30}\b(?:buybacks?|repurchases?)\b|'
                 r'(?:우선주|STRC).{0,26}(?:매입|매수|되사|사들)|'
                 r'\bpreferred (?:shares?|stock) (?:buybacks?|repurchases?)\b',
                 title + ' ' + summary[:480], re.I):
        return 'strategy', 'no-btc', 'preferred-buyback'


def _report_year(text, year):
    years = set(re.findall(r'(?<!\d)(20\d{2})(?!\d)', text))
    if len(years) == 1:
        return int(next(iter(years)))
    if not year or years:
        return None
    if re.search(r'올해|올들어|금년|\b(?:YTD|year.to.date|this year)\b', text, re.I):
        return year
    if re.search(r'내년|\bnext year\b', text, re.I):
        return year + 1
    if re.search(r'지난해|작년|\blast year\b', text, re.I):
        return year - 1
    return None


def _metric_release(kind, lead, year):
    period = _report_year(lead, year)
    if not period or re.search(r'분기|상반기|하반기|이번\s*달|\d+\s*월|주간|월간|'
                               r'\b(?:[QH][1-4]|quarter\w*|weeks?|months?)\b', lead, re.I):
        return None
    subjects = _issuers(lead) if kind == SUPPLY else _keys(NETWORKS, lead)
    figures = _amounts(lead)
    if kind == FUNDS and len(subjects) > 1:
        # One language often gives both totals in addition to the difference.
        gap = re.search(r'보다\s*(?:약\s*)?|\bby\s+(?:about\s+)?', lead, re.I)
        if not gap:
            return None
        figure = AMOUNT.match(lead, gap.end())
        if not figure:
            return None
        figures = _amounts(figure[0])
    if len(figures) == 1:
        currency, amount = next(iter(figures))
        return kind, tuple(sorted(subjects)), period, _change_sign(lead), currency, int(amount)


@lru_cache(maxsize=2048)
def announcement(title, summary='', year=None):
    """Unambiguous same action within the shared 72h window; uncertain cases get full review."""
    lead = title.replace('#', '')
    if not lead.strip():
        return None
    event = coverage.announcement(lead, summary, year)
    if event:
        return event
    if '금리' in lead:
        monthly = lending_release(lead, year)
        if monthly:
            return monthly
    disclosure = treasury_buyback(lead, summary)
    if disclosure:
        return disclosure
    ties = _ties(lead)
    if ties:
        return ties
    kind = scope(lead)
    if kind in confirmed.NOTES:
        return confirmed.announcement(kind, lead, summary, year, _report_year)
    if kind == RESERVE and not re.search(
            r'완료|입금|조정|비율\s*(?:인상|인하)|실적|첫\s*이체|'
            r'\b(?:deposited|received|credited|revised|transferred|changes?)\b', lead, re.I):
        return kind, reserve_country(lead), 'btc-mining-allocation'
    # The same unusually specific public quote can recur in translated coverage.
    # A general request, a decision, or a later retraction is not that quote.
    if kind == REQUEST and _all(lead, r'트럼프|\bTrump\b', r'연준|연방준비제도|\bFed(?:eral Reserve)?\b',
                                 r'(?:최대|가장\s*(?:크고\s*)?(?:위험한|큰))의?\s*적|'
                                 r'\b(?:most dangerous|biggest|greatest) enemy\b'):
        return kind, 'trump', 'fed', _direction(lead), 'greatest-enemy'
    if not NOISE.search(lead) and not re.search(
            r'법안\s*발의|추진|예고|예정|상임위|소위|시행|발효|서명|철회|보류|부결|반대|'
            r'\b(?:propos\w*|committee|reject\w*|veto\w*|signed|effective|takes effect|enforc\w*)\b', lead, re.I):
        vote = payment_vote(lead, summary)
        if vote:
            return vote
        extension = re.search(r'저축은행.{0,15}특별\s*계정.{0,56}?(?<!\d)(\d+)\s*년\s*연장', lead)
        if extension and re.search(r'(?:국회|본회의).{0,16}(?:통과|의결|가결)', lead + ' ' + summary[:350]):
            return 'savings-bank-special-account', extension[1], 'parliament-passed'
    if kind in (SUPPLY, FUNDS):
        return _metric_release(kind, lead, year)
    if not re.search(r'정정|연기|철회|후속|추가\s*발행|집행|모집\s*결과|변경|유예|연장|납부|이의|제재|과태료|'
                     r'\b(?:postpon\w*|delay\w*|penalt\w*|revis\w*)\b', lead, re.I):
        if _all(lead, r'유럽연합|\bEU\b|EU의|유럽\s*연합|\bDAC\s*8\b',
                r'가상자산|암호자산|암호화폐|DAC\s*8|crypto', r'과세|세금|보고|DAC\s*8|tax|reporting',
                r'첫(?:해|.{0,18}수집)|수집.{0,12}첫해|\bfirst\b',
                r'수집|collection', r'종료|마감|끝|\b(?:ends?|deadline|closes?)\b'):
            return 'eu-digital-tax', 'first-collection-close'
        if _all(lead, r'개인\s*투자용\s*국채', r'발행') and not re.search(r'분기|반기|\d+월|입찰|청약\s*개시', lead):
            period = _report_year(lead, year)
            total = re.search(r'(\d[\d,.]*)\s*조\s*(?:원)?\s*(?:이상|규모)?\s*발행', lead)
            if period and total:
                return 'retail-treasury', period, total[1].replace(',', '')
        if kind == DEFENCE and _all(lead, r'청와대|국가안보실|대통령실|靑', r'보안', r'점검'):
            count = re.search(r'시스템\s*([\d,]+)\s*여?\s*개', lead)
            plan = re.search(r'(?<!\d)(1[0-2]|[1-9])월.{0,12}투입', lead + ' ' + summary)
            if count and plan and 'AI' in lead + summary and not re.search(r'투입\s*완료|실전\s*가동', lead):
                return 'core-systems-audit', count[1].replace(',', ''), plan[1]
    if kind == SHARING and re.search(r'\bFIRST\b|금융보안\s*통합관제', lead + ' ' + summary, re.I):
        if re.search(r'시범|시험', lead + ' ' + summary) and not re.search(r'정식|종료|전면\s*확대', lead):
            return kind, 'FIRST', 'pilot'
    return None
