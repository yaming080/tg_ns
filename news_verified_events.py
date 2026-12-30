"""Route verifiable policy and industry developments to the existing review pipeline."""
from datetime import datetime, timedelta, timezone
from functools import lru_cache
import re

from news_dec26_scope import ASSET, _all
from news_resume import publication_time
import news_team_reports as reports

# Fixed release boundary. The same instant gates both feed time and original page time.
ENABLED_AT = datetime(2026, 12, 27, 16, 45, tzinfo=timezone.utc)
STARTUP = timedelta(days=1)
FRESH = timedelta(hours=2)
POLL_INTERVAL = timedelta(hours=1)
MONEY = '중앙은행의 디지털화폐·예금토큰·지급결제 계획'
EXEC = '주요 거래소 경영진의 이용자 정책 설명'
SERVICE = '디지털자산 신규 기능·기술 실증'
STATUTE = '디지털자산 법안 심의·의결·시행 단계'
FINDINGS = '거래소 보안 사고의 공식 조사 결과'

NOTES = {
    MONEY: '발표한 중앙은행과 실증·시범·확대·실제 가동 단계를 명시한다. 예금토큰과 CBDC를 구별하고, 실험을 전면 도입이나 기준금리 결정으로 단정하지 않는다.',
    EXEC: '거래소와 실명 책임자가 어떤 기준을 설명했는지 첫 문장에 밝힌다. 발언으로 귀속하고 영구정지·일시 동결·추가 본인확인 등 적용 대상을 구별한다. 기존 기준 설명을 새 규정 시행으로 쓰지 않는다.',
    SERVICE: '회사와 실제 추가한 기능, 적용 지역·대상 및 출시 단계를 확인한다. 예측시장은 서비스명으로 심사한다. 가격 전망·이용 권유·베팅 방법과 홍보는 제외한다. 실명 개발자가 직접 구축한 개인 서버의 실측치는 개인 장비·발표자·측정 단위를 명시하고 전체 네트워크 처리량으로 확대하지 않는다.',
    STATUTE: '국가, 대상, 조치와 현재 단계를 적는다. 하원·상원·서명·공포·시행을 구별하고 추가 서명이나 시행일 등 남은 조건을 보존한다. 처벌 상한을 확정 형량으로 쓰지 않는다.',
    FINDINGS: '거래소 또는 조사 당국의 새 조사 결과와 발표 주체만 인용한다. 회사의 원인 설명과 독립 검증을 구분한다. 기존 피해 수치 반복, 공격 재현 절차, 가해자 추정은 쓰지 않는다.',
}

# Require a recognizable institution and a matching action. Never use footer tags as evidence.
BANKS = {
    '한국은행': r'한국은행|(?<![가-힣])한은(?!행)|\b(?:Bank of Korea|BOK)\b',
    '유럽중앙은행': r'유럽중앙은행|\b(?:ECB|European Central Bank)\b',
    '일본은행': r'일본은행|일본\s*중앙은행|\b(?:BOJ|Bank of Japan)\b',
    '영란은행': r'영란은행|영국\s*중앙은행|\b(?:BOE|Bank of England)\b',
    '인민은행': r'인민은행|\b(?:PBOC|People[’\x27]s Bank of China)\b',
    '연준': r'연방준비제도|연준|\b(?:Fed|Federal Reserve)\b',
}
BANK = '|'.join(BANKS.values()) + r'|중앙은행|\bcentral bank\b'
DEPOSIT = r'예금\s*토큰|토큰화(?:된)?\s*예금|\b(?:deposit tokens?|tokeni[zs]ed deposits?)\b'
DIGITAL = (DEPOSIT + r'|디지털\s*(?:화폐|원화|유로|엔화)|지급\s*결제|결제망|결제\s*인프라|'
           r'\b(?:CBDCs?|digital (?:currenc\w*|euro|won|yen)|payment (?:systems?|networks?|infrastructure))\b')
