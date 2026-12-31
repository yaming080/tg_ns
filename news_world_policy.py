"""Headline candidates, source confirmation and re-report checks for major world events."""
from datetime import datetime, timezone
from decimal import Decimal
from functools import lru_cache
import re
from typing import NamedTuple


ENABLED_AT = datetime(2026, 12, 28, 14, 3, tzinfo=timezone.utc)
CONFLICT = '주요 국제 군사행동·휴전'
OIL = '원유 생산·수출·수송 결정'
RATE = '주요 중앙은행 정책금리 결정'
NOTES = {
    CONFLICT: '국가와 상대방, 실제 군사행동 또는 휴전 단계를 명시한다. 교전 당사자 발표는 발표 주체를 밝히고, '
              '확인되지 않은 전과·피해는 단정하지 않는다. 같은 작전의 속보·종합·반응·세부 전력은 중복이다.',
    OIL: '누가 원유 생산·수출·수송을 어떻게 변경했는지 명시한다. 감산 연장과 추가 감산, 중단과 재개를 구별한다. '
         '물량·시점은 원문에서 확인된 경우만 적고 유가 전망이나 시장 반응을 덧붙이지 않는다.',
    RATE: '결정한 중앙은행과 기준금리 동결·인상·인하를 명시한다. 결정 후 금리(%)와 변동폭(%p 또는 bp)을 '
          '구별하고 목표 범위는 양 끝값을 유지한다. 다음 회의 전망·확률·시장 반응은 싣지 않는다.',
}
TOPICS = {
    CONFLICT: ('쿠바', '아바나', '대만', '시리아', '레바논', '북한', '팔레스타인', '가자지구',
               '공습', '정밀타격', '휴전', '종전', '침공', '미사일', '군사작전'),
    OIL: ('원유', '석유수출국기구', 'OPEC', '감산', '증산', '비축유', '호르무즈해협',
          '수에즈운하', '홍해', '송유관', '사우디아라비아'),
    RATE: ('정책금리', '연방공개시장위원회', 'FOMC', '일본은행', '영란은행', '인민은행',
           '유럽중앙은행', '호주중앙은행', '캐나다중앙은행', '스위스중앙은행', 'ECB', 'BOJ'),
}


def _patterns(entries):
    return {key: re.compile(value, re.I) for key, value in entries.items()}


PARTIES = _patterns({
    'us': r'미국|미군|트럼프|백악관|美|(?<!\w)미(?=[\s·ㆍ,])|\b(?:Trump|United States|(?-i:U\.?S\.?A?)|American)\b',
    'cu': r'쿠바|아바나|하바나|\b(?:Cuba[n]?|Havana)\b',
    'ru': r'러시아|러군|모스크바|푸틴|(?<!\w)러(?=[\s·ㆍ,])|\b(?:Russia[n]?|Moscow|Putin)\b',
    'ua': r'우크라|키이우|젤렌스키|\b(?:Ukrain\w+|Kyiv|Zelensk\w*)\b',
    'ir': r'(?<![가-힣])이란(?=[\s,·ㆍ\-“"”’]|[에의은이과을군]|$)|테헤란|\b(?:Iran(?:ian)?|Tehran)\b',
    'il': r'이스라엘|네타냐후|\b(?:Israel[i]?|Netanyahu)\b',
    'ps': r'하마스|가자지구|팔레스타인|\b(?:Hamas|Gaza|Palestin\w+)\b',
    'lb': r'레바논|헤즈볼라|\b(?:Lebanon|Hezbollah)\b',
    'sy': r'시리아|\bSyria[n]?\b',
    'ye': r'예멘|후티|\b(?:Yemen[i]?|Houthis?)\b',
    'cn': r'중국|중공군|中(?=[\s,·])|\bChin(?:a|ese)\b',
    'tw': r'대만|타이완|\bTaiwan(?:ese)?\b',
    'kr': r'한국군|남한|대한민국|한국(?=[\s,·을에과])|\bSouth Korea[n]?\b',
    'kp': r'북한|北(?=[\s,·])|\bNorth Korea[n]?\b',
    'jp': r'일본|日(?=[\s,·])|\bJapan(?:ese)?\b',
    'in': r'인도(?=[\s,·가와를군에])|\bIndia[n]?\b',
    'pk': r'파키스탄|\bPakistan[i]?\b',
    'af': r'아프가니스탄|\bAfghan(?:istan)?\b',
    'th': r'태국|\bThai(?:land)?\b',
    'kh': r'캄보디아|\bCambodia[n]?\b',
    've': r'베네수엘라|\bVenezuel\w+\b',
    'iq': r'이라크|\bIraq[i]?\b',
    'sa': r'사우디|\bSaudi\b',
    'ae': r'아랍에미리트|\bUAE\b',
    'gb': r'영국|\b(?:UK|Britain|British)\b',
    'fr': r'프랑스|\b(?:France|French)\b',
    'tr': r'튀르키예|터키|\b(?:Turkey|Türkiye|Turkish)\b',
    'nato': r'나토|북대서양조약기구|\bNATO\b',
})
_PARTY = '(?:' + '|'.join(p.pattern for p in PARTIES.values()) + ')'
MEDIATOR = re.compile(
    rf'{_PARTY}(?:\s*(?:대통령|정부|총리|국무부|외교부))?[이가의]?\s*중재(?:로|한|하에|를\s*통해|로써|아래)|'
    rf'{_PARTY}\.?[- ](?:brokered|mediated)\b|\b(?:brokered|mediated) by (?:the )?{_PARTY}', re.I)
