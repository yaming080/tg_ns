"""Additional team coverage. A matching headline only starts source review."""
from datetime import datetime, timezone
from functools import lru_cache
import re

from news_dec26_scope import _all

ENABLED_AT = datetime(2026, 12, 26, 20, 38, 56, tzinfo=timezone.utc)
WALLET = '지갑 기술의 실제 메인넷 거래 실증'
EQUITIES = '토큰화 주식 시장의 기간별 실측 성장'
REACTION = '실명 주요 인물의 디지털자산 관련 발언·반응'

# Names identify a possible speaker, never evidence of an endorsement or office.
# The same aliases drive mention matching and the Korean caption tags.
PEOPLE = {
    '매트콜': ('Matt Cole', '매트 콜', '맷 콜'),
    '짐크레이머': ('Jim Cramer', '짐 크레이머', '짐 크래머', 'Cramer', '크레이머'),
    '저스틴선': ('Justin Sun', '저스틴 선', '저스틴 썬'),
    '브래드갈링하우스': ('Brad Garlinghouse', '브래드 갈링하우스', '갈링하우스', 'Garlinghouse'),
    '일론머스크': ('Elon Musk', '일론 머스크', '엘론 머스크', '머스크', 'Musk'),
    '리처드텅': ('Richard Teng', '리처드 텅', '리처드 텡', '리차드 텅', '리차드 텡', '리처드 탱'),
    '마이클세일러': ('Michael Saylor', '마이클 세일러', 'Saylor'),
    '비탈릭부테린': ('Vitalik Buterin', '비탈릭 부테린', '비탈릭', 'Vitalik'),
    '창펑자오': ('Changpeng Zhao', '창펑 자오', '자오 창펑', 'CZ'),
    '브라이언암스트롱': ('Brian Armstrong', '브라이언 암스트롱'),
    '래리핑크': ('Larry Fink', '래리 핑크'),
    '캐시우드': ('Cathie Wood', '캐시 우드'),
    '아서헤이즈': ('Arthur Hayes', '아서 헤이즈'),
    '톰리': ('Tom Lee', '톰 리'),
    '데이비드슈워츠': ('David Schwartz', '데이비드 슈워츠'),
    '찰스호스킨슨': ('Charles Hoskinson', '찰스 호스킨슨'),
    '아담백': ('Adam Back', '아담 백'),
    '마이크노보그라츠': ('Mike Novogratz', '마이크 노보그라츠', '마이클 노보그라츠'),
    '앤서니스카라무치': ('Anthony Scaramucci', '앤서니 스카라무치'),
    '주리엔팀머': ('Jurrien Timmer', '주리엔 팀머', '주리엔 티머'),
    '팀드레이퍼': ('Tim Draper', '팀 드레이퍼'),
    '데이브리플리': ('Dave Ripley', '데이브 리플리', '데이비드 리플리'),
}
FIRMS = {
    '스트라이브': ('Strive', '스트라이브'), '리플': ('Ripple', '리플'),
    '바이낸스': ('Binance', '바이낸스'), '코인베이스': ('Coinbase', '코인베이스'),
    '블랙록': ('BlackRock', '블랙록'), '테슬라': ('Tesla', '테슬라'),
    '스트래티지': ('Strategy', 'MicroStrategy', '스트래티지', '스트레티지', '마이크로스트래티지'),
    '비트마인': ('Bitmine', '비트마인'), '갤럭시디지털': ('Galaxy Digital', '갤럭시 디지털'),
    '서클': ('Circle', '서클'), '테더': ('Tether', '테더'), '크라켄': ('Kraken', '크라켄'),
}


def _aliases(groups):
    return {label: re.compile('|'.join(
        (r'(?<![a-z0-9])' + re.escape(alias) + r'(?![a-z0-9])') if alias.isascii() else
        r'(?<![가-힣])' + re.escape(alias).replace(r'\ ', r'\s*')
        for alias in names), re.I) for label, names in groups.items()}


_NAMES = _aliases(PEOPLE)
_FIRMS = _aliases(FIRMS)
ROLE = r'최고경영자|최고기술책임자|대표이사|대표|창업자|설립자|회장|(?<![a-z])(?:CEO|CTO|founder|chairman|chief executive)(?![a-z])'
CRYPTO = (r'비트코인|암호화폐|가상자산|탈중앙화|디지털\s*자산|블록체인|토큰화|스테이블코인|가상화폐|이더리움|알트코인|카르다노|엑스알피|트론|스텔라|리플레저|'
          r'\b(?:BTC|bitcoin|ETH|ethereum|XRPL?|ADA|cardano|XLM|TRX|Tron|BNB|BCH|SHIB|USDT|USDC|stablecoins?|crypto(?:currenc(?:y|ies)|assets?)?|altcoins?|blockchain|decentrali[sz]ation|tokeni[sz]ation|digital assets?)(?![a-z0-9])')
