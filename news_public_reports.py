"""Evidence checks for payment usage, security policies and financial supervision."""
from datetime import datetime, timezone
from decimal import Decimal
from functools import lru_cache
import re

from news_dec26_scope import _all

ENABLED_AT = datetime(2026, 12, 27, 20, 40, 37, tzinfo=timezone.utc)

USAGE = '스테이블코인 결제 실적'
SAFETY = '주요 기술기업의 보안 보호 조치'
REGISTER = '가상자산 공적 등록부의 검증 오류'
AML = '금융당국의 자금세탁방지 검사 결과'
DEBT = '정부 공식 부채 통계'

NOTES = {
    USAGE: '발행 자산과 결제망, 집계 기간과 비교 기준을 명시한다. 결제 건수와 총액은 다른 지표다. '
           '방향이 엇갈리면 둘 다 쓴다. 건수 증가를 사용자 증가나 가맹점 보급으로 해석하지 않는다. 가격과 거래소 수급은 제외한다.',
    SAFETY: '회사가 발표한 보호 조치와 적용 제품을 쓴다. AI 제품과 동명의 거래소를 구분한다. '
            '악용 예방을 실제 해킹이나 자산 유출로 표현하지 않는다. 공격 방법은 쓰지 않는다.',
    REGISTER: '공적 등록부와 조사 주체, 시점, 오류가 난 항목을 정확히 적는다. 백서 링크 오류율은 사업자 위법 비율이 아니다. '
              '조사 결과와 개선 계획을 분리한다.',
    AML: '검사 기관, 대상과 실제 지적 사항을 명시한다. 행정지도·개선 요구와 과태료·영업정지를 구분한다. '
         '관리 미흡만으로 자금세탁이 있었다고 단정하지 않는다.',
    DEBT: '정부 통계의 발표 기관, 국가, 기준일 또는 분기와 실제 부채 잔액을 쓴다. 근접과 돌파를 구분한다. '
          '부채 전망, 사상 최고 표현, 일평균 추산, 시세 해석을 빼고 원자료에 근거한 수치만 남긴다.',
}

AVOID = (r'가격|목표가|급등주|차트|매수|매도|전망|예측|가능성|루머|미확인|협찬|홍보|이벤트|에어드롭|'
         r'\b(?:prices?|targets?|rumou?rs?|predictions?|forecast\w*|projects?|could|might|would|'
         r'expected|estimates?|sponsored|giveaway|airdrop|roundup|presale|chart|buy|sell|rally)\b')
DENIAL = (r'사실무근|부인했|근거\s*없|확인되지\s*않|검토\s*중|(?:시행|도입|발표|확인|요구)하지\s*않|(?:요구|도입|시행)한\s*적\s*없|'
          r"\b(?:denies|denied|never|has not|did not|not yet|unconfirmed|hypothetical|reportedly)\b")
TIME = (r'전주|전년|전월|일간|주간|월간|분기|올해|지난(?:해|주|달)|\d+\s*(?:월|일|년|주|개월)|'
        r'\b(?:daily|week\w*|month\w*|quarter\w*|year\w*|yoy|mom|q[1-4]|last \d+ days?|as of|20\d\d)\b')
STABLE = (r'스테이블\s*코인|리플\s*달러|stablecoins?|'
          r'(?<![a-z0-9])(?:RLUSD|USDC|USDT|PYUSD|EURC|JPYC|USDP|USDG|USDe|JPYSC)(?![a-z0-9])')
PAYMENT = r'결제|정산|송금|\b(?:payments?|remittances?|settlements?)\b'
METRIC = r'건수|총액|건\b|거래량|규모|결제액|[0-9]%|count|volume|value|\d[\d,]*\s+payments?|payments?\s+(?:reached|hit|totaled|exceeded)'
CHANGE = (r'증가|감소|늘어|늘었|줄어|줄었|기록|집계|돌파|넘어|넘었|달성|'
          r'\b(?:more|fewer|hit[s]?|rose|fell|rise[sn]?|jump\w*|climb\w*|record\w*|reached|'
          r'grew|grow\w*|total\w*|process\w*|increas\w*|drop\w*|down|up|falls?|doubled|exceed\w*)\b')
