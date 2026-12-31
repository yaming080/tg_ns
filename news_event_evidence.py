"""A second pass for unclassified actions. Never grants publication on a headline.

The same event vocabulary is used for the feed, an attributed passage of the
article, and the Korean caption. Source/portfolio vetoes, the independent model
checks, channel history and the image review still apply.
"""
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from functools import lru_cache
import re
import unicodedata

from news_dec26_scope import _all
from news_material_events import Rule, COUNTRIES, NETWORK, DATE
from news_public_actions import BANK_NAMES, EXCHANGES
from news_resume import publication_time

ENABLED_AT = datetime(2026, 12, 31, 19, 27, tzinfo=timezone.utc)



def fresh_image_intake(story):
    """An older image hold is not a reason to release a backlog."""
    feed = publication_time(story)
    stamp = story.get('page_published_at')
    page = publication_time({'pub':stamp}) if stamp else feed
    return bool(feed and page and min(feed, page) > ENABLED_AT)


LICENSE = '디지털자산 금융업 인허가'
RECOVERY = '당국의 디지털자산 압류·환수'
INQUIRY = '의회·감독기관의 자료 요구'
LAW = '금융 법령 의결·시행'
HOUSEHOLD = '정부의 가계 세제 변경'
FUNDING = '정책금융 재원 조성'
RATE = '공식 주택대출 금리 발표'
INCIDENT = '금융·공공 서비스 보안 공시'
ALERT = '기기 보안 위협 관측·대응'
TOOL = '주요 네트워크 보안 도구 배포'
TRANSITION = '정부의 보안 전환 조치·권고'

DIGITAL = r'암호화폐|가상\s*(?:자산|화폐)|디지털\s*자산|블록체인|스테이블코인|\b(?:crypto\w*|virtual assets?|digital (?:currency|assets?)|stablecoins?|blockchain)\b'
BANK = r'은행|금융기관|금융사|뱅킹|(?:\b\w+ )?banks?\b|banking|financial institution'
AUTH = (r'정부|당국|국회|의회|상원|하원|금융위|금감원|재무부|법무부|위원회|국무회의|전인대|'
        r'백악관|감독청|경찰|검찰|법원|중부사령부|규제기관|공소장|수사기관|'
        r'\b(?:government|authorities|regulators?|sen(?:ator)?|judge|lawmakers?|treasury|police|parliament|'
        r'congress|justice department|white house|centcom|committee|FBI|DOJ|SEC|CFTC)\b')
VENUE = r'거래소|수탁사|결제업체|거래 플랫폼|exchanges?\b|custodian|payment processor'
MARKET = r'예측\s*시장|폴리마켓|칼시|prediction markets?|polymarket|kalshi'
SERVICE = '|'.join((DIGITAL, BANK, VENUE, r'지갑|결제망|신분증|전자정부|여권|운전면허|공공서비스|wallet|payment network|passport|identity (?:card|document)|government portal'))
LICENSE_WORD = r'라이선스|인허가|본인가|(?:영업|사업|은행업|수탁|금융|정식|예비|조건부)\s*(?:인가|허가|승인)|\b(?:licen[cs]e|charter|authori[sz]ation|regulatory approval)\b'
GRANT = r'확보|취득|획득|발급|발효|받[았아음]|부여|허가했|내줬|승인했|\b(?:grants?|granted|secures?|secured|receives?|received|obtains?|obtained|awards?|awarded|approves?|approved|wins?|won)\b'
ASSET_ACTION = r'압류|압수|환수|몰수|회수|범죄수익\s*반환|seiz|confiscat|forfeit|recover(?:ed|s|y)'
REQUEST = r'서한|자료.{0,10}(?:요구|요청|제출)|해명\s*요구|질의|demand(?:s|ed|ing)?|press(?:es|ed)?\b|asks?|subpoena|sent a letter|request(?:s|ed)?'
DECISION = r'통과|의결|가결|채택|제정|서명|공포|시행|발효|\b(?:pass|adopt|sign|enact|approv)\w*|(?:enter|come)\w* into force|(?:take|takes|took) effect'
LAW_WORD = (r'(?:금융|은행(?:업)?|은행업감독관리|증권|예금자보호|자본시장|조세|지방세(?:기본|특례제한)?|소득세|외국환거래|전자금융거래|여신전문금융업|지급결제|자금세탁방지)'
            r'\s*(?:기본)?법(?:률|안)?|(?:banking|financial|bank|securities|tax|payments?) (?:law|legislation|act|bill)\b')