PILOT = r'실증|실거래|시범|시험|테스트|상용화\s*기반|\b(?:pilots?|trials?|tests?|testing|experiment\w*)\b'
PLAN = (PILOT + r'|고도화|도입|확대|착수|개편|가동|개통|운영\s*개시|추진|'
        r'\b(?:introduc\w*|expand\w*|launch\w*|upgrad\w*|rolls? out|approv\w*)\b')
OFFICIAL = (r'발표|보고서|운영\s*방향|공개|밝혔|의결|시행|착수|추진|개시|계획|도입했|'
            r'\b(?:announc\w*|publish\w*|disclos\w*|approv\w*|launch\w*|said|confirmed|policy|statement|plans?|will run|began|started)\b')

EXCHANGES = {
    '바이낸스': r'바이낸스(?!코인)|\bBinance\b', '코인베이스': r'코인베이스|\bCoinbase\b',
    '크라켄': r'크라켄|\bKraken\b', '바이비트': r'바이비트|\bBybit\b',
    '업비트': r'업비트|두나무|\b(?:Upbit|Dunamu)\b', '빗썸': r'빗썸|\bBithumb\b',
    '오케이엑스': r'오케이엑스|\bOKX\b', '비트겟': r'비트겟|\bBitget\b',
    '파리부': r'파리부|\bParibu\b', '제미니': r'제미니\s*거래소|\bGemini exchange\b',
    '고팍스': r'고팍스|\bGopax\b', '크립토닷컴': r'크립토닷컴|\bcrypto\.com\b',
}
COMPANIES = {**EXCHANGES, '리플': r'리플(?!레저)|\bRipple\b', '서클': r'서클|\bCircle\b',
             '테더': r'테더|\bTether\b', '컨센시스': r'컨센시스|\bConsenSys\b',
             '메타마스크': r'메타마스크|\bMetaMask\b'}
EXCHANGE = '|'.join(EXCHANGES.values())
COMPANY = '|'.join(COMPANIES.values())
VENUE = EXCHANGE + r'|(?:암호화폐|가상자산|코인)\s*거래소|\bcrypto(?:currency)? exchange\b'
PEOPLE = {k: reports.PEOPLE[k] for k in ('리처드텅', '브라이언암스트롱')}
PEOPLE['허이'] = ('He Yi', 'Yi He', '허이', '허 이')
NAMES = reports._aliases(PEOPLE)
LEADER = reports.ROLE + r'|경영진|책임자|임원|\b(?:COO|CSO|CISO|executive|co-founder)\b'
ACCOUNT = r'계정|계좌|출금|입출금|본인\s*인증|고객\s*확인|이용자\s*보호|\b(?:KYC|accounts?|withdrawals?|user protection)\b'
RULE = r'정지|차단|동결|인증|제한|기준|정책|심사|\b(?:banned|bans?|suspend\w*|suspension|freez\w*|frozen|verif\w*|restric\w*|policy|policies|limits?)\b'
SAYS = reports.REPORTED + r'|밝힘|설명|언급|전함|강조|공개|말함|입장|\b(?:addresses|clarif\w*|details)\b'
PREDICTION = r'예측\s*시장|\bprediction[ -]markets?\b'
FEATURE = (PREDICTION + r'|결제|송금|전자지갑|지갑|기관\s*수탁|토큰화|스테이블코인|온체인|'
           r'\b(?:payments?|remittances?|wallets?|custody|tokeni[zs]ation|stablecoins?|on.chain|cross.border transfers?)\b')
LAUNCH = (r'개시|출시|도입|개통|기능(?:을)?\s*추가|지원\s*시작|통합|제공\s*시작|'
          r'\b(?:launch(?:es|ed)|introduc(?:es|ed)|unveil(?:s|ed)|roll(?:s|ed) out|adds|added|integrat(?:es|ed)|now supports?|went live|goes live)\b')
PENDING = (r'(?:출시|도입|개시|기능\s*추가|통합|지원)\s*(?:할\s*)?(?:예정|계획|검토|예고|연기|준비|추진)|'
           r'\b(?:to|will|may|could|would|might|can|plans?|proposes?) (?:soon )?(?:launch|add|integrate|introduce|roll out|offer)\b|'
           r'\b(?:considering a launch|launch postponed|delayed launch|set to|not yet available)\b')
