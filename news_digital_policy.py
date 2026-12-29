"""Ticker-independent intake for specific, source-backed public measures."""
from datetime import datetime, timezone
from functools import lru_cache
import re

ENABLED_AT = datetime(2026, 12, 28, 7, 4, tzinfo=timezone.utc)
POLICY = '국가·금융당국 디지털자산 제도 변경'
NOTES = {
    POLICY: '어느 정부·당국이 누구에게 어떤 제도를 어떻게 바꾸는지 첫 문장에 담는다. '
            '검토·추진·입법·확정·시행을 구별하고 시행일과 적용 대상을 보존한다. '
            '접속 차단 요청·수사 의뢰는 실제 차단·처벌과 구별한다. 국가 정책 자체가 사건이다. 원문에 없는 코인명·수혜 전망은 넣지 않는다.',
}
TRANSITION = ('감독 특례·유예가 있다면 대상과 기간, 시작·종료 조건, 계속 적용되는 감독 의무를 남긴다. '
              '세이프하버 등은 한시적 규제 특례처럼 풀어 쓴다. 금액·단위가 서로 다르면 임의로 고르지 않는다. '
              '핵심 요건을 확인할 수 없으면 보류한다.')

ASSET = re.compile(
    r'디지털\s*자산|가상\s*(?:자산|화폐)|암호\s*(?:화폐|자산)|스테이블\s*코인|토큰\s*증권|'
    r'증권형\s*토큰|예금\s*토큰|중앙은행\s*디지털\s*화폐|디지털\s*(?:리알|위안|유로|루피|엔화|달러)|'
    r'\b(?:crypto(?:currenc(?:y|ies)|assets?)?|(?:digital|virtual|crypto)[ -]assets?|stable[ -]?coins?|'
    r'tokeni[sz]ed securities|security tokens?|digital (?:rial|yuan|euro|rupee|yen|dollar))\b|'
    r'(?<![A-Za-z])(?:CBDCs?|CARF|VASPs?)(?![A-Za-z])', re.I)
DOMESTIC = re.compile(r'한국(?:은행| 정부)?|대한민국|금융위(?:원회)?|금융감독원|금감원|국회|금융정보분석원|기획재정부|재정경제부|한은|DAXA')
AUTHORITY = re.compile(
    r'정부|금융\s*당국|규제\s*당국|금융청|금융정보분석(?:원|센터)|금융위(?:원회)?|금융감독원|금감원|국세청|세무당국|국회|의회|상원|하원|'
    r'내각|중앙은행|한국은행|한은|재무부|재정경제부|법무부|통화청|대통령|집행위원회|경제협력개발기구|'
    r'\b(?:government|authorities|parliament|congress|senate|lawmakers?|central bank|ministry|treasury|'
    r'president|regulators?|European Commission|Financial Services Commission|OECD|FATF|FSC|FSA|SEC|CFTC|IRS|HMRC|ECB|AUSTRAC)\b|(?<![A-Za-z])FIU(?![A-Za-z])', re.I)