TAX = r'세액공제|소득공제|근로장려금|자녀장려금|과세표준|tax (?:credit|deduction|bracket)s?'
CHANGE = r'상한|한도|상향|하향|폐지|신설|완화|확대|축소|조정|개정|인상|인하|신규|raises?|raised|increase|expand|cuts?|reduc|extend|limit'
FUND = r'산은|기은|은행|금융지주|금융기관|서민금융|banks?|lenders?'
NEED = r'취약계층|금융취약|서민금융|취약차주|저신용|정책대출|포용금융|긴급 생계|low.income|vulnerable borrowers?'
PLEDGE = r'기부|출연|기금 조성|재원 조성|공동 출자|pledge|contribut|donat'
MORTGAGE = r'주택담보대출|주담대|모기지|mortgage'
PERCENT = r'\d+(?:\.\d+)?\s*%'
RATE_SOURCE = r'프레디맥|한국은행|은행연합회|중앙은행|연방주택금융청|Freddie Mac|Bank of Korea|central bank|mortgage bankers association|FHFA'
BREACH = r'비정상.{0,8}이체|부정\s*이체|이상\s*거래|침해|해킹|해커|보안\s*사고|금융\s*사고|사이버\s*공격|유출|hack|breach|unauthori[sz]ed|cyber.?attack|security incident|irregular transfer'
RESPONSE = (r'공시|신고|중단|차단|조사|보고|공지|통보|확인|알렸|밝혔|사과|접근|노출|영향|복구|'
            r'filings?|disclos|confirm|notifi|suspend|shut|report|investigat|expos|compromis|restore')