SPEECH = (r'말했|밝혔|전했|진단|강조|일축|선호|촉구|지적|옹호|주목|지목|조언|예상|소신|답변|평가|언급|발언|설명|주장|경고|반박|환영|지지|비판|반응|논평|우려|분석을\s*내놨|내다봤|덧붙였|답했|'
          r'\b(?:says?|said|told|calls?|called|backs|respond\w*|react\w*|warn\w*|defend\w*|argue\w*|dismiss\w*|criticiz\w*|welcom\w*|explains?|believes?|weighs in|comments? on|wrote)\b')
REPORTED = (r'말했|밝혔|전했|(?:강조|반박|설명|비판|경고|주장|평가|지적|일축|선호|촉구|옹호|지지|환영|답변|언급|분석|조언|진단|전망|표명|논평|반응|공개|답|시사)(?:했|한|하며|했다|해|함)|'
            r'(?:분석|평가|견해|전망)(?:을|를)\s*(?:내놨|내놓|내렸|밝혔)|내다봤|덧붙였|라고\s*썼|글을\s*올렸|입장을\s*냈|'
            r'\b(?:says?|said|told|calls?|called|backs|respond\w*|react\w*|warn\w*|defend\w*|argue\w*|dismiss\w*|criticiz\w*|welcom\w*|explain\w*|believe\w*|praise\w*|weighs in|comments? on|wrote|noted|added|suggested|stated|stressed)\b')
BUY = r'매수\s*(?:기회|적기)|살\s*기회|\b(?:buying opportunity|opportunity to buy|time to buy)\b'
CONTEXT = r'장기|유동성|통화정책|인플레이션|금리|채택|공급|제도화|기술적|보안|양자|거시|\b(?:long.term|liquidity|inflation|monetary|rates?|adoption|supply|macro|security|quantum)\b'
SALES = (r'매수하라|매수해야|매수\s*(?:추천|신호|권유|권고)|매수할\s*것을\s*권|지금\s*사라|사야\s*한다|수익\s*보장|매입\s*권유|추천주|추천\s*코인|매수\s*목록|'
         r'\b(?:buy now|must buy|should buy|coins? to buy|buy signal|guaranteed returns?|buy this|best coins?)\b')
NOISE = (r'미확인|루머|소문|사칭|협찬|에어드롭|증정|홍보|광고|이벤트\s*참여|사전판매|모음|브리핑|시황|목표가|가격\s*(?:예측|전망)|'
         r'지지선|저항선|차트|급등주|상한가|고래|청산|거래량|[?？]|\b(?:unverified|unconfirmed|rumou?rs?|fake|presale|'
         r'airdrop|sponsored|giveaway|roundup|price (?:target|prediction|analysis)|technical analysis|chart|whale|liquidations?|trading volume)\b')
NETWORKS = (r'이더리움|\b(?:ETH|ethereum)\b', r'비트코인|\b(?:BTC|bitcoin)\b',
            r'엑스알피|\bXRPL?\b', r'트론|\b(?:TRX|Tron)\b', r'카르다노|\b(?:ADA|cardano)\b')
TECH = r'다중\s*서명|계정\s*추상화|패스키|\b(?:multi[ -]?sig(?:nature)?|passkey|account abstraction)\b|양자\s*내성|양자\s*저항|포스트\s*퀀텀|\b(?:post[ -]?quantum|quantum[ -]?(?:safe|resistant|secure|proof)|PQC)\b'
TX = r'거래|송금|전송|\b(?:transaction|transfer|payment)s?\b'
DONE = r'완료|성공|실행|성사|\b(?:complet\w*|succeed\w*|successful\w*|execut\w*|perform\w*|conduct\w*|signs?|signed)\b'
SETTLED = (r'(?:거래|송금|전송)[^.!?\n]{0,35}(?:(?:완료|성공|실행|성사)(?:했|하였|한|됐|되었|된)|성공적으로\s*이뤄)|'
           r'\b(?:completed|executed|performed|conducted|successful(?:ly)?)\b[^.!?\n]{0,90}\b(?:transaction|transfer|payment)s?\b|'
           r'\b(?:transaction|transfer|payment)s?\b[^.!?\n]{0,45}\b(?:was completed|was executed|succeeded|was successful)\b')