# Country-only headlines (e.g. citizenship programmes) still need a public measure.
PLACES = {
    'sv': r'엘살바도르|\bEl Salvador\b', 'kr': r'한국|대한민국|\bSouth Korea(?:n)?\b',
    'jp': r'일본|\bJapan\b', 'cn': r'중국|\bChina\b', 'in': r'인도(?!네시아)|\bIndia\b',
    'eu': r'유럽연합|\b(?:EU|European Union)(?:\b|(?=[의는가를에]))', 'uk': r'영국|\b(?:UK|Britain|United Kingdom)\b',
    'us': r'미국|\b(?:U\.?S\.?|United States)\b', 'ru': r'러시아|\bRussia\b',
    'br': r'브라질|\bBrazil\b', 'ae': r'아랍에미리트|\bUAE\b', 'sg': r'싱가포르|\bSingapore\b',
    'hk': r'홍콩|\bHong Kong\b', 'vn': r'베트남|\bVietnam\b', 'ir': r'이란(?=[\s,은이의]|$)|\bIran\b',
    'kz': r'카자흐스탄|\bKazakhstan\b', 'ua': r'우크라이나|\bUkraine\b',
    'ng': r'나이지리아|\bNigeria\b', 'ie': r'아일랜드|\bIreland\b', 'tr': r'튀르키예|터키|\bTurkey\b',
    'ar': r'아르헨티나|\bArgentina\b', 'pt': r'포르투갈|\bPortugal\b', 'pk': r'파키스탄|\bPakistan\b',
    'fi': r'핀란드|\bFinland\b', 'es': r'스페인|\bSpain\b', 'it': r'이탈리아|\bItaly\b',
    'mx': r'멕시코|\bMexico\b', 'id': r'인도네시아|\bIndonesia\b', 'my': r'말레이시아|\bMalaysia\b',
    'fr': r'프랑스|\bFrance\b', 'de': r'독일|\bGermany\b', 'au': r'호주|\bAustralia\b',
    'ca': r'캐나다|\bCanada\b', 'ch': r'스위스|\bSwitzerland\b', 'th': r'태국|\bThailand\b',
    'az': r'아제르바이잔|\bAzerbaijan(?:i)?\b',
}
PLACE = re.compile('|'.join(f'(?P<{key}>{pat})' for key, pat in PLACES.items()), re.I)
TOPICS = {
    'citizenship': r'시민권|귀화|citizenship|naturalization',
    'residence': r'영주권|체류\s*자격|거주권|투자\s*비자|residency|golden visa',
    'enforcement': r'(?:접속|불법\s*영업)\s*(?:차단|제한)|(?:영업|등록|사업자|인가)(?:을|를)?\s*(?:정지|취소)|'
                   r'(?:block|restrict)\w*\s+(?:access|websites?|sites?)',
    'reporting': r'정보\s*(?:자동\s*)?교환|신고\s*(?:제|의무|기준|대상)|외환\s*신고|세무\s*보고|'
                 r'CARF|reporting|exchange of information|shar\w* (?:\d{4} )?(?:trading|tax) (?:records|data)',
    'tax': r'과세|세금|면세|세율|세제|소득세|부가세|tax(?:es|ation)?\b',
    'listing': r'상장\s*(?:심사|요건|기준|보안\s*검사)|거래\s*지원\s*(?:심사|기준|모범사례)|'
               r'\blisting[ -](?:security )?(?:rules?|standards?|requirements?|reviews?|screening|checks?|assessments?)\b|'
               r'\b(?:checks?|screening|reviews?|assessments?) (?:for|on|of|before|into) (?:new )?'
               r'(?:crypto(?:currency)?|(?:digital|virtual)[ -]asset|token) listings?\b',
    'controls': r'거래\s*(?:제한|허용|금지|감시)|송금\s*(?:제한|허용|금지)|외환|자금세탁|'
                r'결제\s*(?:제도|허용|금지)|동결|법정\s*화폐|법정통화|legal tender|monitoring|surveillance|'
                r'\b(?:ban|restrictions?|limits?|freeze|AML)\b|'
                r'\b(?:prohibit(?:s|ing|ed)?|barring|bans?) (?:crypto(?:currency)? )?payments?\b',
    'framework': r'기본법|법안|법령|법률|제도|입법|시행령|법제화|규정|규제|감독|등록\s*(?:제|의무|요건)|'
                 r'지침|인가|면허|공시|법정\s*협회|산업협회|이용자\s*보호|'
                 r'준비금|의무화|허가제|거래소\s*허가|라이선스|법적\s*지위|시범사업|'
                 r'\b(?:framework|legislation|laws?|bills?|rules?|regulations?|oversight|licen[cs]\w*|'
                 r'mandate|disclosure|guidelines?|reserves?|legal status|pilot)\b',
}
MEASURES = {key: re.compile(pat, re.I) for key, pat in TOPICS.items()}
LISTING_ACTION = re.compile(r'\b(?:incorporat(?:e[sd]?|ing)|add(?:s|ed|ing)?|impos(?:e[sd]?|ing))\b|반영(?:한다|할|하기로|했다)', re.I)
CHANGE = re.compile(
    r'추진|입법예고|공포|확정|서명|등록을?\s*취소|영업을?\s*정지|차단을?\s*(?:요청|결정|명령|시행|완료|조치)|'
    r'검토\s*착수|도입\s*검토|의무를?\s*(?:부과|신설)|신설|(?:대상|체계|제도)에?\s*편입|'
    r'의결|채택|개정|발의|승인|가결|부결|철회|시행|발효|도입|폐지|일몰|미루|미룬|연기|'
    r'(?:보호|감독|관리)\s*방안(?:을)?\s*발표|'
    r'유예|연장|금지|허용|의무화|법제화|적용|종료|중단|시작|강화|완화|시범\s*운영|'
    r'\b(?:ends?|ended|repeal\w*|scraps?|abolish\w*|phase[sd]? out|discontinu\w*|revok\w*|'
    r'block(?:s|ed)?|orders?|introduc\w*|launch\w*|adopts?|adopted|amend\w*|allow\w*|approve[sd]?|bans?|banned|'
    r'delay\w*|postpon\w*|extend\w*|withdraw\w*|reject\w*|enact\w*|propose[sd]?|'
    r'require[sd]?|finali[sz]\w*|take[sn]? effect|tighten\w*|ease[sd]?|begin[sn]?|start\w*)\b', re.I)