DEVICE = r'아이폰|안드로이드|모바일\s*운영체제|\b(?:iphones?|iOS|android)\b'
OBSERVED = r'발견|포착|관측|유포|탐지|악용|배포|테스트|확인|경고|보안\s*패치|detected|observed|testing|test\b|in the wild|actively exploited|warned|patch(?:es|ed)?'
RISK = r'공격|취약점|악성코드|감염|보안\s*위협|attack|vulnerabilit|malware|exploit'
QUANTUM = r'양자\s*내성|양자\s*보안|post[ -]?quantum|quantum[ -]?(?:safe|resistant)|\bPQC\b'
TOOLS = r'검증인|검증자|키\s*생성|노드|도구|보안\s*패치|검증\s*키|validators?|keygen|node operators?|tool|security patch'
RELEASE = r'발표|배포|공개|출시|도입|release[ds]?|publish(?:es|ed)?|launch(?:es|ed)?|unveil(?:s|ed)?|roll(?:s|ed)? out'
ADVICE = r'권고|촉구|지침|전환|이전|권장|강조|recommend|advis|shift|transition|guidance|urges?'
MONEY = r'\d[\d,.\s]*(?:조|억|만|원|달러|million|billion|trillion)|\$\s*\d'
REPORT = r'공시|공개|발표|성명|보고|서한|통지|당국|밝혔|전했|따르면|의결|체결|가결|결정|확인|said|says|announc|statement|report|accord|disclos|confirmed|filing|letter|release|told|interview'
CHAIN = '|'.join(NETWORK.values())
EXCHANGE = '|'.join(EXCHANGES.values())
DOMAIN = '|'.join((DIGITAL, VENUE, EXCHANGE))
# Each rule has separate requirements for a lead, a claim in one sentence,
# its immediate context, and the text readers will see.
RULES = {
    LICENSE: Rule((DOMAIN, LICENSE_WORD, GRANT), (LICENSE_WORD, GRANT), (DOMAIN, REPORT + '|' + AUTH + '|' + DATE),
                  (LICENSE_WORD, GRANT + '|인가|허가|승인'), ('암호화폐','거래소','디지털자산','금융서비스','수탁','라이선스','인가'),
                  '어느 회사가 어느 관할에서 어떤 업무를 허가받았는지 명시한다. 예비·조건부·정식 인가와 영업 개시는 구분한다.'),
    RECOVERY: Rule((DIGITAL, ASSET_ACTION, MONEY), (DIGITAL, ASSET_ACTION), (AUTH, MONEY),
                   (DIGITAL, ASSET_ACTION, MONEY), ('가상자산','암호화폐','압류','몰수','환수','법무부','중앙은행','피해자','자금세탁'),
                   '집행 주체와 금액·집계 기간을 보존한다. 신규 압류, 누계, 동결, 실제 피해자 환급 여부를 구별한다.'),
    INQUIRY: Rule((AUTH, DOMAIN+'|'+MARKET, REQUEST), (REQUEST, DOMAIN+'|'+MARKET), (AUTH, REPORT, r'거래|기록|법규|베팅|자료|질의|조사|bets?|trad|records?|investigat|documents?'),
                  (AUTH, REQUEST, MARKET+'|'+DOMAIN), ('상원의원','의회','예측시장','폴리마켓','자료제출','거래소','조사','금융당국','서한'),
                  '누가 누구에게 어떤 자료를 요구했는지 명시한다. 의심 정황을 위법 확정으로, 서한을 새 법안이나 제재로 쓰지 않는다.'),
    LAW: Rule((LAW_WORD, DECISION), (LAW_WORD, DECISION), (AUTH, REPORT + '|' + DATE),
              (LAW_WORD, DECISION), ('금융법','은행법','국회','정부','국무회의','지방세법','소득세법','투자자','금융소비자','중앙은행','금융감독','증권법'),
              '의결 주체와 법명, 바뀐 규정 또는 시행일을 적는다. 처리된 안건과 미처리 안건을 구분한다.'),
    HOUSEHOLD: Rule((TAX, CHANGE, MONEY+'|'+PERCENT), (TAX, CHANGE), (AUTH+'|국세청|세제|재정경제부', MONEY+'|'+PERCENT),
                    (TAX, CHANGE, MONEY+'|'+PERCENT), ('세액공제','소득공제','근로장려금','자녀장려금','월세','소득세','과세표준','국세청'),
                    '적용 시점과 대상을 적고, 공제 계산 대상 한도와 실제 공제액·환급액을 구분한다. 절세 조언은 제외한다.'),
    FUNDING: Rule((FUND, NEED, PLEDGE, MONEY), (FUND, PLEDGE), (NEED, MONEY, r'협약|체결|출연했|기부했|agreement|signed|donated'),
                  (FUND, PLEDGE, MONEY), ('은행','금융취약계층','서민금융진흥원','기부','금융지원','취약차주','산업은행','기업은행','정책대출','포용금융'),
                  '은행·기관이 실제 체결한 정책금융 재원 협약과 금액만 다룬다. 기존 상품 조건이나 홍보 문구를 반복하지 않는다.'),
    RATE: Rule((MORTGAGE, r'금리|rate', PERCENT, r'\d+\s*(?:년|[- ]year)|평균|average'), (MORTGAGE, PERCENT), (RATE_SOURCE, r'평균|기록|발표|집계|average|survey|reported'),
               (MORTGAGE, PERCENT), ('모기지','주택담보대출','금리','프레디맥','한국은행','주택대출','은행연합회'),
               '공식 실측치와 발표 기관, 고정·변동, 만기, 비교 기준을 적는다. 기준금리와 혼동하거나 주가·코인 전망을 덧붙이지 않는다.'),
    INCIDENT: Rule((BREACH, RESPONSE + '|'+SERVICE), (BREACH, RESPONSE + '|'+SERVICE), (SERVICE, REPORT + '|'+AUTH, RESPONSE),
                   (BREACH, RESPONSE + '|'+SERVICE), ('금융사고','보안사고','해킹','사이버공격','자금이체','개인정보','거래소','금융기관','고객정보','신분증','클라우드','보안'),
                   '당사자·기관이 확인한 사고와 대응만 보도한다. 비정상 거래액은 손실액과 다르다. 미확정 유출·피해는 조사 중으로 남긴다.'),
    ALERT: Rule((DEVICE, RISK, OBSERVED), (DEVICE, RISK, OBSERVED), (r'보안업체|연구원|연구진|당국|애플|구글|researchers?|security firm|Apple|Google', REPORT+'|경고|warned'),
                (DEVICE, RISK, OBSERVED), ('아이폰','안드로이드','애플','구글','보안','취약점','보안패치','악성코드','사이버공격'),
                '실제로 관측된 새 위험과 발표 기관만 쓴다. 잠재적 위험 규모를 확정된 피해로 쓰지 않는다. 공격 절차와 도구 링크는 제외한다.'),
    TOOL: Rule((CHAIN, QUANTUM+'|보안 패치|security patch', TOOLS, RELEASE), (TOOLS, RELEASE), (CHAIN, QUANTUM+'|보안 패치|security patch'),
               (CHAIN, TOOLS, RELEASE), ('양자내성암호','보안','검증인','노드','테스트넷','키생성','보안패치','개발자'),
               '허용된 네트워크 검증인·노드용 방어 도구의 배포 사실만 적는다. 시험망·초기판과 운영망 적용을 구분한다. 운영사 토큰은 제외한다.'),
    TRANSITION: Rule((AUTH, QUANTUM, ADVICE+'|지지|backing'), (QUANTUM, ADVICE), (AUTH, REPORT, r'비용|기업|전환|시한|기한|의무|기관|cost|corporat|transition|deadline|agenc'),
                     (AUTH, QUANTUM, ADVICE), ('백악관','정부','양자내성암호','사이버보안','정보보호','기업','암호기술','보안비용'),
                     '공식 발언자와 새 권고·비용 부담 등 추가 내용만 명시한다. 기존 지침 재보도와 근거 없는 새 의무·기한은 제외한다.'),
}
NOTES = {kind: rule.note for kind, rule in RULES.items()}
TOPICS = {kind: rule.tags for kind, rule in RULES.items()}