TOKEN_STOCK = r'토큰화(?:된)?\s*(?:미국\s*)?주식|주식\s*토큰화|\btokeni[sz]ed (?:U\.?S\.? )?(?:stocks?|equities|shares?)\b'
PERIOD = (r'올(?:해|들어)|연초|연간|년간|상반기|하반기|분기|전년|지난\s*\d+\s*개월|20\d\d년|'
          r'\b(?:YTD|this year|year.to.date|year.over.year|annual\w*|quarter\w*|Q[1-4]|months?|20\d\d)\b')
GROWTH = r'성장|증가|확대|넘어|돌파|급증|늘어|\b(?:grew|grown?|grows|growth|increase\w*|surpass\w*|expand\w*|surge\w*|hit[s]?|reach\w*|doubl\w*|tripl\w*|\w+fold)\b'
SCALE = r'\d[\d,.]*\s*(?:배|%|[xX]\b|억|조)|\$\s*\d|\b(?:million|billion|trillion|doubl\w*|tripl\w*|\w+fold)\b'
CAP = r'시가\s*총액|시총|시장\s*규모|발행\s*잔액|\b(?:market (?:size|cap\w*|value)|outstanding value)\b'
SOURCE = r'인용|따르면|집계|보고서|데이터|발표|통계|자료|\b(?:according to|reported|report|data|figures|research|estimates from)\b'


def _hits(text, table):
    return {label for label, pattern in table.items() if pattern.search(text)}


def _leaders(text):
    # Bind the office to its organization instead of treating any mention of
    # "strategy" in a story about an unrelated CEO as the speaker.
    return {label for label, pattern in _FIRMS.items() for firm in pattern.finditer(text)
            if re.search(r'^(?:의|[’\x27]s)?\s*(?:공동\s*|co[- ])?(?:' + ROLE + r')', text[firm.end():], re.I)
            or re.search(r'(?:' + ROLE + r')\s+(?:of|at)\s+$', text[:firm.start()], re.I)
            or re.search(r'^(?:의)?\s*(?:[가-힣]{1,6}\s+[가-힣]{1,6}|[가-힣]{2,6}|[A-Z][a-z]+ [A-Z][a-z]+)\s+(?:공동\s*|co[- ])?(?:' + ROLE + r')', text[firm.end():])}


def _office_names(title, sentence):
    """Bind names to the reported employer and office, not to a byline or another speaker."""
    people = set()
    role = r'(?i:(?:공동\s*|co[- ])?(?:' + ROLE + r'))'
    person = r'([A-Z][a-z]{1,20} [A-Z][a-z]{1,24}|[가-힣]{2,5}\s+[가-힣]{1,6})'
    for label in _leaders(title):
        for firm in _FIRMS[label].finditer(sentence):
            before, after = sentence[:firm.start()], sentence[firm.end():]
            matches = [
                re.match(r'^(?:의|[’\x27]s)?\s*' + role + r'\s+' + person + r'(?=[, :]|$)', after),
                re.match(r'^(?:의)?\s+' + person + r'\s+' + role, after),
                re.search(person + r',?\s+' + role + r'\s+(?:of|at)\s+$', before),
            ]
            if re.match(r'^(?:의|[’\x27]s)?\s*' + role, after):
                matches.append(re.search(r'(?:^|[,=]\s*|따르면\s+|인터뷰에서\s+)' + person + r',?\s+$', before))
                for name, pattern in _NAMES.items():
                    if any(not before[m.end():].strip(' ,') for m in pattern.finditer(before)):
                        people.add(name)
            for match in filter(None, matches):
                value = match.group(1)
                if re.search(r'회사의|업체|익명|거래소|관계자|업계|행사|대변인|인터뷰|전문가|기자|지난|올해|오늘|현지|에서|하는|따르면|회사|최고|공동|대형|글로벌|크립토|암호화폐|가상자산|비트코인|대표|임원|Unknown|Chief Executive', value):
                    continue
                people.update(_hits(value, _NAMES) or [value.replace(' ', '')])
    return people