PAY_DATA = r'집계|자료|데이터|기록|처리|보고서|발표|통계|\b(?:record\w*|monitor|data|report\w*|figures|processed|tracker|dashboard|according to)\b'
MAKERS = {
    'Google': r'구글|딥마인드|\b(?:Google|DeepMind)\b',
    'OpenAI': r'오픈AI|오픈에이아이|\bOpenAI\b',
    'Anthropic': r'앤트로픽|앤스로픽|\bAnthropic\b',
    'Apple': r'애플|\bApple\b',
    'Microsoft': r'마이크로소프트|\bMicrosoft\b',
    'Meta': r'메타\b|\bMeta\b',
}
MAKER = '|'.join(MAKERS.values())
PRODUCT = (r'제미나이|제미니|크롬|브라우저|모델|인공지능|아이폰|클로드|윈도우|안드로이드|챗GPT|'
           r'(?<![a-z])(?:Gemini|Android|AI|LLM|ChatGPT|GPT|models?|iOS|iPhone|browser|Chrome|Windows|Claude|Copilot)(?![a-z])')
THREAT = (r'암호\s*(?:화(?!\s*폐)|체계|기술|해독)|양자내성|보안|사이버\s*공격|피싱|계정\s*탈취|'
          r'\b(?:encrypt\w*|cryptograph\w*|post.quantum|security|phishing|cyberattack\w*|account theft)\b')
PROTECT = (r'차단|보호\s*조치|도입|제한|배포|적용|강화|방지|출시|전환|'
           r'\b(?:blocks?|blocked|blocking|introduc\w*|roll\w* out|launch\w*|restrict\w*|safeguards?|adds?|deploy\w*|implements?|enforces?|tightens?)\b')
REGISTER_BODY = r'백서|등록\s*(?:부|명단|시스템|목록)|\b(?:white[ -]?papers?|registers?|registr(?:y|ies))\b'
EU = r'미카|유럽증권시장감독청|(?:\bMiCA|\bESMA)(?![a-z])'
REGULATED = EU + r'|가상자산\s*사업자|가상자산\s*등록|crypto.{0,20}(?:licen[cs]|registr|register)|\bVASP[s]?\b'
ERROR = r'오류|누락|중복\s*등록|확인\s*불가|잘못된|작동하지|깨진|열리지|\b(?:errors?|missing|broken|faulty|cracks|incorrect|duplicate|omitted|wrong)\b'
SUPERVISOR = (r'금감원|금융감독원|금융당국|금융정보분석원|금융위|감독당국|'
              r'\b(?:FSS|FIU|KoFIU|FinCEN|FCA|regulators?|financial watchdog)\b')
LAUNDERING = r'자금\s*세탁\s*방지|(?<![a-z])AML(?![a-z])|\banti.money.laundering\b'
FINANCE = r'송금|은행|가상자산|거래소|결제|카드사|증권사|금융기관|\b(?:remittances?|money transfer|banks?|exchanges?|payment\w*|crypto|broker\w*)\b'
INSPECT = r'검사|점검|감사|\b(?:inspect\w*|review\w*|audit\w*|examination\w*)\b'
RESULT = r'검사\s*결과|개선|보완|요구|지적|미흡|통보|시정|제재|과태료|영업정지|\b(?:results?|findings?|ordered|orders|deficiencies|fines?|sanction\w*|requires?)\b'
REGIONS = {
    'US': r'미국|미\s*(?:재무부|연방|국가부채)|美(?=[,·\s])|\b(?:(?-i:U\.?S)|United States|American)\b',
    'KR': r'한국|우리나라|기획재정부|재정경제부|\b(?:South Korea|Korea)\b',
    'FR': r'프랑스|\b(?:France|French)\b',
    'JP': r'일본|\b(?:Japan|Japanese)\b',
    'UK': r'영국|\b(?:UK|Britain|British)\b',
    'DE': r'독일|\bGerman[y]?\b',
    'CN': r'중국|\bChin(?:a|ese)\b',
    'EU': r'유로존|유럽연합|\b(?:EU|Eurozone|Euro Area)\b',
}
GOV_DEBT = r'(?:연방\s*정부|연방|정부|국가|공공|국가\s*총)\s*(?:총\s*)?(?:부채|채무)|\b(?:national|government|public|federal|sovereign)\s+debt\b'
BALANCE = r'\d[\d.,]*\s*(?:조|억|trillion|billion|[tb]\b)'
OFFICIAL = r'재무부|기획재정부|재정경제부|통계청|유로스타트|중앙은행|정부\s*(?:발표|집계)|\b(?:treasury|finance ministry|statisti\w* (?:agency|office)|Eurostat|INSEE|ONS|central bank)\b'
LEVEL = r'근접|육박|기록|도달|돌파|넘어|집계|증가|감소|기준|잔액|\b(?:as of|nears?|inches?|approaches|hits?|reached|stood|rose|fell|totals?|climbs?|surpassed|exceeds?|record)\b'