# Normalise spacing and accepted variants for recognition only. The existing
# source fingerprint, history keys and published names use the original text.
def _clean(text):
    text = unicodedata.normalize('NFKC', text or '').replace('#', '')
    text = re.sub(r'라이\s*[선센]\s*스', '라이선스', text)
    text = re.sub(r'(?<=\d),(?=\d{3}(?:\D|$))', '', text)
    return re.sub(r'\s+', ' ', text).strip()


_NOISE = re.compile(
    r'[?？]|설마|미확인|루머|어디로|가능할까|논평|사설|전망|예측(?!\s*시장)|투자전략|시세|종목|목표가|급등|폭락|'
    r'차트|상장|이벤트|협찬|리워드|경품|에어드롭|증정|마케팅|광고|수익률|모음|재조명|낚시|재탕|단순\s*집계|'
    r'\b(?:whale|rumou?r\w*|unverified|presale|promo\w*|airdrop|sponsored|rewards?|listing|outlook|'
    r'price|forecast\w*|prediction(?! markets?)|surge[sd]?|roundup|giveaway|recap|flashback|opinion)\b', re.I)
_NEGATED = re.compile(
    r'사실무근|오보|부인(?:했|한|하며)|취소(?:했|된)|철회(?:했|한)|하지\s*않|되지\s*않|받지\s*못|'
    r'거절|불허|가짜뉴스|추측|루머|허위\s*주장|무산(?:됐|된)|보류(?:됐|된)|받지\s*않|못했|검토\s*중|가능할\s*것|사실이\s*아니|'
    r'\b(?:did not|has not|have not|failed to|never|rumou?r|unconfirmed|denied|denies|rejected|hoax|falsely)\b', re.I)
_PRELIMINARY = r'예비|조건부|원칙적|잠정|conditional|preliminary|provisional|in.principle'
_FULL = r'정식|최종|본인가|\b(?:full|final)\b'
_PENDING = (r'신청|준비|희망|추진|계획|기대|전망|예정|(?:인가|허가|승인).{0,10}(?:가능성|목표|유력)|'
            r'\b(?:application|appl(?:y|ies|ied)|seek\w*|await\w*|plans?|hopes?|intends?|expected|may|could)\b')
