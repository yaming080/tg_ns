"""Recognise reported actions, then require their evidence independently of the headline."""
import re
from datetime import datetime, timezone

from news_dec26_scope import _all
from news_industry_evidence import _amounts
import news_team_reports as speakers


# One intake boundary for the release. Never reset it on restart or a policy edit.
ENABLED_AT = datetime(2026, 12, 30, 19, 25, tzinfo=timezone.utc)

CHARGE = '거래소 경영진에 대한 검찰 기소'
ARREST = '가상자산을 이용한 자금세탁 수사와 체포'
FUNDING = '국책금융기관의 산업·지역 정책자금 공급 계획'
PILOT = '금융권 자동 이체·결제 실증'
BENCHMARK = '주요 결제망의 실측 성능 시험'
VALIDATION = '주요 네트워크 검증 규칙의 구체적인 변경 일정'
DIVERSION = '에너지 수송선의 실제 항로 변경'
REBUTTAL = '업계 주요 인사의 구체적인 주장 반박'
BREACH = '가상자산 서비스의 정보보호 사고 공지'

NOTES = {
    CHARGE: '검찰이 기소한 거래소와 직책, 혐의를 밝힌다. 기소를 유죄 확정이나 거래소 영업 중단으로 해석하지 않는다.',
    ARREST: '수사기관과 실제 체포, 혐의를 쓴다. 추적된 거래액을 피해액이나 압수액으로 단정하지 않는다.',
    FUNDING: '국책은행, 정책 지원 대상, 금액과 발표 단계를 쓴다. 출시 예정과 집행 완료를 구분하고 상품 가입을 권유하지 않는다.',
    PILOT: '시범 운영 주체, 이체·결제 범위와 조건을 밝힌다. 실증 계획을 전면 도입으로 쓰지 않는다.',
    BENCHMARK: '연구 환경에서 직접 측정해 새로 발표한 수치는 심사한다. 시험 주체와 경로, 측정 단위를 쓰고 메인넷의 실제 처리량으로 오인하지 않게 한다. 정식 출시 일정은 필수 요건이 아니다.',
    VALIDATION: '공식 발표에 따른 검증 규칙의 변경 대상과 예정일, 일시 적용 여부를 밝힌다. 유지되는 규칙까지 중단된 것처럼 쓰지 않는다.',
    DIVERSION: '선박 종류와 실제로 바뀐 경로를 쓴다. 유가·운임 전망 및 추정 영향은 생략한다.',
    REBUTTAL: '실명 인사의 새 반박과 그가 제시한 근거를 귀속한다. 과거 인용과 현재 발언을 구별하고 시세 전망은 생략한다.',
    BREACH: '발표 주체와 확인된 무단 접근을 쓴다. 실제 노출 범위가 조사 중이면 그 불확실성을 유지한다. 자산 탈취나 피해 규모를 단정하지 않는다.',
}
TOPICS = {
    CHARGE: ('검찰', '서울남부지검', '빗썸', '업비트', '거래소', '기소', '횡령', '배임', '금융당국'),
    ARREST: ('경찰', '검찰', '자금세탁', '암호화폐', '스테이블코인', 'USDT', 'USDC', '인도', '체포'),
    FUNDING: ('산업은행', '한국산업은행', '수출입은행', '기업은행', '정책금융', '정책자금', '반도체', 'AI',
              '데이터센터', '우대금리', '특화산업', '전략산업', '공급망', '첨단산업'),
    PILOT: ('금융위원회', '금융위', '금융당국', '한국은행', 'AI', '인공지능', '규제샌드박스', '송금', '결제', '이체'),
    BENCHMARK: ('XRP레저', '이더리움', '스텔라', '블록체인', '테스트넷', '메인넷', '결제', '처리량', '검증자',
                '성능시험', '시험', 'TPS', '실험'),
    VALIDATION: ('이더리움', '이더리움재단', 'XRP레저', '메인넷', '검증자', '업그레이드', '슬래싱', '블록', 'AI'),
    DIVERSION: ('LNG', '액화천연가스', '운반선', '유조선', '원유', '미국', '쿠바', '멕시코만', '해협', '항로', '수출'),
    REBUTTAL: ('암호화폐', '폰지', '사기', '공개원장', '스카이브릿지캐피털', '나심탈레브'),
    BREACH: ('비트코인택스', '암호화폐', '거래소', 'API', '클라우드', '보안', '고객정보', '개인정보', '데이터베이스'),
}