BANNER = re.compile(r'[\W_]*(?:긴급속보|속보|특보|긴급|breaking(?: news)?|alert|urgent)?[\W_]*', re.I)
BANKS = _patterns({
    'fed': r'연준|연방준비제도|연방공개시장위원회|\b(?:Fed|Federal Reserve|FOMC)\b',
    'ecb': r'유럽중앙은행|\b(?:ECB|European Central Bank)\b',
    'boj': r'일본(?:중앙)?은행|日銀|\b(?:BOJ|Bank of Japan)\b',
    'boe': r'영란은행|영국\s*(?:중앙)?은행|\b(?:BOE|Bank of England)\b',
    'pboc': r'인민은행|\b(?:PBOC|People.s Bank of China)\b',
    'snb': r'스위스\s*(?:중앙|국립)은행|\b(?:SNB|Swiss National Bank)\b',
    'boc': r'캐나다\s*중앙은행|\b(?:BOC|Bank of Canada)\b',
    'rba': r'호주\s*(?:중앙|준비)은행|\b(?:RBA|Reserve Bank of Australia)\b',
    'rbi': r'인도\s*(?:중앙|준비)은행|\b(?:RBI|Reserve Bank of India)\b',
    'cbr': r'러시아\s*중앙은행|\b(?:Bank of Russia|Russia.s central bank)\b',
})
ROUTES = _patterns({'hormuz': r'호르무즈|\bHormuz\b', 'suez': r'수에즈|\bSuez\b',
                    'red-sea': r'홍해|\bRed Sea\b', 'mandeb': r'바브엘만데브|\bBab.el.Mandeb\b'})
PRODUCERS = _patterns({
    'opec': r'석유수출국기구|오펙|\bOPEC\b', 'iea': r'국제에너지기구|\bIEA\b',
    'kw': r'쿠웨이트|\bKuwait\b', 'ly': r'리비아|\bLibya\b', 'kz': r'카자흐스탄|\bKazakhstan\b',
    'ca': r'캐나다|\bCanada\b', 'br': r'브라질|\bBrazil\b',
}) | {k: PARTIES[k] for k in ('us', 'ru', 'ir', 'sa', 'iq', 'ae', 've', 'cn', 'jp', 'kr')}