_RISK = r'가능성|조사\s*중|여부|우려|잠재|의심|미확정|확인되지|아직|수\s*있|미정'
_TEST = r'시험망|테스트넷|시험판|초기(?:판| 버전)|알파|베타|개발망|testnet|devnet|alpha|beta|early version'
_COUNTRIES = dict(COUNTRIES, bt=r'부탄|\bBhutan\b', cu=r'쿠바|\bCuba\b',
                  ir=r'(?<![가-힣])이란(?=[\s,·은이의과에을도서측]|$)|\bIran(?:ian)?\b',
                  id=r'인니|인도네시아|\bIndonesia\b', us=r'미국|(?<!\w)美(?![가-힣])|\b(?:(?-i:US)|U\.S|United States|American)\b')
_PLATFORMS = {**EXCHANGES, 'polymarket': r'폴리\s*마켓|Polymarket', 'kalshi': r'칼시|Kalshi'}
_BANKS = {kr: re.escape(kr) + '|' + re.escape(en) for kr, en in BANK_NAMES}
_BANKS.update({'KDB': r'산업은행|산은|\bKDB\b', 'IBK': r'기업은행|기은|\bIBK\b'})
_GENERIC = re.compile(
    r'^(?:the|sen|new|bank|crypto|cryptoexchange|government|exchange|financial|regulator|major|'
    r'오늘|올해|정부|당국|거래소|은행|기업|기관|금융사|해킹|보안|가상자산|암호화폐|글로벌|단독|긴급|속보)$', re.I)


def _matches(patterns, text):
    return frozenset(k for k, p in patterns.items() if re.search(p, text, re.I))


def _named_subject(title):
    # A previously unseen company need not be added to an allowlist. Require
    # its name to recur in the actual news, along with its financial role.
    lead = re.sub(r'^\[[^]]+\]\s*', '', title)
    lead = re.sub(r'^(?:가상자산|암호화폐|디지털자산|crypto)\s*(?:거래소|exchange)\s+', '', lead, flags=re.I)
    m = re.match(r"([A-Za-z][A-Za-z0-9.-]{2,30}|[가-힣A-Z]{2,20})(?=,|의 |['’]s | (?:hack|breach|confirms?|reports?|secures?|wins?|granted|gets?|suffers?|discloses?)\b)", lead, re.I)
    return m[1].casefold() if m and not _GENERIC.match(m[1]) else ''


@lru_cache(maxsize=4096)
def scope(title):
    if not title:
        return ''
    text = _clean(title)
    if _NOISE.search(text) or _NEGATED.search(text):
        return ''
    for kind, rule in RULES.items():
        if not _all(text, *rule.title):
            continue
        if kind == LICENSE and re.search(_PENDING, text, re.I):
            continue
        if kind == INCIDENT:
            if re.search(r'순유출|유출액|유출입|거래소\s*유출|자금\s*이동|손실액\s*(?:증가|감소)|\b(?:inflows?|outflows?)\b', text, re.I):
                continue
            if not _all(text, SERVICE+'|'+EXCHANGE+r'|고객\s*(?:정보|자금|데이터)|customer (?:data|funds)'):
                continue
            if not (_named_subject(text) or _matches(_PLATFORMS, text) or _matches(_BANKS, text)
                    or _matches(_COUNTRIES, text)):
                continue
            if re.search(r'누적|집계|분기|총피해|최다|통계|연간|\bhacks\b|year in|record|losses|aggregate|spread across', text, re.I):
                continue
        if kind == LAW and (not _all(text, AUTH+'|'+DATE+'|'+r'정부|국가') and not _matches(_COUNTRIES, text)):
            continue
        if kind == TOOL and len(_matches(NETWORK, text)) != 1:
            continue
        if kind not in (ALERT, INCIDENT) and re.search(r'예상|가능성|무산될|미정|통과\s*(?:촉구|요구)|\b(?:could|might|awaits?|likely|expected|potential)\b', text, re.I):
            continue
        return kind
    return ''


