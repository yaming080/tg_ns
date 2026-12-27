"""Review market-wide measurements and attributable industry views, never ticker calls."""
from datetime import datetime, timezone
from decimal import Decimal
from functools import lru_cache
import re
from typing import NamedTuple

from news_dec26_scope import _all
import news_team_reports as reports


ENABLED_AT = datetime(2026, 12, 27, 18, 45, tzinfo=timezone.utc)
SIZE = '토큰화 자산 시장의 기간별 실측 규모'
EXPLANATION = '주요 인사의 디지털자산 작동 원리·채택 설명'
OUTLOOK = '실명 책임자·주요 기관의 산업 규모 전망'
NOTES = {
    SIZE: '전체 시장 또는 자산군의 규모와 기준일·비교 기간·집계 기관을 적는다. 총액과 증가율, 종전 수치와 새 수치를 구분한다. 일일 거래량, 단일 토큰 가격과 수익률은 제외한다.',
    EXPLANATION: '제목의 성이나 직함을 원문 전체 이름으로 확인한다. 실명과 실제 설명·근거를 함께 적고, 인물의 견해로 귀속한다. 배경 시세나 매수·매도 조언은 생략한다.',
    OUTLOOK: '시장 전체 규모에 대한 인물·기관의 전망임을 명시한다. 발언자 실명 또는 보고서 작성 기관과 시장, 단위, 원문에 있는 시점·조건을 보존한다. 금리 등 다른 전망과 목표 연도를 섞거나 추정치를 실제 달성액이나 코인 목표가로 쓰지 않는다.',
}

SECTORS = {
    'rwa': r'실물\s*(?:연계|기반)?\s*자산|토큰화\s*자산|\b(?:RWAs?|(?:tokeni[sz]ed )?real[ -]world assets?|tokeni[sz]ed assets?)\b',
    'bonds': r'토큰화(?:된)?\s*(?:미국?\s*)?(?:국채|채권)|\btokeni[sz]ed (?:US |U\.S\. )?(?:bonds?|treasur(?:y|ies))\b',
    'credit': r'토큰화(?:된)?\s*사모\s*(?:대출|신용)|\btokeni[sz]ed private credit\b',
    'funds': r'토큰화(?:된)?\s*(?:머니마켓|투자)?\s*펀드|\btokeni[sz]ed (?:money market )?funds?\b',
    'stable': r'스테이블\s*코인|\bstablecoins?\b',
}
MARKET = reports.CAP + r'|시장|발행\s*규모|\b(?:markets?|sector|asset class|total value|outstanding|assets under management|AUM)\b'
FED = r'연준|미국\s*금리|\b(?:Fed|Federal Reserve)\b'
ODDS = r'인하\s*확률|인상\s*확률|동결\s*확률|\d\s*%|\b(?:basis points?|bps?|probabilit\w*|odds|FedWatch)\b'
WHEN = reports.PERIOD + r'|기준|지난해|\d+\s*년\s*새|전월|작년|전기|\b(?:as of|last year|YoY|in a year|since|over the past)\b'
GROWTH = reports.GROWTH + r'|넘었|커졌|기록|\b(?:passed|topped|rose)\b'
FACTOR = r'\d[\d,.]*\s*(?:배|%|x\b)|\b(?:doubled?|tripled?|\w+fold)\b'
RESULT = (r'집계됐|집계된|기록했|달했|돌파했|증가했|성장했|넘어섰|늘었|늘어났|커졌|확대됐|급증했|'
          r'\b(?:reached|grew|passed|rose|doubled|tripled|surpassed|increased|expanded|exceeded|stood at|hit)\b')
VIEW = (r'전망|내다봤|예상|예측|추산|관측|\b(?:expect\w*|predict\w*|forecasts?|estimates?|projects?|projected|projections?|sees|could reach)\b')
PRICE = (r'목표\s*가격|매수|매도|개당|시세|수익률|주가|급등|폭락|급락|가격|상승장|하락장|몇\s*배\s*오|'
         r'\b(?:price|targets?|buy|sell|rally|surge|bullish|bearish|breakout|trades? at|pump|returns?|yield)\b|'
         r'(?:비트코인|이더리움|리플|솔라나|\b(?:Bitcoin|Ethereum|BTC|ETH|SOL|XRP|DOGE)\b)'
         r'(?:\s*(?:이|가|은|는|to|at|could|will|hit|hits|reach|reaches|above|below))*\s*(?:\$\s*\d|\d[\d,.]*\s*만?\s*(?:달러|원))')