UNCERTAIN = re.compile(
    r'전망|관측|예측|확률|가능성|예상(?:치|하|되|한다|$)|검토|유력|시사|저울질|루머|계획|우려|압박|경고|촉구|'
    r'협박|위협|위기설|협의|협상\s*중|부인|사실무근|보류|미확인|미정|무산|불발|임박|오보|없[어다을고]|아니[다라]|'
    r'훈련|공습\s*(?:대비|준비|예정)|합의\s*(?:실패|불발)|결렬|결정\s*앞두|철회\s*요청|'
    r'하지\s*않|한\s*적\s*없|한다면|할\s*(?:경우|듯|수|전망|것|예정)|할까|하나(?:\s|$)|[?？]|'
    r'요구|제안|논의|예고|추측|추진|고려|기대|낙관|비관|베팅|무게|여부|요청|가능[한해]|불투명|사실이\s*아|하지\s*못|'
    r'(?<!\w)안\s*(?:해|했|한|함|하)|않[는았겠아을]|가능\s*성|불가능|가짜\s*뉴스|가정하|시나리오|'
    r'\b(?:could|would|may|might|if|should|likely|possible|plans?|looks? to|considers?|weighs?|'
    r'expect\w*|forecast\w*|odds|chances?|probabilit\w*|pric(?:es?|ed|ing) in|bets?|warn\w*|urge[sd]?|threat\w*|rumou?rs?|unconfirmed|den(?:y|ies|ied)|'
    r'discuss\w*|propos\w*|hints?|signals?|hopes?|optimis\w*|pessimis\w*|speculat\w*|ahead of|fears?|uncertain\w*|potential|risks?|demands?|pressure\w*|'
    r'no|not|never|rules? out|yet to|set to|poised to|predic\w*)\b', re.I)
REACTION = re.compile(
    r'시황|증시|주가|주식|금융시장|환율|원[·ㆍ/-]?달러|\bNDF\b|애프터마켓|코스피|비트코인|국채\s*금리|'
    r'(?:유가|시장|원유값|선물|채권).{0,12}(?:상승|하락|강세|약세|급등|폭등|폭락|급락|달러|반등|치솟|급변|출렁)|'
    r'규탄|반발|비판|항의|불법|위반|후폭풍|파장|영향|노림수|격분|논란|사설|칼럼|해설|기고|되짚|정당한\s*이유|'
    r'전문가|애널리스트|관련주|수혜주|여파|[↑↓]|(?<!\w)왜\s|평가|지지\s*표명|비난|'
    r'\b(?:stocks?|markets?|bitcoin|crypto|yields?|prices?|reaction|reacts?|impact|opinion|analysts?|condemn\w*)\b', re.I)
ATTACK = re.compile(
    r'공습|정밀\s*타격|(?:군사|미사일|드론|무인기|보복)\s*(?:공격|타격)|(?:미사일|폭탄).{0,12}투하|'
    r'군사\s*작전\s*(?:개시|돌입|감행)|침공|선전\s*포고|'
    r'\b(?:air[ -]?strikes?|air raids?|(?:military|missile|drone|precision|retaliatory) (?:strikes?|attacks?)|'
    r'bomb(?:s|ed|ing)|invad(?:es?|ed)|invasion|declares? war)\b', re.I)
# A bare '타격' can mean economic damage. Require an explicit military target.
_SITE = r'(?:(?:군사|미사일|드론|해군|공군)\s*(?:시설|기지|공장|조선소)|군\s*기지)'
SITE_STRIKE = re.compile(
    rf'{_SITE}(?:을|를|에)?\s*(?:직접\s*)?(?:타격|폭격|공격)(?!용|력)|'
    rf'(?:타격|폭격)\s*(?:…|⋯|\.{{3}})\s*{_SITE}.{{0,16}}(?:파괴|폭파)|'
    rf"\b(?:strikes|struck|bombs|bombed)\s+(?:on\s+)?(?:the\s+)?(?:{_PARTY}(?:['’]s)?\s+)?"
    r'(?:military|missile|naval|air|drone)\s+(?:bases?|sites?|facilit(?:y|ies)|targets?|plants?)\b', re.I)
PENDING_ACTION = re.compile(
    r'휴전(?:에|이)?\s*(?:발효|돌입|시작)(?:을|를|할|될)?\s*(?:예정|전\b|앞두|한다면|하면|되면)|'
    r'(?:공습|타격|폭격|공격)\s*(?:준비|예정|대비|연습|할\s*수|전망)|'
    r'끝나(?:면|기\s*전)|끝난다면|(?:종료|만료|파기)(?:를)?\s*(?:앞두|예정|되면|되기\s*전|전\b|시\b|까지)|'
    r'\b(?:will (?:resume|strike|bomb|end|expire|attack|launch)|prepares? to|before the (?:truce|ceasefire) ends)\b', re.I)