TENTATIVE = re.compile(r'추진|계획|예정|검토|제안|발의|입법예고|방침|논의|준비(?!금)|예고|요청|'
                       r'\b(?:plan\w*|propos\w*|seeks?|consider\w*|aims?|intends?|set to|draft|will)\b', re.I)
ENDING = re.compile(r'폐지|종료|중단|중지|폐쇄|일몰|\b(?:ends?|ended|scraps?|repeal\w*|abolish\w*|phase[sd]? out|discontinu\w*)\b', re.I)
UNSUPPORTED = re.compile(
    r'촉구|(?:폐지|도입|완화|강화|추진|유예|시행|허용|개정|철회)해야|전망|가능성|미확인|루머|소문|'
    r'사설|칼럼|주장|예측|급등|급락|승인설|폐지설|도입설|제안해야|도입을\s*요구|관련주|수혜주|가격\s*목표|'
    r'(?:정부|국회|금융위|당국|중앙은행)에(?:게)?\s.{0,60}(?:요청|요구|건의|제언)|'
    r'(?:전문가|협회|단체|업계|관계자).{0,60}(?:요구|건의|제언)|'
    r'사전\s*판매|이벤트|프로모션|출시|민간\s*제안|사실무근|부인|계획이?\s*없|(?:추진|도입|허용)하지\s*않|'
    r'\b(?:rumou?rs?|could|(?-i:may)|might|should|urges?|denies|no plans?|prediction|opinion|presale|'
    r'sponsored|price target|asks?|calls? for|not (?:planning|approved|considering))\b|[?？]', re.I)


REQUEST = re.compile(r'차단을?\s*요청|요청.{0,30}차단|request\w*.{0,55}\bblock|asks? .{0,40}to block', re.I)
PRIVATE = re.compile(r'자체\s*(?:상장|심사|규정|약관)|거래소(?:가|는|,)|운용사|기부|펀드|'
                     r'\b(?:exchange(?! of information)|fund|firm|company|wallet|trader|investors?)\b', re.I)


def _topic(text):
    return next((key for key, pattern in MEASURES.items() if pattern.search(text)), '')


def _action(text, topic):
    return (CHANGE.search(text) or (topic == 'listing' and LISTING_ACTION.search(text))
            or (topic == 'controls' and re.search(
                r'\b(?:prohibit(?:s|ing|ed)?|barring) (?:crypto(?:currency)? )?payments?\b', text, re.I)))


def payment_vote(title, summary=''):
    """Require one jurisdiction, a crypto payment prohibition and a legislative vote."""
    if (not ASSET.search(title) or UNSUPPORTED.search(title)
            or not re.search(r'결제|지급\s*수단|\bpayments?\b', title, re.I)
            or not re.search(r'금지|\b(?:ban\w*|barring|prohibit\w*)\b', title, re.I)
            or re.search(r'초안|공청회|발의|심의|부결|철회|서명|시행|발효|유예|상임위|소위|'
                         r'\b(?:draft|committee|signed|enacted|effective|reject\w*|veto\w*|takes effect)\b', title, re.I)):
        return None
    places = {m.lastgroup for m in PLACE.finditer(title)}
    if len(places) != 1:
        return None
    for part in (title, summary.split('\n', 1)[0][:350]):
        if not re.search(PLACES[next(iter(places))], part, re.I):
            continue
        if re.search(r'국회|의회|본회의|\b(?:parliament|lawmakers|Milli Majlis)\b', part, re.I) and re.search(
                r'통과|의결|가결|\b(?:approv(?:es?|ed)|pass(?:es|ed)|adopt(?:s|ed))\b', part, re.I) and not re.search(
                    r'예정|상임위|전망|부결|않|거부|가능성|\b(?:not|committee|could|may|expected|will|if)\b', part, re.I):
            return 'payments-legislation', next(iter(places)), 'ban', 'parliament-passed'