DISALLOWED = (reports.NOISE + '|' + reports.SALES + '|' + PRICE +
              r'|익명|사칭|허위\s*인용|공급량|보유자|점유율|거래대금|종목|상장|추측|보도자료|'
              r'해킹|피해|서비스\s*중단|디페깅|탈취|취약점|'
              r'\b(?:anonymous|unnamed|unverified|holders?|volume|market share|daily|listed|press release|promo|'
              r'hack(?:s|ed|ing)?|shutdown|outage|depeg\w*|exploit\w*|vulnerabilit\w*)\b')
FALSE_QUOTE = (r'부인했|발언한\s*적.{0,6}없|거짓\s*인용|발언.{0,8}(?:조작|허위|사칭)|'
               r'\b(?:never said|falsely attributed|fabricated quote|fake endorsement|denied saying|impersonat\w*)\b')
SPEECH = reports.SPEECH + r'|밝힘|평함|설파|["“‘]|\b(?:details|discusses|outlines|describes|breaks down)\b'
ATTRIBUTION = reports.REPORTED + r'|따르면|밝힘|밝히며|설명|전함|평가|\b(?:according to|posted|discussed|described|outlined|shared|replied)\b'
CONTEXT = (reports.CONTEXT + r'|채굴|난이도|결제|송금|수탁|지갑|규제|확장성|검증|네트워크|합의|'
           r'\b(?:miners?|mining|difficulty|payments?|remittances?|adoption|custody|wallets?|regulat\w*|scalability|consensus|validators?)\b')

# Short names are search hints only. Never admit "Back", "Sun", "Lee", etc.
# as standalone identities or derive a full name from the generated caption.
PEOPLE = {
    **reports.PEOPLE,
    '아나톨리야코벤코': ('Anatoly Yakovenko', '아나톨리 야코벤코'),
    '파올로아르도이노': ('Paolo Ardoino', '파올로 아르도이노'),
    '제러미얼레어': ('Jeremy Allaire', '제러미 얼레어', '제레미 알레어'),
}
FULL = reports._aliases({name: tuple(alias for alias in aliases if ' ' in alias)
                         for name, aliases in PEOPLE.items()})
SHORT = reports._aliases({
    name: tuple(alias.rsplit(' ', 1)[1] for alias in aliases if ' ' in alias)
    for name, aliases in PEOPLE.items() if len(aliases[0].split()[-1]) >= 5
})
FIRMS = reports._aliases({
    **reports.FIRMS, '솔라나': ('Solana', '솔라나'), '이더리움': ('Ethereum', '이더리움'),
    '스카이브릿지캐피털': ('SkyBridge Capital', '스카이브릿지캐피털', '스카이브리지캐피털'),
})
RESEARCH = reports._aliases({
    '블랙록': ('BlackRock', '블랙록'), '씨티': ('Citi', 'Citigroup', '씨티그룹', '씨티은행'),
    'JP모건': ('JPMorgan', 'JP Morgan', 'JP모건'), '스탠다드차타드': ('Standard Chartered', '스탠다드차타드'),
    '맥킨지': ('McKinsey', '맥킨지'), '보스턴컨설팅그룹': ('Boston Consulting Group', 'BCG', '보스턴컨설팅그룹'),
})
ROLE = r'(?:공동\s*|co[ -]?)?(?:' + reports.ROLE + ')'
STUDY = r'보고서|조사\s*결과|연구|분석\s*자료|\b(?:reports?|research|study|projections?)\b'
SCALE = {'억': 8, '조': 12, 'million': 6, 'm': 6, 'billion': 9, 'b': 9, 'bn': 9, 'trillion': 12, 't': 12}
AMOUNT = re.compile(r'(?<![\d.])(?:(?:US)?\$|USD\s+)?\s*(?P<number>\d[\d,]{0,17}(?:\.\d{1,8})?)\s*'
                    r'(?P<scale>억|조|million|billion|trillion|bn|[mbt]\b)\s*'
                    r'(?P<unit>달러|弗|원|USD\b|dollars?\b)?', re.I)


def has(pattern, text):
    return bool(re.search(pattern, text, re.I))


def _amounts(text):
    # Do not interpret "1 billion users" as a dollar valuation.
    return {('원' if m['unit'] == '원' else 'USD',
             Decimal(m['number'].replace(',', '')) * 10 ** SCALE[m['scale'].lower()])
            for m in AMOUNT.finditer(text)
            if m['unit'] or '$' in m[0] or m[0].upper().startswith('USD')}