RENEWED_FIGHTING = re.compile(
    r'\b(?:resum(?:e[sd]?|ing)\s+(?:fighting|attacks|hostilities|clashes)|'
    r'(?:fighting|attacks|hostilities|clashes)\s+resum(?:e[sd]?|ing))\b', re.I)
TRUCE = re.compile(r'휴전|종전|정전\s*(?:협정|합의)|평화협정|\b(?:cease[ -]?fire|truce|peace deal)\b', re.I)
SUPPLY = re.compile(r'원유|송유관|유전\s*생산|석유\s*(?:생산|공급|수출)|\b(?:crude|oil|petroleum)\b', re.I)
RATE_WORD = re.compile(r'금리|대출우대금리|\b(?:rates?|LPR|federal funds target)\b', re.I)
RATE_ACTIONS = _patterns({
    'hold': r'동결|금리.{0,32}(?:그대로|유지)|\b(?:holds?|held|unchanged|keeps?|kept|maintain(?:s|ed)?)\b',
    'cut': r'(?<!확)인하|내렸|내리기로|낮췄|\b(?:cuts?|cutting|lower(?:s|ed)?|reduc(?:es?|ed))\b',
    'hike': r'인상|올렸|올리기로|높였|\b(?:hikes?|hiked|raise[sd]?|increase[sd]?)\b',
})


def _found(patterns, text):
    matches = [(m.start(), key) for key, pat in patterns.items() if (m := pat.search(text))]
    return [key for _, key in sorted(matches)]


class Event(NamedTuple):
    kind: str
    subject: str
    action: str


def _conflict(text, *, headline=False):
    attack = ATTACK.search(text) or SITE_STRIKE.search(text)
    truce = TRUCE.search(text)
    if not (attack or truce) or PENDING_ACTION.search(text):
        return None
    # "러·우" names both parties. A broker is not a party to their truce.
    text = re.sub(r'(?<![가-힣])러\s*[·ㆍ‧/-]\s*우(?=$|[\s,·"”]|[가의는와])', '러시아·우크라이나', text)
    if truce:
        text = MEDIATOR.sub(' ', text)
    parties = _found(PARTIES, text)
    if len(parties) != 2 or re.search(r'무역\s*휴전|공습\s*(?:대비|경보|훈련|가능|계획|제한적)|'
                                      r'공습.{0,6}(?:며칠|일|년)\s*(?:후|만)|보복\s*시|확전\s*피|'
                                      r'\b(?:drill|trade truce|bombs (?:found|discovered|seized))\b', text, re.I):
        return None
    # A report after a strike is normally background. A truce expiring and
    # the parties resuming combat is itself a distinct stage.
    if re.search(r'\b(?:after|following)\b', text, re.I) and not (
            truce and TRUCE_ACTIONS['ended'].search(text) and RENEWED_FIGHTING.search(text)):
        return None
    if truce:
        for stage, pat in TRUCE_ACTIONS.items():
            if pat.search(text):
                return Event(CONFLICT, '-'.join(sorted(parties)), stage)
        # A headline can omit the verb. The body and caption still have to
        # independently say that the ceasefire actually took effect.
        if headline and re.search(r'\d+\s*(?:시간|일간)(?:의)?\s*휴전\s*$', text):
            return Event(CONFLICT, '-'.join(sorted(parties)), 'effective')
    if attack:
        # Passives put the target first. Keep a counterstrike in the opposite
        # direction distinct from another account of the original operation.
        if (re.search(r'(?:받|당|맞)았|피격|(?:공습|공격|타격)[을를]?\s*(?:받아|당해|받음)|\b(?:hit|struck|attacked|bombed) by\b', text, re.I)
                or re.search(r'(?:air[ -]?strikes?|attacks?) by\b', text, re.I)):
            parties.reverse()
        stage = ('invasion' if re.search(r'침공|선전\s*포고|invad|invasion|declares? war', text, re.I)
                 else 'resumed' if re.search(r'재개|재공습|재차\s*공습|(?:2차|두\s*번째)\s*공습|resum\w*|second wave', text, re.I)
                 else 'strike')
        return Event(CONFLICT, '>'.join(parties), stage)
    return None