# Match the institution/network in both the article and the final Korean copy.
VENUES = {
    'bithumb': r'빗썸|\bBithumb\b', 'upbit': r'업비트|두나무|\b(?:Upbit|Dunamu)\b',
    'korbit': r'코빗|\bKorbit\b', 'coinone': r'코인원|\bCoinone\b',
    'binance': r'바이낸스|\bBinance\b', 'coinbase': r'코인베이스|\bCoinbase\b',
    'kraken': r'크라켄|\bKraken\b', 'bybit': r'바이비트|\bBybit\b',
}
SERVICES = {
    **VENUES, 'bitcoin.tax': r'비트코인\s*택스|\bBitcoin[.-]?Tax\b',
    'koinly': r'코인리|\bKoinly\b', 'cointracker': r'코인트래커|\bCoinTracker\b',
}
POLICY_BANKS = {
    'kdb': r'산업은행|(?<![가-힣])산은(?:[은이의,]|(?![가-힣]))|\bKDB\b',
    'exim': r'수출입은행|수은(?=,|\s)|Korea Eximbank',
    'ibk': r'기업은행|\bIBK\b', 'korea': r'금융위원회|금융위(?:가|는|,|\s|$)|금융당국',
}
EXEC = r'대표|경영진|임원|회장|\b(?:CEO|CFO|chairman|executives?|founder|chief)\b'
CHARGED = r'(?<!불)기소(?!\s*(?:검토|예정|유예|취소))|\b(?:indicts?|indicted|indictment|charged)\b'
LAW = r'검찰|지검|검사|prosecutor|district attorney|justice department'
POLICE = LAW + r'|경찰|수사기관|\b(?:police|authorities|FBI|agents)\b'
LAUNDER = r'자금\s*세탁|돈세탁|launder(?:ing|ed)?'
TAKEN = r'체포|검거|(?<!불)구속|\b(?:arrests?|arrested|detained|detains)\b'
ASSET = r'가상\s*자산|디지털\s*자산|암호화폐|코인|테더|\b(?:cryptos?|cryptocurrenc\w*|USDT|USDC|Tether|stablecoins?|bitcoin|BTC)\b'
PROGRAM = r'특별자금|전략\s*산업|특화\s*산업|정책\s*(?:금융|자금)|산업\s*(?:육성|지원)|공급망|메가\s*프로젝트|성장\s*엔진|첨단\s*산업'
SUPPORT = r'지원|공급|조성|투입|출시|배정|신설'
MONEY = r'\d[\d,.]*\s*(?:조|억)\s*원'
BANKING = r'금융권|금융당국|금융위|금융사|은행|금융결제원|금융감독원|\b(?:banks?|central bank|banking|financial regulators?)\b'
AUTHORITY = r'금융위원회|금융위|금융당국|은행|금융감독원|금융결제원|\b(?:bank|regulator|authority)\b'
AGENT = r'AI\s*(?:결제|이체|에이전트|대리인)|인공지능.{0,10}에이전트|agentic|AI agents?'
PAY = r'송금|이체|결제|payments?|transfers?'
TRIAL = r'실증|시범|샌드박스|\b(?:pilot\w*|sandbox|trials?)\b'
RATE = r'(?:초당|TPS\b|per second|(?:payments?|transactions?) (?:a|per) second)'
TEST = r'시험|테스트|실험|실측|연구|benchmark|research|\btest(?:s|ed|ing|net)?\b'
MEASURED = r'달성|기록|확인|처리했|돌파|측정|reached|processed|measured|recorded|confirmed|achieved|sustained'
RULE = r'슬래싱|검증자.{0,25}(?:제재|벌점|보상|투표)|합의\s*규칙|\b(?:slashing|validator (?:penalties|rewards|rules)|consensus rules)\b'
CHANGE = r'변경|중단|개편|중지|조정|정지|폐지|도입|\b(?:paus\w+|disabl\w+|suspend\w*|chang\w+|updat\w+|modif\w+|revis\w+)\b'
DATE = r'\d{1,2}\s*월\s*\d{1,2}\s*일|\d{4}-\d\d-\d\d|\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?\s+\d{1,2}\b'
FUEL = r'원유|석유|유조선|천연가스|가스\s*운반선|\b(?:LNG|oil|crude|gas tankers?)\b'
ROUTE = r'해협|수출길|운송로|항로|운하|홍해|\b(?:strait|canal|red sea|route\w*)\b'
SHIP = r'운반선|수송선|유조선|\b(?:ships?|tankers?|carriers?|vessels?)\b'
REROUTE = r'우회(?:했|함|한|하였|하고|중|$)|(?:항로|경로).{0,40}변경(?:했|함|한|하였)|\b(?:diverted|rerouted|changed course|rerouting)\b'
REPLY = r'반박|일축|해명|부인|\b(?:rebuke[ds]?|refute[ds]?|debunk(?:s|ed)?|denie[ds]|reject(?:s|ed)?|push(?:es|ed) back|dispute[ds]?)\b'
CLAIM = r'폰지|다단계|사기|피라미드|매도설|매각설|루머|소문|\b(?:ponzi|fraud|scam|pyramid|rumou?rs?|sell.off allegations)\b'
DATA = r'고객\s*(?:자료|정보|데이터)|개인정보|정보\s*(?:유출|노출)|백업|데이터베이스|api\s*키|customer (?:data|records|information)|database|backups?|API keys?|data breach'
ACCESS = r'무단\s*(?:접근|접속)|침해|유출|정보.{0,10}노출|breach(?:ed)?|unauthori[zs]ed access|(?:attackers?|intruders?).{0,70}accessed'
NOTICE = r'공개|발표|공지|안내|밝혔|확인했|통지|reported|said|disclosed|announced|security notice|confirmed|notified'
NEGATED = (r'사실무근|허위보도|불기소|기소하지|하지\s*않았|혐의없음|무혐의|체포설|미확인\s*루머|'
           r'확인되지\s*않|무단\s*(?:접근|접속)(?:은|이|한\s*사실이)\s*없|'
           r'\b(?:unverified|did not|has not|never|fake news|no evidence of|no (?:breach|unauthori[sz]ed access))\b')