def _sector(text):
    matches = [(m.start(), key) for key, pattern in SECTORS.items()
               if (m := re.search(pattern, text, re.I))]
    return min(matches)[1] if matches else ''


def _leaders(text):
    return {name for name, pattern in FIRMS.items() for m in pattern.finditer(text)
            if has(r'^(?:의|[’\x27]s)?\s*' + ROLE, text[m.end():])
            or has(ROLE + r'\s+(?:of|at)\s+$', text[:m.start()])}


def _names(text):
    return reports._hits(text, FULL) or reports._hits(text, SHORT)


def _subject(title):
    # A founder's affiliation alone does not make an unrelated opinion crypto news.
    def affiliation(match):
        following = title[match.end():]
        if has('^' + ROLE, following) or any(p.match(following) for p in (*FULL.values(), *SHORT.values())):
            return ''
        return match[0]
    return re.sub(r'(?:이더리움|비트코인|카르다노|트론|\b(?:Ethereum|Bitcoin|Cardano|Tron)\b)'
                  r'(?:의|[’\x27]s)?\s*', affiliation, title, flags=re.I)


@lru_cache(maxsize=2048)
def scope(title):
    if not title or has(DISALLOWED, title):
        return ''
    sector = _sector(title)
    if sector:
        if has(VIEW, title):
            if (_amounts(title) and (has(MARKET, title) or sector == 'stable') and not has(ODDS, title)
                    and (_names(title) or _leaders(title) or reports._hits(title, RESEARCH))):
                return OUTLOOK
            return ''
        if (sector != 'stable' and _all(title, MARKET, GROWTH)
                and (_amounts(title) or _all(title, WHEN, FACTOR))
                and not has(r'예정|가능성|목표|계획|\b(?:could|may|will|might|set to)\b', title)):
            return SIZE
    if (has(SPEECH, title) and not has(VIEW + r'|\$|\d\s*%|달러', title)
            and (_names(title) or _leaders(title)) and has(reports.CRYPTO, _subject(title))):
        return EXPLANATION
    return ''


def _blocks(text):
    sentences = re.split(r'(?<=[.!?])\s+|\n+', text)
    for i, line in enumerate(sentences):
        yield line, ' '.join(sentences[i:i+2])


def _speakers(title, text):
    full = reports._hits(text, FULL)
    named = _names(title)
    if named:
        return named & full
    return full if _leaders(title) & _leaders(text) else set()


def _attributed(line, speakers, verb):
    # A reporter commenting about a guest is not a quote from that guest.
    for name in speakers:
        for match in FULL[name].finditer(line):
            if has(verb, line[match.end():]) or has(
                    r'\b(?:according to|written by|remarks by|as explained by)\b[^.!?]{0,55}$', line[:match.start()]):
                return True
    return False


def evidence_reason(kind, title, body):
    if kind not in NOTES:
        return ''
    sector = _sector(title)
    if has(FALSE_QUOTE + '|' + reports.SALES, body):
        return '허위 인용 또는 매매 권유'
    if kind == SIZE:
        if has(WHEN, body) and has(r'토큰화|실물연계자산|\b(?:tokeni[sz]\w+|RWAs?)\b', body) and any(
                _all(pair, SECTORS[sector], MARKET, RESULT, reports.SOURCE) and _amounts(pair)
                and not has(VIEW, pair) for _, pair in _blocks(body)):
            return ''
        return '자산군별 실제 집계 출처·규모·기간 미확인'
    networks = [p for p in reports.NETWORKS if has(p, _subject(title))]
    previous = ''
    for line, pair in _blocks(body):
        speakers = _speakers(title, line)
        if kind == EXPLANATION:
            if speakers:
                if (_attributed(line, speakers, ATTRIBUTION) and has(CONTEXT + '|' + reports.CRYPTO, line)
                        and any(_all(chunk, reports.CRYPTO, CONTEXT, *networks)
                                for chunk in (previous + ' ' + line, pair))):
                    return ''
                if (speakers & _names(pair[len(line):]) and has(ATTRIBUTION, pair[len(line):])
                        and _all(pair, reports.CRYPTO, CONTEXT, *networks)):
                    return ''
            previous = line
        else:
            study = reports._hits(title, RESEARCH) & reports._hits(line, RESEARCH)
            attributed = _attributed(line, speakers, VIEW) or (study and _all(line, STUDY, VIEW))
            if attributed:
                # Accept a linked follow-up sentence only when it states both the
                # projected amount and sector, rather than combining unrelated facts.
                forecast = line
                following = pair[len(line):].strip()
                if (has(r'^(?:그의|그녀의|그는|그녀는|해당\s*보고서|(?:his|her|their|the report)\b)', following)
                        or speakers & _names(following)):
                    if _all(following, SECTORS[sector], VIEW):
                        forecast = following
                if (has(SECTORS[sector], forecast) and _amounts(title) & _amounts(forecast)
                        and not has(PRICE, forecast)):
                    return ''
    return '원문에 동일 발언자·기관과 발언 근거 부족'