def _keys(text, names):
    return {key for key, pattern in names.items() if re.search(pattern, text, re.I)}


@lru_cache(maxsize=2048)
def scope(title):
    if not title or re.search(AVOID, title, re.I) or re.search(DENIAL, title, re.I):
        return ''
    if _all(title, STABLE, PAYMENT, METRIC + '|' + CHANGE):
        if not re.search(r'거래소|매매|수수료|거래쌍|자금\s*유출|거래대금|거래량\s*순위|\b(?:exchange|inflows?|outflows?|trading|fees?|whale|DEX)\b', title, re.I):
            return USAGE
    if (_all(title, MAKER, PRODUCT, THREAT, PROTECT)
            and not re.search(r'도입\s*예정|검토|추진|예고|촉구|\b(?:plans?|should|consider\w*)\b', title, re.I)):
        return SAFETY
    if _all(title, REGULATED, REGISTER_BODY, ERROR):
        return REGISTER
    if (_all(title, LAUNDERING, INSPECT, RESULT, FINANCE + '|' + SUPERVISOR)
            and not re.search(r'예정|계획|검토|추진|예고|\b(?:plans?|will|consider\w*)\b', title, re.I)):
        return AML
    if (_keys(title, REGIONS) and _all(title, GOV_DEBT, BALANCE, LEVEL)
            and not re.search(r'기업|가계|한도|전망|경고|위기|시황|국채금리|비트코인|crypto|bitcoin|forecast|ceiling|yields?|crisis', title, re.I)):
        return DEBT
    return ''

COINS = {
    'RLUSD': r'리플\s*달러|(?<![a-z])RLUSD(?![a-z])',
    'USDT': r'테더|(?<![a-z])USDT(?![a-z])',
    'USDC': r'(?<![a-z])USDC(?![a-z])',
    **{s: rf'(?<![a-z]){s}(?![a-z])' for s in ('PYUSD','EURC','JPYC','USDP','USDG','USDe','JPYSC')},
}
PRODUCTS = {'Gemini': r'제미나이|제미니|\bGemini\b', 'ChatGPT': r'챗GPT|ChatGPT', 'Claude': r'클로드|\bClaude\b',
            'Chrome': r'크롬|\bChrome\b', 'Android': r'안드로이드|\bAndroid\b', 'iOS': r'아이폰|\biOS\b|\biPhone\b'}
PENALTY = r'과태료|벌금|영업\s*정지|인가\s*취소|형사\s*처벌|\b(?:fined|penalt(?:y|ies)|sanctioned)\b'
NO_PENALTY = r'(?:과태료|벌금|제재).{0,22}(?:없|않|면제)|\b(?:no|without)\s+(?:fines?|penalties|sanctions?)\b'
PCT = re.compile(r'(?<![\d.])(\d{1,5}(?:\.\d+)?)\s*%')
UP = r'증가|늘어|늘었|급증|상승|커졌|\b(?:up|grew|rose|jump\w*|climb\w*|higher|more|increas\w*)\b'
DOWN = r'감소|줄어|줄었|급감|하락|낮아|\b(?:down|fell|lower|drop\w*|declin\w*|decreas\w*)\b'
COUNT = r'건수|건이|건으로|건을|number of payments|payment counts?|payments? (?=grew|rose|fell|jumped)'
VALUE = r'금액|총액|결제액|송금액|결제\s*규모|이체액|amount sent|value sent|total value|payment volume'


def _same(title, text, names):
    subjects = _keys(title, names)
    return not subjects or bool(subjects & _keys(text, names))


def _windows(body):
    # Do not join an unrelated sidebar or closing disclaimer to a headline.
    lines = re.split(r'(?<=[.!?])\s+|\n+', re.sub(r'\bU\.([KS])\.', r'U\1', body[:6500]))
    for i, line in enumerate(lines):
        if not line or re.search(DENIAL, line, re.I):
            continue
        yield line[:480]
        if i+1 < len(lines) and not re.search(DENIAL, lines[i+1], re.I):
            yield (line+' '+lines[i+1])[:480]