SPEC = r'가격\s*(?:전망|예측)|목표가|급등|급락|시황|홍보|루머인가|\b(?:price (?:target|prediction)|presale|airdrop|sponsored|technical analysis|rumou?red)\b'


def _named(patterns, text):
    return {key for key, pattern in patterns.items() if re.search(pattern, text, re.I)}


def _one(names):
    return next(iter(names)) if len(names) == 1 else None


def _throughput(text):
    match = re.search(r'초당\s*(?:결제\s*|거래\s*)?(?:최대\s*)?([\d,]+)\s*(만)?\s*(?:건|회)|'
                      r'([\d,]+)\s*(?:payments? (?:a|per) second|transactions? per second|TPS\b)', text, re.I)
    if match:
        value = (match[1] or match[3]).replace(',', '')
        if value and len(value) < 12:
            return int(value) * (10000 if match[2] else 1)


def announcement(lead, text, networks):
    """Only collapse matching actions. Leave incomplete keys for semantic review."""
    if re.search(r'추가\s*체포|판결|선고|기각|확정판결|철회|취소|정정|번복|연기|'
                 r'후속|재개|sentenced|acquitted|dismissed|updated|additional arrests|retract\w*', lead, re.I):
        return None
    if _all(lead, EXEC, CHARGED):
        venue = _one(_named(VENUES, lead))
        total = _one({n for unit, n in _amounts(re.sub(r'\bwon\b', '원', text, flags=re.I)) if unit == '원'})
        if venue and total and re.search(r'대여|빌려|대출|\bloan\b', text, re.I):
            return CHARGE, venue, 'loan', total
    if _all(lead, TAKEN, LAUNDER, ASSET):
        count = re.search(r'(\d{1,4})\s*명(?:을|이)?\s*(?:검거|체포|구속)|\barrest(?:s|ed)?\s+(\d{1,4})\b', text, re.I)
        place = _one(_named({'delhi': r'델리|\bDelhi\b', 'seoul': r'서울|Seoul', 'london': r'런던|London',
                             'hongkong': r'홍콩|Hong Kong', 'singapore': r'싱가포르|Singapore'}, text))
        if count and place and re.search(r'경찰|police', text, re.I):
            return ARREST, place, int(count[1] or count[2])
    if _all(lead, SUPPORT, PROGRAM, MONEY):
        bank = _one(_named(POLICY_BANKS, lead))
        amounts = sorted(n for unit, n in _amounts(text) if unit == '원')
        if len(amounts) == 3 and amounts[2] == sum(amounts[:2]):
            amounts.pop()
        if bank and len(amounts) == 2 and not re.search(r'집행|판매\s*개시|소진', lead):
            return FUNDING, bank, tuple(amounts)
    if _all(lead, BANKING, AGENT, PAY, TRIAL) and _all(text, r'금융위|금융권|금융당국', r'본인\s*계좌', '이체'):
        quarter = re.search(r'([1-4])분기', text)
        if quarter and not re.search('시행|실증 완료|시범 결과', lead):
            return PILOT, 'kr-self-transfer', quarter[1]
    if _all(lead, RATE, r'거래|결제|처리|payments?|transactions?|\bTPS\b'):
        network = _one(_named(networks, lead))
        rate = _throughput(lead)
        if network and rate and not re.search(r'상용화|실전|메인넷에서|live on|on (?:the )?mainnet', lead, re.I):
            return BENCHMARK, network, rate
    if _all(lead, RULE, CHANGE) and _all(text, r'투표|attester', r'중단|정지|suspend|pause|disable'):
        network = _one(_named(networks, lead))
        day = re.search(r'(\d{1,2})월\s*(\d{1,2})일|\b([A-Z][a-z]{2})[a-z]*\.?\s+(\d{1,2})\b', text)
        months = 'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split()
        if network and day and (day[1] or day[3] in months) and not re.search(r'시행됨|적용\s*완료|went live|activated', lead, re.I):
            return VALIDATION, network, 'attester-pause', int(day[1] or months.index(day[3])+1), int(day[2] or day[4])
    if _all(lead, ROUTE, r'에너지|가스|유조선|운반선|\bLNG\b') and _all(text, SHIP, r'우회|항로\s*변경'):
        # A shipping response to a strike is not a repeat of the strike.
        destination = re.search(r'([가-힣]{2,12})\s*(?:해협|운하)(?:으)?로\s*우회', text)
        count = re.search(r'(\d{1,4})\s*척', text)
        if destination and count and re.search(r'가스|\bLNG\b', text, re.I):
            return DIVERSION, 'gas', destination[1], int(count[1])
    if _all(lead, REPLY, r'폰지|\bponzi\b', ASSET):
        person = _one(speakers._hits(lead, speakers._NAMES) | _named(_SHORT, lead))
        critic = _one(_named({'taleb': r'탈레브|탈렙|\bTaleb\b', 'schiff': r'피터\s*시프|\bSchiff\b',
                              'roubini': r'루비니|\bRoubini\b'}, lead))
        asset = _one(_named(networks, lead))
        if person and critic and asset:
            return REBUTTAL, person, critic, asset, 'ponzi'
    if _all(lead, DATA, ACCESS) and _all(text, r'고객|customer', r'api\s*(?:키|keys?)|데이터베이스|database'):
        service = _one(_named(SERVICES, lead))
        if service and not re.search(r'피해\s*규모|피해액|보상|복구|confirmed losses|compensat\w+', lead, re.I):
            return BREACH, service, 'customer-records'
    return None