def accompanying_rates(title, text):
    # A qualitative remark in a sector forecast cannot admit standalone rate odds.
    return (scope(title) == OUTLOOK and has(FED, title) and has(FED, text)
            and not has(ODDS, text))


def caption_reason(kind, title, body, summary):
    if kind not in NOTES:
        return ''
    text = summary.replace('#', '')
    if has(PRICE + '|' + reports.SALES, text):
        return '시장 통계·발언 요약에 개별 가격 또는 매매 문구 포함'
    if kind != EXPLANATION:
        amounts = _amounts(text)
        if not has(SECTORS[_sector(title)], text) or not amounts or not amounts.issubset(_amounts(body)):
            return '시장 구분 또는 원문 금액 누락'
    if kind == SIZE:
        if not _all(text, WHEN, MARKET, reports.SOURCE) or has(VIEW, text):
            return '실측 기간·출처 누락 또는 전망 혼입'
        return ''
    if not (_speakers(title, text) & _speakers(title, body)
            or (kind == OUTLOOK and reports._hits(title, RESEARCH) & reports._hits(text, RESEARCH))):
        return '요약의 실명 발언자·발표 기관 불일치'
    networks = [p for p in reports.NETWORKS if has(p, _subject(title))]
    if kind == EXPLANATION and not _all(text, ATTRIBUTION, CONTEXT, reports.CRYPTO, *networks):
        return '인물의 평가·설명 또는 직접 관련된 근거 누락'
    if kind == OUTLOOK and (has(ODDS, text) or not (has(VIEW, text) and _amounts(text) & _amounts(title))):
        return '산업 전망의 귀속 또는 예상 규모 누락'
    return ''


class Claim(NamedTuple):
    kind: str
    subject: str
    speakers: frozenset
    roles: frozenset
    amounts: frozenset
    years: frozenset

    def agrees(self, other):
        if not isinstance(other, Claim) or (self.kind, self.subject) != (other.kind, other.subject):
            return False
        if self.years and other.years and self.years.isdisjoint(other.years):
            return False
        if self.kind != EXPLANATION and self.amounts.isdisjoint(other.amounts):
            return False
        if self.speakers and other.speakers:
            return not self.speakers.isdisjoint(other.speakers)
        return self.kind == SIZE or not self.roles.isdisjoint(other.roles)


def announcement(title, summary=''):
    """Match only specific claims. An issuer or ticker alone never establishes a repeat."""
    if has(r'정정|상향|하향|철회|번복|반박|수정|부인|\b(?:revis\w*|retract\w*|denies|raises|lowers|walks back)\b', title):
        return None
    lead = summary.splitlines()[0] if summary else ''
    text = title + ' ' + summary
    sector = _sector(title or lead) or _sector(summary)
    amounts = _amounts(title)
    years = frozenset(re.findall(r'(?<!\d)20\d\d(?!\d)', title))
    speakers = _names(title) or _names(lead)
    roles = _leaders(title) or _leaders(lead)
    if sector and has(VIEW, text):
        roles |= reports._hits(title, RESEARCH)
        if not amounts:
            amounts = _amounts(summary)
        if (speakers or roles) and len(amounts) == 1:
            return Claim(OUTLOOK, sector, frozenset(speakers), frozenset(roles), frozenset(amounts), years)
    elif sector and sector != 'stable' and _all(title, MARKET, GROWTH):
        if _sector(lead) == sector and len(_amounts(lead)) == 1:
            amounts |= _amounts(lead)
        if amounts:
            return Claim(SIZE, sector, frozenset(), frozenset(), frozenset(amounts), years)
    if len(speakers) == 1 and has(SPEECH, text):
        # A specific protocol mechanism, not every view on the same network.
        if _all(text, reports.NETWORKS[1],
                r'채굴\s*난이도|난이도\s*(?:조정|재설정)|\b(?:mining difficulty|difficulty (?:adjustment|retarget)\w*)\b'):
            return Claim(EXPLANATION, 'btc-mining-difficulty', frozenset(speakers), frozenset(), frozenset(), years)
    return None