PILOT_START = (r'정식\s*출시|개통|(?:실거래|실증|시범(?:\s*사업)?|테스트|시험)(?:을|를|에)?\s*(?:시작|개시|착수|돌입)|'
               r'\b(?:went live|launches|launched|starts|started|begins|began|kicks off)\b')
BUILDERS = reports._aliases({k: reports.PEOPLE[k] for k in (
    '데이비드슈워츠', '비탈릭부테린', '찰스호스킨슨', '아담백')})
NETWORKS = {
    'xrpl': r'엑스알피레저|리플\s*원장|\bXRP\s*Ledger\b|XRP레저|(?<![a-z])XRPL(?![a-z])',
    'ethereum': r'이더리움|\bEthereum\b',
    'bitcoin': r'비트코인|\bBitcoin\b',
    'cardano': r'카르다노|카다노|\bCardano\b',
}
OWN = r'개인|직접|자체|자신의|\b(?:personal|own|self.hosted)\b'
SERVER = r'서버|노드|허브|\b(?:server|node|hub)s?\b'
BUILT = r'구축|설치|운영|가동|\b(?:built|running|runs|deployed|set up|operates)\b'
RATE = (r'초당\s*[\d,.]+(?:만|천)?\s*[\d,]*\s*(?:개|건|회|메시지|트랜잭션)|'
        r'\b[\d,.]+\s+(?:peer\s+)?(?:messages|transactions|requests)\s+(?:a|per|each)\s+second\b')

CRYPTO = ASSET + r'|스테이블\s*코인|블록체인|\b(?:stablecoins?|blockchain)\b'
MINING = r'채굴|\b(?:mining|miners?)\b'
PENALTY = r'징역|형사\s*처벌|처벌|벌금|\b(?:prison|jail|penalt\w*|criminal\w*|imprison\w*)\b'
BILL = r'법안|법률|개정안|시행령|입법|규제법|기본법|규정|\b(?:bill|law|act|legislation|regulation[s]?)\b'
CHAMBERS = {
    'upper': r'상원|연방평의회|\b(?:senate|federation council|upper (?:chamber|house))\b',
    'lower': r'하원|국가두마|\b(?:Duma|lower (?:chamber|house)|house of representatives)\b',
}
ASSEMBLY = '|'.join(CHAMBERS.values()) + r'|의회|국회|위원회|\b(?:parliament|congress|lawmakers|committee)\b'
PASSED = r'통과|의결|가결|승인|\b(?:passes|passed|adopted|approves?|approved|backs|backed|clears?|cleared)\b'
STEPS = {
    'effect': r'시행(?:에\s*들어|됐|했|된다|한다|$)|발효(?:됐|된다|$)|\b(?:takes? effect|took effect|goes into effect|entered into force|in force)\b',
    'signed': r'서명(?:했|함|$|하고)|공포(?:했|함|$)|\b(?:signs|signed|enacted|promulgated)\b',
    'rejected': r'부결|거부권\s*행사|폐기|\b(?:vetoed|vetoes|rejects|rejected)\b',
    'pass': PASSED,
    'filed': r'발의|상정|제출|\b(?:files|filed|introduces?|introduced|tables|tabled)\b',
}
STEP = '|'.join(STEPS.values())
REMAINING = (r'상원.{0,8}(?:승인이?\s*남|넘겨|대기)|서명.{0,12}(?:필요|남아|남았|기다|대기|앞두)|'
             r'\b(?:await\w*|pending|requires?|needs?)\b.{0,55}(?:signature|assent|approval)|signature.{0,20}needed')
INCIDENT = r'해킹|탈취|침해|유출|도난|보안\s*사고|\b(?:hack(?:ed|s|ing)?|breach(?:es|ed)?|attack|theft|exploit|incident)\b'
RESULT = (r'조사\s*(?:결과|보고서)|사후\s*보고서|경위|원인|침입\s*경로|공격\s*(?:경로|수법)|'
          r'\b(?:post.mortem|findings|investigation (?:results?|report)|traced?|root cause|attack vector|attribut\w*|links? .{0,75} to)\b')