def _same(patterns, title, text):
    source = _named(patterns, title)
    return bool(source and source <= _named(patterns, text))


# A surname can identify a speaker in a headline only if the actual article
# includes that person's full name. Do not generalise to anonymous analysts.
_SHORT = {key: r'\b' + re.escape(names[0].split()[-1]) + r'\b'
          for key, names in speakers.PEOPLE.items() if ' ' in names[0] and len(names[0].split()[-1]) >= 5}


def _speaker(title, body):
    return (speakers._hits(title, speakers._NAMES) | _named(_SHORT, title)) & speakers._hits(body, speakers._NAMES)


def scope(title, networks):
    if not title or re.search(SPEC, title, re.I):
        return ''
    if _all(title, EXEC, CHARGED) and _named(VENUES, title):
        return CHARGE
    if _all(title, ASSET, LAUNDER, TAKEN):
        return ARREST
    if _all(title, PROGRAM, SUPPORT, MONEY) and _named(POLICY_BANKS, title):
        return FUNDING
    if _all(title, BANKING, AGENT, TRIAL, PAY):
        return PILOT
    if _all(title, RATE, r'\d', r'결제|거래|처리|payments?|transactions?|\bTPS\b') and re.search(TEST + '|' + MEASURED + r'|\bproves?\b', title, re.I):
        if _named(networks, title):
            return BENCHMARK
    if _all(title, RULE, CHANGE):
        if _named(networks, title):
            return VALIDATION
    if _all(title, ROUTE, r'운반선|유조선|수출길|에너지|항로|우회|tankers?|carrier|divert|rerout') and re.search(FUEL + '|에너지', title, re.I):
        return DIVERSION
    if _all(title, REPLY, CLAIM, ASSET) and (speakers._hits(title, speakers._NAMES) or _named(_SHORT, title)):
        return REBUTTAL
    if _all(title, DATA, ACCESS) and (re.search(ASSET, title, re.I) or _named(SERVICES, title)):
        return BREACH
    return ''