@lru_cache(maxsize=2048)
def scope(title):
    if not title or re.search(NOISE + '|' + SALES, title, re.I):
        return ''
    if _all(title, TECH, TX, DONE) and any(re.search(n, title, re.I) for n in NETWORKS):
        if not re.search(r'계획|예정|전망|실패|시험망|테스트넷|\b(?:testnet|plans?|could|may|will|fails?)\b', title, re.I):
            return WALLET
    if _all(title, TOKEN_STOCK, PERIOD, SCALE, GROWTH):
        if not re.search(r'종목|주가|가격|수익률|전망|예상|예측|가능성|하루|24시간|\b(?:forecast|prediction|price|return[s]?|could|expected|may|will|daily)\b', title, re.I):
            return EQUITIES
    if not _all(title, CRYPTO, SPEECH + '|' + BUY + r'|["“‘]|\x27[^\x27]*[가-힣][^\x27]*\x27|견해|인터뷰|전망|평했다|긍정|부정|입장'):
        return ''
    if re.search(r'급등|폭락|급락|이동평균|지표|매집|보유량|매수량|순매수|매도량|익명|\$\s*\d|\d\s*(?:%|배|만?\s*달러)|'
                 r'\b(?:anonymous|unnamed|rally|rallies|crash\w*|moving average|RSI|MACD)\b', title, re.I):
        return ''
    if _hits(title, _NAMES) or _leaders(title):
        return REACTION
    return ''


def same_speaker(title, text):
    named = _hits(title, _NAMES)
    if named:
        return bool(named & _hits(text, _NAMES))
    return bool(_leaders(title) & _leaders(text))


def office_review(title):
    """Role-only titles require an identity from the original article."""
    return bool(_NAMES['데이브리플리'].search(title) or (_leaders(title) and not _hits(title, _NAMES)))


def evidence_reason(kind, title, body):
    if kind == WALLET:
        if not (_all(body, TECH, TX, SETTLED, r'메인넷|실제\s*네트워크|\b(?:mainnet|main network|live network)\b',
                     r'지갑|\bwallets?\b') and any(_all(title, n) and _all(body, n) for n in NETWORKS)):
            return '지갑 거래의 실제 네트워크·완료 근거 부족'
        if re.search(r'메인넷.{0,24}(?:실패|예정|미완료)|테스트넷에서만|(?:완료|성공|실행)(?:하지\s*(?:못|않)|한\s*(?:적|사실)[이가은는]?\s*없)|\b(?:testnet only|not (?:yet )?on mainnet|not (?:yet )?(?:completed|executed|successful))\b', body, re.I):
            return '실제 거래 완료 미확인'
    if kind == EQUITIES:
        if not _all(body, TOKEN_STOCK, PERIOD, CAP, SCALE, GROWTH, SOURCE,
                    r'\d[\d,.]*\s*(?:억|조|만\s*달러|million|billion|trillion)|\$\s*\d'):
            return '토큰화 주식 시장의 실제 기간·규모·집계 출처 부족'
        if not re.search(r'증가했|급증한|성장했|커졌|늘었|돌파했|기록했|증가한|성장한|확대됐|늘어난|'
                         r'\b(?:grew|grown|rose|increased|doubled|tripled|reached|surged|expanded|passed)\b', body, re.I):
            return '시장 성장 실적 미확인'
    if kind == REACTION:
        if not re.search(CRYPTO, body, re.I):
            return '원문에 디지털자산 관련 발언 없음'
        attributed = ' '.join(part for part in re.split(r'(?<=[.!?])\s+|\n+', body)
                              if re.search(REPORTED, part, re.I) and same_speaker(title, part))
        if not attributed:
            return '발언자 또는 실제 발언 확인 불가'
        if not _hits(title, _NAMES) and not _office_names(title, attributed):
            return '직함만 등장하고 실명 미확인'
        if re.search(BUY, title, re.I) and not _all(body, BUY, CONTEXT):
            return '매수 기회 발언의 근거·맥락 부족'
        if re.search(SALES + r'|발언.{0,6}(?:조작|사칭|허위)|\b(?:fabricated quote|fake endorsement)\b', body, re.I):
            return '홍보성 권유 또는 허위 인용'
    return ''