REPORTER = r'경찰|수사\s*당국|금융당국|감독원|\b(?:police|prosecutors?|regulator|authorities|FBI)\b'
DENIED = (r'부인|조작된|사실무근|가짜\s*(?:공지|발표)|결정된\s*바\s*없|확정되지\s*않|발표한\s*적.{0,5}없|'
          r'(?:통과|승인|출시|도입|지원|공개|시행|발표)(?:을|를)?\s*하지\s*않|'
          r'\b(?:denies|denied|unsubstantiated|no (?:such )?plans?|not (?:yet )?(?:passed|approved|launched|confirmed|released)|fabricated)\b')
EXCLUDE = (reports.NOISE + '|' + reports.SALES + '|' + DENIED +
           r'|판매\s*이벤트|특판|할인|리워드|수익률|경품|당첨|급등|급락|매수|매도|투자\s*전망|가격\s*분석|'
           r'예상|유력|가능성|의혹|지지\s*촉구|도입설|출시설|통과설|추진설|출시\s*(?:예정|계획|검토)|'
           r'\b(?:price (?:predictions?|forecasts?|targets?)|odds|wagers?|gambling)\b|'
           r'\b(?:might|likely|expects?|forecast\w*|predicts?|speculat\w*|betting odds|win rate|win big|profit|'
           r'rewards?|bonus|plans? to launch|considering|allegedly|sponsored|how to|rumou?r\w*|calls for|urges?)\b')


def has(pattern, text):
    return bool(re.search(pattern, text, re.I))


def _labels(table, text):
    return {key for key, pattern in table.items() if has(pattern, text)}


def _names(text):
    return reports._hits(text, NAMES)


def _mining_penalty(text):
    return _all(text, MINING, PENALTY, r'불법|미등록|무등록|무허가|\b(?:illegal|unregistered|unauthori[sz]ed|unlicensed)\b')


@lru_cache(maxsize=2048)
def speculative_claim(title):
    """Stop specific misleading headlines even when a broader legacy rule also matches."""
    if has(r'\b(?:betting|gambling|wagers?|odds)\b|베팅\s*(?:방법|추천)|'
           r'\b(?:BTC|XRP|ETH|bitcoin|ethereum)\s*(?:price\s*)?(?:will\s+)?(?:hit|reach|above|below|at|to)?\s*\$\s*\d|'
           r'가격\s*(?:전망|예측)|\bprice (?:forecasts?|predictions?|targets?)\b', title):
        if (_all(title, COMPANY, FEATURE) or _all(title, CRYPTO, BILL, STEP)):
            return True
    if has(r'(?:법안|개정안|법률)(?:이|의)?\s*(?:통과|승인)\s*(?:전망|기대|가능성)', title):
        return has(CRYPTO, title) and not has(r'통과했|통과시|의결했|가결됐', title)
    if has(r'원인\s*(?:불명|미상|미확인)|원인.{0,8}추측|'
           r'\b(?:cause (?:is )?(?:still )?unknown|unverified claims?|analyst suspects|unconfirmed findings)\b', title):
        return _all(title, INCIDENT, VENUE)
    return False


def _step(text):
    # An upcoming signature after a vote does not mean a bill has been signed.
    if has(r'통과\s*(?:전망|예정|예상|기대)|승인\s*(?:기대|전망)|서명\s*(?:예정|전망)|'
           r'(?:시행|발효)\s*(?:예정|전망)|\b(?:may|could|expected to|set to|will)\s+(?:pass|sign|approve|take effect)\b', text):
        return ''
    return next((k for k, pattern in STEPS.items() if has(pattern, text)), '')


def _launch(text):
    # A wallet used by an outside vendor does not make the exchange the provider.
    return (not has(PENDING, text) and not has(
                rf'\b(?:on|via|using|through) (?:{COMPANY}) (?:wallet|platform)|'
                rf'(?:{COMPANY})(?:의)?\s*(?:지갑|월렛|플랫폼)(?:에서|을\s*통해|을\s*이용|용)', text)
            and has(rf'(?:{COMPANY}).{{0,85}}(?:{LAUNCH})|(?:{LAUNCH})\s+by\s+(?:{COMPANY})', text))