def evidence_reason(kind, title, body):
    missing = f'{kind} 원문 근거 또는 발표 주체 불일치'
    if kind == USAGE:
        for part in _windows(body):
            if (_same(title, part, COINS) and _all(part, STABLE, PAYMENT, TIME, METRIC, PAY_DATA,
                    r'\d[\d,.]*\s*(?:%|건|만|억|조|달러|payments?|transactions?|million|billion|RLUSD|USDC|USDT)')
                    and not re.search(r'전망|예측|예상|가정|hypothetical|estimate|forecast|projected|would|could', part, re.I)):
                return ''
    elif kind == SAFETY:
        for part in _windows(body):
            if (_same(title, part, MAKERS) and _same(title, part, PRODUCTS)
                    and _all(part, MAKER, PRODUCT, THREAT, PROTECT)
                    and not re.search(r'도입\s*예정|검토\s*중|촉구|요구했|\b(?:should|urges?|might|could)\s+(?:block|introduce|add|launch|adopt|deploy)\b', part, re.I)):
                return ''
    elif kind == REGISTER:
        for part in _windows(body):
            if (_same(title, part, {'EU': EU}) and _all(part, REGULATED, REGISTER_BODY, ERROR)
                    and re.search(r'조사|집계|확인|검토|보도|발표|\d+건|review|track\w*|found|report|analysis|study', body[:1500], re.I)):
                return ''
    elif kind == AML:
        if _all(body[:1600], FINANCE, INSPECT, LAUNDERING):
            for part in _windows(body):
                if _all(part, SUPERVISOR, RESULT, r'확인|개선|보완|지적|요구|통보|시정|과태료|처분|조치|ordered|findings|deficiencies|fined|requires'):
                    return ''
    elif kind == DEBT:
        for part in _windows(body):
            if (_same(title, part, REGIONS) and _all(part, GOV_DEBT, OFFICIAL, TIME, BALANCE, LEVEL)
                    and not re.search(r'전망|예상|예측|가정|예정|\b(?:forecast\w*|expects?|project\w*|may|could|will|might|would|estimates?)\b', part, re.I)):
                return ''
    return missing


def market_check_text(kind, body, text):
    """Only adjust proven source context. Never modify a headline, summary or model input."""
    if not body or not text.endswith(body):
        return text
    if kind == DEBT:
        # A historical proposal followed by a different sentence giving a
        # GDP year should not count as a deferred proposal for that year.
        return text[:-len(body)] + re.sub(r'(?<=[.!?])\s+(?=[A-Z])', '\n', body)
    if kind == USAGE:
        # Some payment reports append a price chart. Keep the full article
        # for all other checks, including source bans and model fact review.
        cut = re.search(r'\b(?:on|from) the [A-Z]{2,8} [^.?!\n]{0,30}\bchart\b', body, re.I)
        if cut and cut.start() >= 400 and _all(body[:cut.start()], STABLE, PAYMENT, TIME, METRIC, PAY_DATA):
            tail = re.sub(r'\b(?:RSI|MACD|EMA|moving average)\b', '', body[cut.start():], flags=re.I)
            return text[:-len(body)] + body[:cut.start()] + tail
    return text


def _directions(text, label):
    directions = set()
    for sentence in re.split(r'[\n;!?]|\.(?=\s|$)|(?:했지만|반면|했으나|했고|했으며)', text):
        match = re.search(label, sentence, re.I)
        if match:
            tail = sentence[match.end():][:85]
            direction = re.search(f'(?P<up>{UP})|(?P<down>{DOWN})', tail, re.I)
            if direction:
                directions.add(direction.lastgroup)
    return directions