TRUCE_ACTIONS = _patterns({
    'ended': r'파기|종료|만료|끝나|끝난|끝났|붕괴|\b(?:collapse[sd]?|expired?|expires|ends?|ended)\b',
    'extended': r'연장|\bextend(?:s|ed)?\b',
    'effective': r'발효|돌입|시작|\b(?:begins?|began|takes? effect|enters? into force)\b',
    'deal': r'합의|타결|서명|체결|\b(?:agree[sd]?|sign(?:ed|s)?|reach(?:ed|es)?)\b',
})


def _oil(text):
    route = _found(ROUTES, text)
    supply = SUPPLY.search(text)
    if route and (supply or route[0] == 'hormuz' or re.search(r'해협|운하|유조선|strait|canal|tanker', text, re.I)):
        if re.search(r'조건|개방\s*요구|봉쇄\s*훈련|통항료|봉쇄\s*대비|drills?|conditions?', text, re.I):
            return None
        if re.search(r'재개방|다시\s*열|(?:통[행항]|수송).{0,6}재개|봉쇄\s*해제|reopen|lift\w* .{0,12}blockade|resum', text, re.I):
            return Event(OIL, route[0], 'open')
        if re.search(r'봉쇄|폐쇄|(?:통[행항]|수송).{0,6}중단|blockad|clos(?:es?|ed|ure)|halts? transit', text, re.I):
            return Event(OIL, route[0], 'closed')
    reserve = re.search(r'비축유|전략\s*비축\s*원유|\bSPR\b|strategic (?:oil|petroleum) reserves?', text, re.I)
    if not (supply or reserve or re.search(r'OPEC|석유수출국기구|오펙', text, re.I)):
        return None
    producers = _found(PRODUCERS, text)
    if not producers:
        return None
    producer = next((k for k in ('opec', 'iea') if k in producers), producers[0])
    if reserve and re.search(r'방출|풀기로|releas(?:e[sd]?|ing)|taps?', text, re.I):
        return Event(OIL, producer, 'release')
    if not (supply or producer == 'opec'):
        return None
    if supply and re.search(r'수출|수송|공급|송유관|생산|export|pipeline|shipments?|production|suppl', text, re.I):
        if re.search(r'재개|복구|resum\w*|restor\w*', text, re.I):
            return Event(OIL, producer, 'resumed')
        if re.search(r'중단|차단|중지|halt\w*|suspend\w*|shut\w*|stops?', text, re.I):
            return Event(OIL, producer, 'halted')
    if re.search(r'감산.{0,7}(?:연장|유지)|extend\w* .{0,20}cuts?', text, re.I):
        return Event(OIL, producer, 'extend-cut')
    if re.search(r'감산\s*(?:철회|종료|해제)|(?:end|lift)\w* .{0,15}cuts?', text, re.I):
        return Event(OIL, producer, 'end-cut')
    if re.search(r'증산|생산량?.{0,18}(?:확대|늘리|늘렸)|'
                 r'(?:increas\w*|rais\w*|boost\w*).{0,22}(?:production|output)|output (?:hike|increase)', text, re.I):
        return Event(OIL, producer, 'increase')
    if re.search(r'감산|생산량?.{0,18}(?:축소|감축|줄이|줄였)|(?:cut\w*|reduc\w*).{0,22}(?:production|output)|'
                 r'(?:output|production) cuts?', text, re.I):
        return Event(OIL, producer, 'decrease')
    if producer == 'opec' and re.search(r'생산량?.{0,8}(?:유지|동결)|output unchanged|holds? output', text, re.I):
        return Event(OIL, producer, 'hold')
    return None