def _operating_result(title):
    return (has(SERVER, title) and _all(title, OWN, BUILT, RATE)
            and bool(reports._hits(title, BUILDERS)) and bool(_labels(NETWORKS, title)))


@lru_cache(maxsize=4096)
def stage_tokens(title):
    """Only distinguish explicit milestones. Exact link and final event checks still apply."""
    if (has(BILL, title) or _mining_penalty(title)) and (has(CRYPTO, title) or _mining_penalty(title)):
        step = _step(title)
        if step == 'pass':
            houses = _labels(CHAMBERS, title)
            if len(houses) != 1:
                return frozenset()
            step = next(iter(houses))
        if step:
            return frozenset({'stage_bill_' + step})
    if _all(title, BANK, DIGITAL, PILOT):
        if has(PILOT_START, title) and not has(PENDING, title):
            return frozenset({'stage_pilot_started'})
        if has(r'계획|예정|추진|기반|방침|\b(?:sets|plans?|scheduled|will run)\b', title):
            return frozenset({'stage_pilot_planned'})
    if _all(title, INCIDENT, VENUE):
        if has(RESULT, title):
            return frozenset({'stage_breach_findings'})
        if has(r'발생|피해|도난|피격|\b(?:hit by|suffers?|lost|hacked)\b', title):
            return frozenset({'stage_breach_initial'})
    return frozenset()


@lru_cache(maxsize=2048)
def scope(title):
    if not title or has(EXCLUDE, title) or speculative_claim(title):
        return ''
    if _all(title, BANK, DIGITAL, PLAN):
        return MONEY
    if _all(title, EXCHANGE, ACCOUNT, RULE) and (has(LEADER, title) or _names(title)) and (
            has(SAYS, title) or has(r'["“‘]', title)):
        return EXEC
    if _operating_result(title):
        return SERVICE
    if _all(title, COMPANY, FEATURE) and _launch(title) and not has(
            r'상장|매매|예치|스테이킹|투자\s*상품|거래쌍|출시\s*일정|'
            r'\b(?:listing|lists|yield|staking|earn|arbitrage|ETF|lock.up|credit vault|sets? (?:a )?date for)\b', title):
        return SERVICE
    if has(CRYPTO, title) or _all(title, ASSEMBLY, MINING, PENALTY):
        if _mining_penalty(title) or (has(BILL, title) and _step(title)):
            return STATUTE
    if _all(title, VENUE, INCIDENT, RESULT):
        return FINDINGS
    return ''


def in_startup(story, *, since=None):
    since = since or ENABLED_AT
    # Keep the limited slot if the page was published before the boundary
    # but its feed entry arrived just after it.
    return any(stamp and since < stamp <= since + STARTUP for stamp in (
        publication_time(story), publication_time({'pub': story.get('page_published_at')})))


def startup_reason(story, now=None, *, since=None):
    since = since or ENABLED_AT
    now = now or datetime.now(timezone.utc)
    if now < since:
        return '신규 심사 유형 적용 시각 전'
    for field in ('pub', 'page_published_at'):
        stamp = publication_time({'pub': story.get(field)})
        if stamp and stamp > now + timedelta(minutes=5):
            return '신규 심사 유형 발행 시각이 미래임'
        if stamp and since < stamp <= since + STARTUP:
            # Crossing the rollout boundary during an hourly run must not
            # discard a story that just appeared. Measure the last interval
            # from the original publication, never from the end of rollout.
            age_limit = min(FRESH, POLL_INTERVAL) if now > since + STARTUP else FRESH
            if now - stamp > age_limit:
                return '신규 심사 유형 초기 보류분 재발송 방지'
    return ''


def _linked(body, *patterns):
    return any(_all(part, *patterns) and not has(DENIED, part)
               for part in re.split(r'(?<=[.!?])\s+|\n+', body))


def _same_subject(table, title, body):
    names = _labels(table, title)
    return not names or bool(names & _labels(table, body))