def _access_confirmed(text):
    return bool(re.search(r'무단\s*(?:접근|접속)|unauthori[sz]ed access|'
                          r'(?:attackers?|intruders?).{0,70}(?:accessed|obtained access)|'
                          r'(?:confirmed|reported|disclosed).{0,45}(?:data breach|intrusion)', text, re.I))


def _proof(kind, title, line, passage, networks):
    if re.search(NEGATED, line, re.I):
        return False
    if kind == CHARGE:
        return (_same(VENUES, title, line) and _all(line, CHARGED, EXEC) and re.search(LAW, passage, re.I)
                and not re.search(r'기소\s*여부|기소를?\s*(?:검토|요구)|charges? dropped|may be|could be|plans? to', line, re.I))
    if kind == ARREST:
        return (_all(line, POLICE, TAKEN) and _all(passage, ASSET, LAUNDER)
                and not re.search(r'(?:체포|구속)\s*(?:영장|예정|방침|검토)|arrest warrant|plans? to arrest|may arrest', line, re.I))
    if kind == FUNDING:
        return _same(POLICY_BANKS, title, passage) and _all(line, SUPPORT, MONEY) and _all(passage, PROGRAM)
    if kind == PILOT:
        return _all(line, AGENT, PAY, TRIAL) and _all(passage, AUTHORITY)
    if kind == BENCHMARK:
        return (_same(networks, title, passage) and _all(line, RATE, MEASURED, r'\d[\d,]*')
                and _all(passage, TEST) and not re.search(r'목표로|목표치|aims? to|could reach|projected', line, re.I))
    if kind == VALIDATION:
        return (_same(networks, title, passage) and _all(line, CHANGE, RULE)
                and _all(passage, DATE, r'재단|개발진|개발자|foundation|developers?',
                         r'예정|일정|발표|공지|scheduled|announc\w*|confirmed')
                and not re.search(r'제안에\s*불과|일정\s*미정|might|considering|proposal only', line, re.I))
    if kind == DIVERSION:
        return (_all(line, SHIP, REROUTE, ROUTE) and _all(passage, FUEL)
                and not re.search(r'우회할|우회\s*(?:검토|전망)|if diverted|may have|could|might', line, re.I))
    if kind == REBUTTAL:
        return (_speaker(title, passage) and _all(passage, CLAIM, ASSET)
                and _all(line, REPLY + r'|not a (?:ponzi|scam)|사기가\s*아니|루머를?\s*부인')
                and _all(passage, r'밝혔|말했|글을|발언|설명|게시|said|explained|tweeted|wrote|responded|posted'))
    if kind == BREACH:
        return (_access_confirmed(line) and _all(passage, DATA, NOTICE)
                and not re.search(r'(?:may|could|might) have (?:been |gained )?(?:access|breach)|possible (?:breach|unauthori[sz]ed access)', line, re.I)
                and (_named(SERVICES, title) <= _named(SERVICES, passage))
                and (_named(SERVICES, passage) or _all(passage, ASSET + r'|거래소|exchange')))
    return False


def evidence_reason(kind, title, body, parts, networks):
    if not any(_proof(kind, title, line, passage, networks) for line, passage in parts):
        return f'{kind} 원문에서 주체와 구체적 조치를 확인할 수 없음'
    return ''


def market_context(kind, text):
    # Only the comparison text changes. Never remove a qualifier from published copy.
    if kind == DIVERSION:
        return re.sub(r'((?:운임|보험료|운송비|해상운임)(?:[·ㆍ/ 및]+(?:보험료|운임))?(?:의)?\s*)상승\s*가능성',
                      r'\1관련 배경', text)
    if kind == REBUTTAL:
        return re.sub(r"\b(?:did not|didn't|does not|never)\s+(?:give|offer|set|provide|name|mention)"
                      r"\s+(?:a |any )?price target\b|(?:가격\s*전망|목표가)를?\s*제시하지\s*않",
                      '가격 언급 없음', text, flags=re.I)
    return text