def _figures(text):
    text = _clean(text)
    # Preserve units. In particular 4억 7500만 and $475 million are equivalent,
    # and neither is equivalent to a won amount or a percentage point.
    values = set()
    for m in re.finditer(r'(?<![\d.])(\d+(?:\.\d+)?)\s*(?:억\s*(\d+)\s*만|(조|억|만|천))?\s*(달러|원|%p|%포인트|%)', text):
        try:
            n = Decimal(m[1])
        except InvalidOperation:
            continue
        if m[2]:
            n = n * 100000000 + Decimal(m[2]) * 10000
        else:
            n *= {'조':10**12, '억':10**8, '만':10**4, '천':1000}.get(m[3], 1)
        unit = {'달러':'USD', '%포인트':'%p'}.get(m[4], m[4])
        values.add((unit, n))
    for m in re.finditer(r'(?:(?:US)?\$\s*|USD\s+)(\d+(?:\.\d+)?)\s*(million|billion|trillion|[mbt]\b)?', text, re.I):
        values.add(('USD', Decimal(m[1])*{'m':10**6, 'b':10**9, 't':10**12}.get((m[2] or '')[:1].lower(), 1)))
    return values


def _main_figures(kind, text):
    if kind == FUNDING and _matches(_BANKS, text) and not re.search(r'[$€¥]|달러|엔화|위안|유로|외화|USD', text, re.I):
        # Korean headlines often omit 원 before 기부/출연. Restrict the
        # shorthand to the named domestic banks, never convert foreign sums.
        text = re.sub(r'(?<=\d)억(?=\s*(?:규모|전액|공동|기부|출연|지원|$))', '억원', text)
    values = _figures(text)
    if kind == RATE:
        return {pair for pair in values if pair[0] == '%'}
    return values


def _same_subject(kind, title, line, passage):
    if kind in (LICENSE, INCIDENT, FUNDING):
        banks = _matches(_BANKS, title)
        if banks and not banks.issubset(_matches(_BANKS, passage)):
            return False
    if kind in (LICENSE, INCIDENT, INQUIRY):
        names = _matches(_PLATFORMS, title)
        if names and not names.issubset(_matches(_PLATFORMS, line)):
            return False
        if not names and kind in (LICENSE, INCIDENT):
            subject = _named_subject(title)
            if subject and not _matches(_COUNTRIES, subject) and subject not in line.casefold():
                return False
            if not (subject or banks or _matches(_COUNTRIES, title)):
                return False
    if kind == TOOL and _matches(NETWORK, title) != _matches(NETWORK, passage):
        return False
    if kind in (LICENSE, LAW, RECOVERY, INCIDENT, RATE, INQUIRY):
        countries = _matches(_COUNTRIES, title)
        if kind == INQUIRY and len(countries) > 1:
            # The target country can be named where the sender is identified
            # by personal name and office instead of a country.
            if not countries.intersection(_matches(_COUNTRIES, passage)):
                return False
        elif countries and not countries.issubset(_matches(_COUNTRIES, passage)):
            return False
    if kind in (LAW, HOUSEHOLD):
        target = LAW_WORD if kind == LAW else TAX
        if not set(re.findall(target, title.casefold(), re.I)) & set(re.findall(target, passage.casefold(), re.I)):
            return False
    return True


def _provisional(text):
    return bool(re.search(_PRELIMINARY, text, re.I) and not re.search(_FULL, text, re.I))


def proof(kind, title, parts):
    rule = RULES[kind]
    title = _clean(title)
    figures = _main_figures(kind, title)
    for sentence, context in parts:
        line = _clean(sentence)
        if _NEGATED.search(line) or line == title or not _all(line, *rule.clause):
            continue
        passage = _clean(context)
        if not _all(passage, *rule.evidence) or not _same_subject(kind, title, line, passage):
            continue
        if kind == LICENSE and (re.search(_PENDING, line, re.I) or _provisional(title) != _provisional(line)):
            continue
        if kind == RATE and re.search(r'전망|예상|광고|우대금리|projected|expects?|forecast', line, re.I):
            continue
        if kind in (HOUSEHOLD, RATE, RECOVERY, FUNDING) and figures and not figures & _main_figures(kind, line):
            continue
        if kind == INCIDENT:
            if not _all(line, SERVICE+'|'+EXCHANGE, BREACH):
                continue
            if figures and not figures & _figures(passage):
                continue
        if kind in (LAW, HOUSEHOLD, FUNDING, RECOVERY, INQUIRY, TOOL, RATE) and re.search(
                r'검토할|할\s*수도|논의\s*중|추진\s*중|계획에\s*불과|통과를\s*촉구|'
                r'\b(?:may|might|could|expected to|hopes to|plans? to|urges? to)\b', line, re.I):
            continue
        return passage
    return ''