def _attributed_server_result(title, body):
    # A report can introduce the operator in full and attribute the result
    # in the very next sentence using a surname. Never match a surname alone.
    actions = SAYS + r'|\breported\b'
    parts = re.split(r'(?<=[.!?])\s+|\n+', body)
    for name in reports._hits(title, BUILDERS):
        full = BUILDERS[name]
        if _linked(body, full.pattern, actions, SERVER + '|' + RATE):
            return True
        surname = reports.PEOPLE[name][0].split()[-1]
        for introduction, quote in zip(parts, parts[1:]):
            if (full.search(introduction) and _all(introduction, SERVER, OWN, BUILT)
                    and not has(DENIED, introduction + ' ' + quote)
                    and has(rf'(?:^|,\s*){re.escape(surname)}\s+(?:reported|said|wrote|explained)\b', quote)
                    and has(SERVER + '|' + RATE + r'|\b(?:peer|connection)s?\b', quote)):
                return True
    return False


def evidence_reason(kind, title, body):
    if has(DENIED, body[:340]):
        return '원문이 조치 또는 발표를 부인함'
    if kind == MONEY:
        if (not _same_subject(BANKS, title, body) or not _all(body, BANK, DIGITAL, PLAN, OFFICIAL)
                or not _linked(body, BANK, OFFICIAL, DIGITAL)
                or (has(DEPOSIT, title) and not has(DEPOSIT, body))):
            return '중앙은행·발표 근거·결제 계획 불일치'
    if kind == EXEC:
        people = _names(title)
        if (not _same_subject(EXCHANGES, title, body) or not _all(body, ACCOUNT, RULE)
                or (people and not people & _names(body))):
            return '거래소·책임자·이용자 정책 불일치'
        speaker = '|'.join(NAMES[n].pattern for n in people) or LEADER
        if not _linked(body, speaker, reports.REPORTED + r'|clarified|stated|설명했다', ACCOUNT + '|' + RULE):
            return '원문에 거래소 책임자 발언 근거 부족'
    if kind == SERVICE:
        if _operating_result(title):
            if (not _same_subject(NETWORKS, title, body) or not _all(body, OWN, SERVER, RATE)
                    or not _attributed_server_result(title, body)
                    or not _linked(body, SERVER, RATE)):
                return '직접 운영한 개인 장비의 발언·실측 근거 부족'
            return ''
        subject = _labels(COMPANIES, title)
        feature = PREDICTION if has(PREDICTION, title) else FEATURE
        if not any(_launch(part) and has(feature, part) and subject & _labels(COMPANIES, part)
                   and not has(DENIED, part) for part in re.split(r'(?<=[.!?])\s+|\n+', body)):
            return '회사와 신규 기능의 실제 제공 근거 부족'
    if kind == STATUTE:
        step = _step(title)
        if (not _all(body, CRYPTO, BILL, STEP) or (step and not has(STEPS[step], body))
                or (has(MINING, title) and not has(MINING, body))
                or (not step and not has(PASSED, body))
                or not _same_subject(CHAMBERS, title, body)):
            return '법안 대상·의결 기관·진행 단계 불일치'
        if step in ('', 'pass', 'filed', 'rejected') and not has(ASSEMBLY, body):
            return '법안의 의결 기관 미확인'
        if step == 'signed' and has(REMAINING, body[:360]):
            return '법안 서명 미완료'
    if kind == FINDINGS:
        if (not _same_subject(EXCHANGES, title, body) or not _all(body, VENUE, INCIDENT, RESULT)
                or not _linked(body, VENUE + '|' + REPORTER, RESULT + '|' + INCIDENT,
                               r'발표|공개|밝혔|설명했|확인했|보고서|'
                               r'\b(?:announc\w*|publish\w*|disclos\w*|said|says|attribut\w*|confirmed|post.mortem|found)\b')):
            return '거래소·조사기관의 새 조사 결과 미확인'
    return ''