def caption_reason(kind, title, summary, body=''):
    if kind != REACTION:
        return ''
    if body and not _hits(title, _NAMES):
        names = _office_names(title, body)
        known = names & _NAMES.keys()
        mentioned = _hits(summary.replace('#', ''), _NAMES)
        # A company and confirmed office remain valid short attribution.
        # An explicit name must not be borrowed from another quote.
        if known and mentioned and not (known & mentioned):
            return '원문에서 확인한 발언자 이름 대조 필요'
    if not same_speaker(title, summary) or not re.search(
            REPORTED + r'|밝힘|전함|말함|발표함|내다봄|라고\s*봄|라고\s*함|입장을\s*냄|우려를\s*나타냄|(?:다고|라고)\s*(?:평가|설명|강조|전망)(?:\s|$)', summary, re.I):
        return '발언자와 의견 귀속이 빠진 요약'
    if re.search(SALES + r'|목표가|수익률|가격\s*(?:전망|목표|예상)|\d[\d,.]*\s*만?\s*달러.{0,10}(?:돌파할|도달할|오를)', summary, re.I):
        return '직접 투자 권유 또는 가격 목표'
    if re.search(BUY, title + ' ' + summary, re.I) and not _all(summary, BUY, CONTEXT):
        return '발언 배경이 빠진 매수 문구'
    return ''


def announcement(title):
    """Same subject AND the same distinctive action, within the caller's 72 hours."""
    if re.search(r'철회|입장\s*변경|정정|부인|반박|번복|정식\s*출시|추가\s*지원|확대\s*적용|'
                 r'\b(?:denies|walks back|reverses|rejects|debunks|updated|launches|expands)\b', title, re.I):
        return None
    if _all(title, r'크라켄|Kraken|Dave Ripley|데이브\s*리플리', r'스테이블코인|stablecoins?',
            r'월가|월스트리트|Wall Street', r'블록체인|blockchains?', r'바꿨|바꾸|달라|chang\w*|reshap\w*'):
        return REACTION, 'kraken', 'stablecoins-wall-street'
    if _all(title, TECH, TX, DONE) and re.search(r'양자|quantum|\bPQC\b', title, re.I):
        brands = ('탠젬|탱젬|Tangem', r'트레저|\bTrezor\b', r'레저\s*지갑|\bLedger wallet\b')
        providers = [b for b in brands if re.search(b, title, re.I)]
        networks = [n for n in NETWORKS if re.search(n, title, re.I)]
        if len(providers) == len(networks) == 1 and not re.search(r'테스트넷|testnet|계획|예정|실패', title, re.I):
            return WALLET, providers[0], networks[0]
    if _all(title, TOKEN_STOCK, r'올해|올들어|연초|this year|year.to.date|\bYTD\b', GROWTH):
        factor = re.search(r'(?<![\d.])(\d+(?:\.\d+)?)\s*(?:배|x\b)', title, re.I)
        if factor and not re.search(r'전망|예상|거래량|forecast|volume', title, re.I):
            return EQUITIES, 'ytd', factor[1]
    if _all(title, NETWORKS[1], BUY, r'역대|사상|역사상|in history|best ever|of all time'):
        # Match organization + executive (including a role-only headline), or
        # the same named individual. Do not group all responses about one coin.
        firms = _leaders(title)
        if len(firms) == 1:
            return REACTION, 'btc-historic-opportunity', next(iter(firms))
        speakers = _hits(title, _NAMES)
        if len(speakers) == 1:
            return REACTION, 'btc-historic-opportunity', next(iter(speakers))
    return None


NOTES = {
    WALLET: '지갑 업체·기술·대상 네트워크와 실제 거래 완료 사실을 확인한다. 메인넷 실증과 전면 상용화를 구분한다. 체인 전체의 보안 보장을 주장하지 않는다.',
    EQUITIES: '토큰화 주식 전체 시장의 실제 성장 수치와 비교 기간, 집계 출처를 확인한다. 시가총액·발행 잔액과 개별 주가·수익률을 구분한다. 몇 배가 됐는지와 증가율을 혼동하지 않는다. 전망은 생략한다.',
    REACTION: '영향력 있는 실명 인사의 디지털자산 관련 반응 자체를 심사한다. 원문에 나온 주체·시점·조건·이유를 보존한다. 제목에 실명이 있으면 그 이름을, 기관과 직함만 있으면 해당 기관과 직함 및 원문에서 확인된 실명을 첫 문장에 쓰고 평가함·밝힘 등으로 귀속한다. 매수 기회라는 견해는 조건과 근거를 함께 밝히고 독자에게 매수를 권하지 않는다. 차트는 배경이면 생략한다. 사칭·가격 목표·맥락 없는 한마디·재탕은 제외한다. 과거 인터뷰의 발언일과 기사 날짜를 구분하고 새 발언으로 바꾸지 않는다.',
}