def caption_reason(kind, title, body, text, parts):
    support = proof(kind, title, parts)
    text = _clean(text)
    if not support or not _all(text, *RULES[kind].caption):
        return kind + ' 핵심 사실·근거 불일치'
    if kind == LICENSE and (_provisional(title) != _provisional(text) or re.search(_PENDING, text, re.I)):
        return '조건부·예비 인가와 정식 인가 구분 필요'
    if kind == TOOL and (re.search(_TEST, body, re.I) and
                         (not re.search(_TEST, text, re.I) or re.search(r'(?:운영망|메인넷).{0,8}(?:적용|가동|출시)', text))):
        return '시험망 한정 여부 확인 필요'
    if kind in (INCIDENT, ALERT, INQUIRY):
        if re.search(r'(?:유출|피해|손실|내부자\s*거래|감염).{0,6}(?:발생|확정|확인됨|확인됐다|인정)|(?:명이|대가)\s*감염', text):
            if re.search(r'가능성|우려|여부|미확정|의심|아직|possible|potential|question|suspicious|risk|whether', title+' '+support, re.I) and not re.search(_RISK, text):
                return '의심·미확정 범위를 실제 피해로 단정'
    if kind == INCIDENT and _figures(text) - _figures(_clean(body)):
        return '원문의 사고 금액·단위 확인 필요'
    if kind == HOUSEHOLD and re.search(r'(?:지급|현금|돌려받|환급)', text) and not re.search(r'환급|현금|refund', support, re.I):
        if re.search(r'\d\s*(?:만|억)?\s*원(?:을|이|씩)?\s*(?:지급|현금|돌려받|환급)', text):
            return '공제 대상 한도를 현금 지급액으로 단정'
    if kind in (RATE, RECOVERY, FUNDING, HOUSEHOLD):
        shown, reported = _figures(text), _figures(_clean(body))
        central = _main_figures(kind, _clean(title))
        if not shown or not shown.issubset(reported) or (central and not shown & central):
            return '원문 금액·금리·단위 확인 필요'
    return ''


@lru_cache(maxsize=2048)
def announcement(title, summary=''):
    """Conservative 72h keys only. Ambiguity goes to normal event review."""
    text = _clean(title + ' ' + summary.split('🌐', 1)[0])[:1100]
    if _NEGATED.search(text) or re.search(r'정정|번복|추가\s*(?:출연|기부|압류)|재발|corrected|revised|additional|second tranche', text, re.I):
        return None
    if _all(text, PLEDGE, NEED, MONEY):
        banks = _matches(_BANKS, text)
        amounts = [n for u, n in _main_figures(FUNDING, text) if u == '원']
        if len(banks) >= 2 and amounts:
            return FUNDING, banks, max(amounts)
    if _all(text, BREACH, r'이체|transfer', MONEY):
        banks, places = _matches(_BANKS, text), _matches(_COUNTRIES, text)
        amounts = {n for u, n in _figures(text) if u == '원'}
        if len(banks) == 1 and places and len(amounts) == 1 and not re.search(r'손실액\s*확정|피해액\s*확정|배상\s*결정', text):
            return INCIDENT, banks, places, amounts.pop()
    if _all(text, DIGITAL, ASSET_ACTION, MONEY):
        amounts = {n for u, n in _figures(text) if u == 'USD'}
        places = _matches(_COUNTRIES, text)
        if len(places) >= 2 and len(amounts) == 1 and re.search(r'압류|압수|\bseiz', text, re.I):
            if not re.search(r'지급\s*(?:완료|개시)|실제\s*환급|distributed|paid out', text, re.I):
                return RECOVERY, places, amounts.pop()
    if _all(text, MORTGAGE, PERCENT, RATE_SOURCE):
        term = re.search(r'\b(\d{1,2})\s*(?:년|[- ]year)', text, re.I)
        rate = re.search(r'(\d+(?:\.\d+)?)\s*%(?!p|포인트)', text, re.I)
        places = _matches(_COUNTRIES, text)
        if term and rate and len(places) == 1 and not re.search(r'변동형|adjustable|variable|예상|forecast', text, re.I):
            return RATE, places, term[1], Decimal(rate[1]), re.search(RATE_SOURCE, text, re.I)[0].casefold()
    return None