def caption_reason(kind, title, body, text):
    if kind not in NOTES:
        return ''
    s = text.replace('#', '')
    if kind == USAGE:
        if re.search(r'시세|차트|저항선|이동평균|지지선|목표가|매매|펀딩비|매수|매도|가격|MACD|RSI', s, re.I):
            return '단순 시황·기술적 분석이 결제 실적에 포함됨'
        if not (_same(title, s, COINS) and _all(s, STABLE, PAYMENT, TIME, r'\d')):
            return '결제 자산·집계 기간·실적 누락'
        if re.search(r'(?:사용자|이용자|신규\s*고객|보급률|가맹점).{0,20}(?:급증|확대|늘|증가|성장)', s):
            return '결제 건수를 사용자 증가로 해석할 수 없음'
        counts, values = _directions(body, COUNT), _directions(body, VALUE)
        for label, original in ((COUNT, counts), (VALUE, values)):
            stated = _directions(s, label)
            if len(original) == 1 and stated and not stated <= original:
                return '원문의 결제 건수·금액 방향과 불일치'
        if counts and values and counts.isdisjoint(values) and not _all(s, COUNT, VALUE):
            return '방향이 다른 결제 건수와 금액은 함께 표기'
    if kind == SAFETY:
        if (not _same(title, s, MAKERS) or not _same(title, s, PRODUCTS)
                or not _all(s, MAKER, PRODUCT, THREAT, PROTECT)
                or re.search(r'거래소|자금\s*탈취|유출\s*발생|해킹\s*성공|해독\s*성공', s)):
            return '보안 조치의 주체·적용 대상 또는 예방 단계 불일치'
    if kind == REGISTER:
        if (not _all(s, REGULATED, REGISTER_BODY, ERROR)
                or (_all(body, r'white[ -]?paper|백서') and not re.search('백서', s))
                or re.search(r'무허가|사기\s*업체|불법\s*사업자|인가\s*취소', s)):
            return '등록 자료 오류와 사업자 위법을 구분할 것'
    if kind == AML:
        if not _all(s, SUPERVISOR, LAUNDERING, RESULT):
            return '검사 기관·실제 지적 사항 누락'
        if ((re.search(NO_PENALTY, body, re.I) or not re.search(PENALTY, body, re.I))
                and re.search(PENALTY, s, re.I) and not re.search(NO_PENALTY, s, re.I)):
            return '행정지도를 처벌로 표현할 수 없음'
        if re.search(r'자금\s*세탁(?:을|이|이\s*실제로)?\s*(?:적발|확인|실행|저질)', s):
            return '검사 지적과 실제 범죄를 구분할 것'
    if kind == DEBT:
        if (not _same(title, s, REGIONS) or not _all(s, OFFICIAL, GOV_DEBT, TIME, BALANCE)
                or re.search(r'역대|사상|신기록|최고치|전망|예상|넘을|경고|위기', s)):
            return '정부 부채 발표 기관·기준 시점·실측치 확인 필요'
        if _all(title, r'근접|육박|nears?|approaches|inches?') and re.search(r'돌파|넘어|초과|넘었', s):
            return '근접한 금액을 돌파로 표현할 수 없음'
    return ''


def announcement(title, summary=''):
    """Only collapse shared facts. New action, period or product goes to full review."""
    title, summary = title.replace('#', ''), summary.replace('#', '')
    text = title + ' ' + summary
    if re.search(r'정정|철회|수정|해결|재개|복구|연기|후속|과태료\s*부과|시정명령|'
                 r'\b(?:fix(?:ed|es)?|resolved|restored|reverses?|corrected|revises?|fined)\b', title, re.I):
        return None
    if _all(text, EU, REGISTER_BODY, ERROR):
        if re.search(r'사업자\s*누락|면허\s*취소|firm.{0,10}missing', title, re.I):
            return None
        if re.search(r'백서|white[ -]?paper|링크|links?|(?:register|registry).{0,16}(?:cracks|faulty)', text, re.I):
            return REGISTER, 'EU', 'disclosure-links'
    if _all(text, LAUNDERING, INSPECT, RESULT, r'소액\s*해외\s*송금|모인|\bMoin\b',
            r'모인|\bMoin\b|업계\s*첫|송금업\s*첫'):
        return AML, 'kr-remittance', 'first-inspection'
    if _all(text, MAKER, THREAT, PROTECT):
        actors, products = _keys(text, MAKERS), _keys(text, PRODUCTS)
        if len(actors) == len(products) == 1 and re.search(r'암호\s*(?:체계|기술|화(?!\s*폐)|해독)|encryption|cryptograph\w*', text, re.I):
            return SAFETY, next(iter(actors)), next(iter(products)), 'encryption'
    if _all(text, STABLE, PAYMENT):
        coins = _keys(text, COINS)
        if len(coins) == 1:
            for line in text.splitlines():
                if _all(line, PAYMENT, COUNT + r'|결제.{0,12}%', r'전주|주간|\bweek\w*\b'):
                    pct = PCT.search(line)
                    directions = _directions(line, COUNT)
                    if pct and len(directions) == 1:
                        return USAGE, next(iter(coins)), 'weekly-count', Decimal(pct[1]), next(iter(directions))
    if _all(text, GOV_DEBT):
        regions = _keys(text, REGIONS)
        near = re.search(r'(?:[$]\s*)?(\d+(?:\.\d+)?)\s*(?:trillion|t\b|조\s*달러)', text, re.I)
        if len(regions) == 1 and near and re.search(r'근접|육박|nears?|approaches|inches?', text, re.I):
            return DEBT, next(iter(regions)), 'near-usd', Decimal(near[1])
    return None