def caption_reason(kind, title, summary):
    if kind not in NOTES:
        return ''
    if kind == EXEC:
        if not _all(summary, EXCHANGE, ACCOUNT, SAYS) or not _same_subject(EXCHANGES, title, summary) or (
                _names(title) and not _names(title) & _names(summary)):
            return '거래소 책임자·발언 귀속 누락'
    if kind == SERVICE:
        if _operating_result(title):
            if (not _all(summary, OWN, SERVER, RATE, SAYS) or not _same_subject(NETWORKS, title, summary)
                    or not reports._hits(title, BUILDERS) & reports._hits(summary, BUILDERS)
                    or has(r'네트워크\s*전체|전체\s*(?:네트워크|처리량)|메인넷\s*성능', summary)):
                return '개인 서버 실측을 네트워크 수치로 확대하거나 발언자·단위 누락'
        elif not _same_subject(COMPANIES, title, summary) or not has(FEATURE, summary):
            return '신규 기능 제공 주체·대상 누락'
        if has(PREDICTION, title) and not has(PREDICTION, summary):
            return '예측시장 서비스명 누락'
        if has(reports.SALES + r'|투자\s*권유|베팅\s*방법|매수\s*기회|수익\s*보장', summary):
            return '제품 기사에 매매·베팅 권유 포함'
    if kind == MONEY:
        if not _all(summary, BANK, DIGITAL) or not _same_subject(BANKS, title, summary):
            return '발표 은행·결제 계획 누락'
        if has(PILOT + r'|기반|준비|계획', title) and has(r'상용화\s*완료|전면\s*(도입|시행|가동|개시)', summary):
            return '실증 단계를 전면 도입으로 확대'
    if kind == STATUTE:
        step = _step(title) or 'pass'  # Indirect penalty headlines require an actual vote in the article.
        if not has(STEPS[step], summary) or not _same_subject(CHAMBERS, title, summary):
            return '법안 진행 단계 누락 또는 변경'
        if step in ('pass', 'filed') and has(r'이미\s*시행|발효됐|서명했|시행됨|시행에\s*들어', summary):
            return '입법 단계를 시행으로 확대'
    if kind == FINDINGS and (not _same_subject(EXCHANGES, title, summary)
                             or not _all(summary, VENUE, SAYS + r'|발표|확인|조사\s*결과|보고서')):
        return '사고 조사 결과의 발표 주체 누락'
    return ''


def announcement(title, summary=''):
    """Only resolve distinct, same-stage subject matches locally. Ambiguity goes to event review."""
    text = title + ' ' + summary
    if has(r'정정|추가\s*(?:조사|공개)|연기|번복|재개|철회|폐지|변경|취소|'
           r'\b(?:corrects?|revers\w*|delayed|new findings|resumes?|withdraws?|amended)\b', title):
        return None
    if _all(title, BANKS['한국은행'], DEPOSIT) and has(
            r'프로젝트\s*한강|project\s*hangang|지급\s*결제|실거래|시범|상용화\s*기반|pilot', text):
        if not has(PILOT_START, title):
            return MONEY, 'bok-deposit-plan'
    if _all(title, EXCHANGES['바이낸스'], ACCOUNT, r'영구\s*정지|permanent\w* (?:ban\w*|suspen\w*)') and '허이' in _names(text):
        return EXEC, 'binance-account-explanation'
    if _all(title, EXCHANGES['코인베이스'], PREDICTION, r'에이전트|\bagents?\b') and _launch(title):
        return SERVICE, 'coinbase-agents-market'
    if _all(title, r'러시아|\bRussia\w*', MINING, PENALTY, r'미등록|무등록|무허가|불법|\b(?:illegal|unregistered|unlicensed)'):
        stage = _step(title) or _step(summary)
        if stage == 'pass' and len(chambers := _labels(CHAMBERS, text)) == 1:
            return STATUTE, 'ru-mining', next(iter(chambers)), stage
    if _all(title, INCIDENT, RESULT) and has(r'(?<![a-z])AI(?![a-z])|인공지능|artificial intelligence', text):
        names = _labels(EXCHANGES, title)
        if len(names) == 1 and has(r'수개월|몇\s*달|months', text) and has(r'몇\s*분|수분|분\s*만에|minutes', text):
            return FINDINGS, next(iter(names)), 'ai-duration'
    return None