@lru_cache(maxsize=2048)
def scope(title):
    if not ASSET.search(title) or UNSUPPORTED.search(title):
        return ''
    topic = _topic(title)
    if not topic or not _action(title, topic):
        return ''
    if AUTHORITY.search(title):
        return POLICY
    if topic == 'enforcement' or not PLACE.search(title):
        return ''
    if PRIVATE.search(title) and topic not in ('citizenship', 'residence'):
        return ''
    return POLICY


def domestic(title):
    return bool(DOMESTIC.search(title) and scope(title) and
                all(m.lastgroup == 'kr' for m in PLACE.finditer(title)))


def _passages(body):
    # Bind short follow-ups to an explicit policy lead, never to an unrelated sidebar.
    previous = ''
    for part in re.split(r'(?<=[?!。])\s*|(?<!\b[A-Z])\.\s+|\n+', body):
        if part:
            yield part
            # A reporting deadline can be in the sentence after the tax regime.
            # Require the same jurisdiction and a concrete reporting period.
            place = PLACE.search(previous)
            if (place and ASSET.search(previous) and MEASURES['tax'].search(previous)
                    and re.search(r'보고|수집|신고|reporting|collection', previous, re.I)
                    and re.search(PLACES[place.lastgroup], part, re.I)
                    and re.search(r'(?:정보|거래|자료)\s*(?:수집|보고|신고)\s*(?:기간|기한)|(?:reporting|collection) (?:period|deadline)', part, re.I)
                    and ENDING.search(part) and not re.search(r'다른\s*제도|한편|별개|대신|unrelated|separately', part, re.I)):
                yield previous + ' ' + part
            if (ASSET.search(previous) and (AUTHORITY.search(previous) or PLACE.search(previous))
                    and re.match(r'(?:해당\s*(?:제도|조치|기준|법안)|이\s*(?:제도|조치|법안)|'
                                 r'(?:the|this) (?:measure|policy|rule|bill|program)\b)', part, re.I)):
                yield previous + ' ' + part
        previous = part


def evidence_reason(title, body):
    """Look for linked evidence, not tokens scattered across an article or sidebar."""
    topic = _topic(title)
    if topic not in MEASURES or not body or body.strip() == title.strip():
        return '디지털자산 정책 원문 근거 부족'
    subject = MEASURES[topic]
    place = PLACE.search(title)
    if (topic == 'controls' and place and re.search(r'\bpayment ban\b', title, re.I)
            and payment_vote(title, body.split('. ', 1)[0])):
        # A separately quoted statute must name the same jurisdiction.
        for part in _passages(body):
            if (ASSET.search(part) and re.search(PLACES[place.lastgroup], part, re.I)
                    and re.search(r'\bcannot be used as a means of payment\b', part, re.I)):
                return ''
    for part in _passages(body):
        if not (ASSET.search(part) and subject.search(part) and _action(part, topic)):
            continue
        if topic == 'listing' and PRIVATE.search(part) and not AUTHORITY.search(part):
            continue
        if UNSUPPORTED.search(part) or (ENDING.search(title) and not ENDING.search(part)):
            continue
        if REQUEST.search(title) and not REQUEST.search(part):
            continue
        if place and not re.search(PLACES[place.lastgroup], part, re.I):
            continue
        if AUTHORITY.search(part) or (place and topic != 'enforcement'):
            return ''
    return '디지털자산 정책의 주체·대상·조치 원문 근거 부족'


def caption_reason(kind, title, body, text):
    if kind != POLICY:
        return ''
    if not body or evidence_reason(title, body):
        return '디지털자산 정책 원문 근거 부족'
    if not ASSET.search(text) or not MEASURES[_topic(title)].search(text):
        return '디지털자산 정책 대상 누락'
    place = PLACE.search(title)
    if place and not re.search(PLACES[place.lastgroup], text, re.I):
        return '디지털자산 정책 관할 지역 확인 필요'
    if not (AUTHORITY.search(text) or PLACE.search(text)):
        return '정책 주체 누락'
    if TENTATIVE.search(title) and (not TENTATIVE.search(text) or re.search(
            r'(?:폐지|시행|도입|입법|통과|승인|개정)(?:가|를|이|을)?\s*(?:확정|완료|됐|했다|했음|함\b)', text)):
        return '정책 추진 단계와 시행·확정 구분 필요'
    if REQUEST.search(title) and (not REQUEST.search(text) or re.search(r'차단을?\s*(?:완료|결정|확정|함|했|됐)', text)):
        return '조치 요청을 집행 완료와 구분해야 함'
    if ENDING.search(title) and not ENDING.search(text):
        return '제도 종료 조치 누락'
    return ''