def _rate(text):
    if not RATE_WORD.search(text) or re.search(
            r'예금상품|대출금리|주담대|주택담보|파킹통장|적금|모기지|금리\s*(?:인상|인하)론|'
            r'(?:인하|인상|동결)\s*(?:설|론|기대|가능|신호|발언|관련|압력|시기|요인|기조|경로|요구|효과|여력)|'
            r'\b(?:mortgage|credit card|consumer loans?|calls? for|bets?|push\w* for|traders?|investors?|'
            r'after|following|reaction|favors?|supports?|argues?|talks?|wants?)\b', text, re.I):
        return None
    banks = _found(BANKS, text)
    actions = _found(RATE_ACTIONS, text)
    if len(banks) == len(actions) == 1:
        return Event(RATE, banks[0], actions[0])
    return None


def _event(text, *, headline=False):
    if not text or UNCERTAIN.search(re.sub(r'\bas (?:widely )?expected\b', '', text, flags=re.I)):
        return None
    return _rate(text) or _oil(text) or _conflict(text, headline=headline)


@lru_cache(maxsize=2048)
def announcement(title, summary=''):
    text = title.replace('#', '').strip()
    # Channel history uses the first line as its title, including emoji-only
    # banners. Only skip banners. Never mine body paragraphs for a different event.
    if summary and BANNER.fullmatch(text):
        text = next((line for line in summary.replace('#', '').splitlines()[:4]
                     if not BANNER.fullmatch(line)), '').strip()
    if not text or REACTION.search(text) or re.search(
            r'(?:…|⋯|\.{3})\s*["“‘]?(?:전망|관측|가능성|부인|계획|미확인|사실무근|오보|논의|불발)', text):
        return None
    # Secondary quotes often describe a hypothetical *next* move.
    lead = re.split(r'…|⋯|\.{3}|\n', text, maxsplit=1)[0]
    return _event(lead) or _event(text) or _event(lead, headline=True)


def scope(title):
    event = announcement(title)
    return event.kind if event else ''


def _sentences(body):
    return re.split(r'(?<!\bU\.S\.)(?<=[.!?])\s+|\n+', body.replace('#', ''))


def _verified_parts(event, title, body):
    for part in _sentences(body):
        if part.strip() == title.strip() or not part.strip():
            continue
        if event.kind == CONFLICT:
            # A preceding "already at war with …" is not another participant.
            part = re.sub(r'^.{1,45}(?:전쟁|교전|분쟁)\s*중인\s+', '', part)
        if _event(part) == event:
            yield part


def evidence_reason(kind, title, body):
    event = announcement(title)
    parts = list(_verified_parts(event, title, body)) if event else []
    if not parts:
        return f'{kind} 원문에서 당사자·조치·단계 확인 불가'
    if kind == RATE:
        stated, sourced = _rates(title), _rates(' '.join(parts))
        if any(sourced.get(key) and not values <= sourced[key] for key, values in stated.items()):
            return '정책금리 제목과 원문 수치 불일치'
    return ''


def _rates(text):
    """Keep target ranges intact and separate them from changes measured in bp."""
    values = {}
    # A previous level cannot be used as the new target in a caption.
    text = re.sub(r'(?:from\s+)[\d.%\s~∼–-]+(?=to\s+)|[\d.%\s~∼–-]+%\s*에서', ' ', text, flags=re.I)
    for a, b, unit in re.findall(r'(\d+(?:\.\d+)?)(?:\s*%?\s*[-~∼–]\s*(\d+(?:\.\d+)?))?\s*'
                                 r'(%\s*(?:p(?![a-z])|포인트)?|bps?(?![a-z])|basis points?|percentage points?|percent\b)',
                                 text, re.I):
        unit = unit.lower().strip()
        factor = 100 if unit.startswith(('bp', 'basis')) else 1
        key = 'level' if unit in ('%', 'percent') else 'change'
        values.setdefault(key, set()).add(tuple(Decimal(n) / factor for n in (a, b) if n))
    return values


def caption_reason(kind, title, body, summary):
    if kind not in NOTES:
        return ''
    event = announcement(title)
    parts = list(_verified_parts(event, title, body)) if event else []
    if not parts or not any(_event(part) == event for part in _sentences(summary)):
        return f'{kind} 요약의 당사자·조치·단계 불일치'
    if kind == RATE:
        sourced = _rates(' '.join(parts))
        if any(not values <= sourced.get(key, set()) for key, values in _rates(summary).items()):
            return '정책금리 수치 또는 변동폭 단위 불일치'
    return ''