_UNCONFIRMED = r'조사\s*중|미확인|확인되지|확인\s*중|가능성|확정되지|파악\s*중|확인하지\s*못'
_EXPOSURE = r'((?:노출|유출|복사|접근)(?:됐을|되었을|했을|되었거나|됐거나|의)?\s*)가능성'


def uncertainty_check_text(kind, text):
    if kind == BREACH:
        return re.sub(_EXPOSURE, r'\1여부', text)
    if kind in (ARREST, CHARGE) and _all(text, POLICE, r'혐의|수사'):
        # An allegation attributed to investigators must not become a
        # statement of guilt just to get through the forecast check.
        return re.sub(r'((?:공모|횡령|유용|세탁|이체|송금|가담|대여|편취)한\s*)것으로\s*보',
                      r'\1혐의', text)
    return text


def caption_reason(kind, title, body, text, networks):
    # Final stage checks preserve the event and the material distinctions
    # even when the summary was produced by an older editor.
    if re.search(SPEC, text, re.I):
        return '투자 전망 또는 홍보 표현 확인 필요'
    if kind == CHARGE:
        if (not _same(VENUES, title, text) or not _all(text, CHARGED, r'혐의|의혹', EXEC)
                or re.search(r'유죄\s*확정|형을?\s*선고|수감', text)):
            return '거래소 기소 주체와 혐의 구분 필요'
    elif kind == ARREST:
        if not _all(text, TAKEN, LAUNDER, r'혐의|의혹|수사') or re.search(
                r'(?:피해|압수)(?:액|금|규모)?(?:은|이|는|가|만)?\s*(?:약\s*)?\d', text):
            return '체포와 자금세탁 혐의, 추적 거래 규모 구분 필요'
    elif kind == FUNDING:
        if not _same(POLICY_BANKS, title, text) or not _all(text, MONEY, SUPPORT):
            return '정책자금 공급 주체와 금액 확인 필요'
        if re.search('계획|예정', body) and not re.search('계획|예정|추진|하기로', text):
            return '정책자금 지원 계획과 집행 완료 구분 필요'
    elif kind == PILOT:
        if (not _all(text, AGENT, PAY, TRIAL) or re.search('전면\\s*(?:허용|시행|도입)', text)
                or (re.search('한도', body) and '결제' in text and '한도' not in text)):
            return '금융 실증 범위와 결제 한도 확인 필요'
    elif kind == BENCHMARK:
        if (not _same(networks, title, text) or not _all(text, RATE, TEST, r'\d')
                or re.search(r'메인넷(?:에서|이|의)?\s*(?:도입|적용\s*완료|달성|초당)|실제\s*상용망에서', text)):
            return '연구용 처리량과 메인넷 실적 구분 필요'
    elif kind == VALIDATION:
        if not _same(networks, title, text) or not _all(text, CHANGE, RULE, DATE, r'예정|계획|예고|하기로'):
            return '검증 규칙의 변경 시점과 예정 단계 확인 필요'
        if re.search(r'temporar|일시', body, re.I) and not re.search('일시|한시|임시', text):
            return '검증 규칙의 임시 조치 명시 필요'
    elif kind == DIVERSION:
        if not _all(text, FUEL, SHIP, ROUTE, r'우회|경로.{0,38}변경|항로.{0,22}변경'):
            return '선박 종류와 실제 항로 변경 확인 필요'
    elif kind == REBUTTAL:
        if not _speaker(title, body) & speakers._hits(text, speakers._NAMES) or not _all(text, REPLY, CLAIM, ASSET):
            return '실명 발언자의 반박과 논거 확인 필요'
    elif kind == BREACH:
        if (not _all(text, DATA, ACCESS) or not _named(SERVICES, title) <= _named(SERVICES, text)
                or (re.search(r'cannot confirm|potentially|may have|could have|확인\s*중|조사\s*중|가능성', body, re.I)
                    and (not re.search(_UNCONFIRMED, text) or re.search(r'전(?:부|량|체).{0,16}유출\s*(?:확정|완료)', text)))):
            return '침해 사실과 미확인 노출 범위를 분리해 명시해야 함'
    return ''