def reporting_key(text):
    """Use the cohort size, first exchange year and reporting year together."""
    if re.search(r'연기|철회|유예|번복|추가\s*참여|탈퇴|postpon|withdraw|delay|opt.out', text, re.I):
        return None
    if not re.search(r'CARF|crypto.asset reporting framework|암호자산\s*보고체계', text, re.I):
        return None
    total = re.search(r'(\d+)\s*(?:개\s*(?:관할권|국가|국)|jurisdictions?|countries)', text, re.I)
    years = sorted(set(re.findall(r'\b20\d{2}(?!\d)', text)))
    if total and len(years) >= 2 and int(years[1]) == int(years[0]) + 1 and re.search(
            r'정보\s*교환|자동\s*교환|exchanges?|sharing', text, re.I):
        return POLICY, 'reporting', total.group(1), *years[:2]
    return None


def _listing_plan(title, summary):
    """Pair a translated plan only when jurisdiction, distinctive test and target year agree."""
    if not (ASSET.search(title) and MEASURES['listing'].search(title) and TENTATIVE.search(title)):
        return None
    if UNSUPPORTED.search(title) or re.search(
            r'연기|유예|철회|번복|확정|시행|통과|승인|취소|앞당|'
            r'\b(?:delay\w*|postpon\w*|withdraw\w*|revers\w*|approv\w*|enact\w*|effective|takes? effect)\b',
            title, re.I):
        return None
    if not re.search(r'양자(?:컴퓨|내성|보안|대응)|\bquantum\b', title, re.I):
        return None
    places = {m.lastgroup for m in PLACE.finditer(title)}
    if not places and re.search(r'금융위원회|금융위\b', title + ' ' + summary.split('\n', 1)[0]):
        places = {'kr'}
    years = set(re.findall(r'(?<!\d)20\d{2}(?!\d)', title + ' ' + summary))
    if len(places) == 1 and len(years) == 1:
        return POLICY, 'listing-quantum-plan', places.pop(), years.pop()
    return None


def announcement(title, summary=''):
    """Require distinctive facts and matching stages. Other pairs use normal event review."""
    reporting = reporting_key(title + ' ' + summary)
    if reporting:
        return reporting
    listing = _listing_plan(title, summary)
    if listing:
        return listing
    for lead in (title, summary.split('\n', 1)[0]):
        if not lead or not ASSET.search(lead) or UNSUPPORTED.search(lead):
            continue
        if (re.search(r'금융정보분석원|FIU', lead) and re.search(r'미신고|미등록|무인가', lead)
                and REQUEST.search(lead) and not re.search(r'추가|철회|번복|해제', lead)):
            count = re.search(r'(\d+)\s*(?:곳|개\s*(?:사|업체|사이트))', lead)
            if count:
                return POLICY, 'fiu-block-request', count.group(1)
        if (re.search(r'중앙은행|central bank', lead, re.I)
                and re.search(r'거래\s*(?:감시|모니터링)|transaction monitoring', lead, re.I)
                and re.search(r'강화|tighten|strengthen', lead, re.I)
                and not re.search(r'시행|출시|철회|연기|revers|launch|delay', lead, re.I)):
            currency = re.search(r'디지털\s*(리알|위안|유로|루피)|digital (rial|yuan|euro|rupee)', lead, re.I)
            if currency:
                labels = {'리알': 'rial', '위안': 'yuan', '유로': 'euro', '루피': 'rupee'}
                return POLICY, 'monitoring', labels.get(currency[1], (currency[2] or '').lower())
        if not ENDING.search(lead):
            continue
        place, topic = PLACE.search(lead), _topic(lead)
        if (place and topic in ('citizenship', 'residence')
                and not re.search(r'철회|번복|유예|연기|연장|시행|승인|부결|withdraw|delay|postpon|approv', lead, re.I)):
            stage = 'plan' if TENTATIVE.search(lead) else 'end'
            return POLICY, place.lastgroup, topic, stage
    return None
