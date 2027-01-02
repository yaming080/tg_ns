"""Concrete policy steps, official releases and on-chain decisions, in Korean and English."""
from datetime import datetime, timezone
from decimal import Decimal
from typing import NamedTuple
from functools import lru_cache
import re

from news_coverage import coverage_scope
from news_dec26_scope import ASSET, _all
import news_exchange_events as industry
import news_industry_evidence as insights
import news_public_reports as public
import news_digital_policy as digital
import news_team_reports as reports
import news_verified_events as verified
import news_world_policy as world
import news_finance_events as finance
import news_security_reports as security
import news_official_updates as updates
import news_event_evidence as evidence

ROLLOUT = (updates.NOTES.keys() | verified.NOTES.keys() | insights.NOTES.keys() | public.NOTES.keys()
           | digital.NOTES.keys() | world.NOTES.keys() | finance.NOTES.keys() | security.NOTES.keys())

ENABLED_AT = datetime(2026, 12, 25, 22, 0, tzinfo=timezone.utc)

BILL = '디지털자산 법안 재발의 절차'
PRICES = '공표된 물가지표'
PAYMENTS = '스테이블코인 결제 제도·실증'
VOTE = '주요 네트워크 거버넌스 안건·투표'
CLOSURE = '가상자산 ETF 운용 종료 결정'
NOTICE = '지갑 서비스의 이용자 정보 유출 공지'
GUARANTEE = '한국 전세대출 보증 기준 변경'
CORRECTION = '기관의 기존 시장 판단 명시적 철회'

NOISE = (r'루머|의혹|설문|미확인|사칭|협찬|가입\s*유도|모음|추천|시황|주가|코스피|증시|장중|'
         r'급등|급락|수익률|목표가|에어드롭|[?？]|투자\s*전략|매매|차트|매수|매도|'
         r'\b(?:unconfirmed|rumou?rs?|giveaway|airdrop|sponsored|advertorial|presale|'
         r'roundup|how to|prediction|price target|stocks?|rally|surges?|crash|could|might)\b')
DIGITAL = ASSET + r'|블록체인|\bblockchain\b|스테이블코인|stablecoins?'
LAW = r'법안|법률안|보호법|규제법|기본법|법\s*재발의|입법|\b(?:bill|act|legislation|BRCA)\b'
RETURN = r'재\s*(?:발의|제출|상정|추진)|다시\s*발의|\b(?:reviv(?:e[ds]?|ing)|re-?(?:introduc|fil|submit|tabl)\w*|bring\w* back)\b'
LEGISLATOR = r'의원|하원|상원|국회|의회|입법자|\b(?:congress\w*|representative|rep|senat\w*|lawmakers?|house|parliament)\b'
STABLE = r'스테이블\s*코인|\bstablecoins?\b'
PAY = r'결제|해외\s*송금|국경\s*간|무역\s*대금|정산|\b(?:payments?|settlements?|remittances?|cross.border)\b'
PLAN = (r'제도화|법\s*개정|제도\s*정비|실증|시범\s*(?:결제|사업|운영|도입)|시험|테스트|'
        r'\b(?:sets? (?:a )?(?:20\d\d )?(?:target|deadline)|framework|legislation|payment rules|pilots?|trial|tests?|tested|testing)\b')
AUTH = r'정부|당국|위원회|의회|기재부|재경부|기획재정부|재정경제부|금융위|국회|government|ministry|authority|regulator|parliament'
PILOT = r'실증|시범|시험|테스트|\b(?:pilots?|trial|tests?|tested|testing)\b'
NETWORKS = (
    r'카르다노|카다노|에이다|\b(?:Cardano|ADA)\b',
    r'이더리움(?!\s*클래식)|\bEthereum\b(?! Classic)',
    r'스텔라|\bStellar\b', r'리플|엑스알피레저|\b(?:XRPL|XRP Ledger|Ripple)\b',
    r'트론|\bTron\b', r'비트코인(?!\s*캐시)|\bBitcoin\b(?! Cash)',
    r'시바리움|\bShibarium\b', r'BNB\s*체인|\bBNB Chain\b', r'플레어 네트워크|\bFlare Network\b',
)
NETWORK = '|'.join(NETWORKS)
GOV = r'거버넌스|헌법|의결권|검증자|유효성\s*검사자|프로토콜|governance|constitution|protocol|validators?'
BALLOT = r'투표|표결|개정안|가결|부결|부의|\b(?:vote[ds]?|voting|ballot|amendment|ratif\w*)\b'
AGENDA = r'업그레이드|개편|개정|매개변수|설정|수수료|변경|하드포크|upgrade|parameter|setting|amendment|hard fork|proposal|reform'
BALLOT_STEP = (r'시작|개시|제출|상정|종료|승인|마감|가결|부결|투표를?\s*(?:요청|진행|실시)|'
               r'open(?:ed|s)?|begin[s]?|began|start\w*|submit\w*|approv\w*|reject\w*|passed|cast their votes|deadline')
ETF = r'상장지수펀드|ETF'
FUND_END = r'상장\s*폐지|운용\s*종료|상품\s*폐지|펀드\s*청산|거래\s*종료|\b(?:clos(?:e[sd]?|ing|ures?)|liquidat\w*|shut\w* down|delist\w*|wind\w* down)\b'
FUND_HOUSE = r'운용사|자산운용|21셰어스?|프로셰어스?|피델리티|블랙록|\b(?:21Shares|ProShares|BlackRock|VanEck|Fidelity|Bitwise|Grayscale|issuer|asset manager)\b'
EXPOSURE = r'정보\s*(?:유출|노출)|데이터\s*(?:유출|침해)|data (?:leak|breach|exposure)|personal (?:information|details)|unauthori[sz]ed access'
PROVIDER = r'월렛커넥트|메타마스크|트러스트월렛|지갑\s*(?:서비스|업체)|WalletConnect|MetaMask|Trust Wallet|wallet provider'
DISCLOSURE = r'공지|공개|발표|확인|경고|밝혔|통지|\b(?:reports?|reported|confirm\w*|disclos\w*|warn\w*|notifi\w*)\b'
INSTITUTION = r'피델리티|갤럭시\s*디지털|블랙록|JP모건|스탠다드차타드|Fidelity|Galaxy Digital|BlackRock|JPMorgan|Standard Chartered'
RETRACT = r'철회|번복|오판|잘못\s*(?:짚|봤|판단)|틀렸|walks? back|retract\w*|got .{1,60}wrong|was wrong|misjudged|withdr[ae]w\w*'

# Compare the same jurisdiction in both languages. A Tokyo release must not be
# turned into a Japanese national statistic even when the values coincide.
REGIONS = (
    r'도쿄|\bTokyo\b', r'일본|(?:^|\s)日(?=[,\s])|\bJapan(?:ese)?\b',
    r'미국|(?:^|\s)美(?=[,\s])|\b(?:US|U\.S|United States|American)\b',
    r'영국|(?:^|\s)英(?=[,\s])|\b(?:UK|U\.K|Britain|British)\b',
    r'유로존|\b(?:Euro ?Area|Eurozone)\b', r'독일|\bGerman[y]?\b',
    r'중국|(?:^|\s)中(?=[,\s])|\bChin(?:a|ese)\b',
    r'캐나다|\bCanad(?:a|ian)\b', r'호주|\bAustralia[n]?\b',
)
REGION = '|'.join(REGIONS)
INDEX = r'근원\s*물가|소비자\s*물가|생산자\s*물가|\b(?:CPI|PPI|HICP|consumer prices?|producer prices?)\b'
RELEASE = r'상승|하락|둔화|유지|집계|기록|발표|확정|잠정|속보치|\b(?:rose|fell|risen|increased|slowed|accelerated|reported|held|came in|climbed|edged|up|down)\b'
SPECULATION = r'전망|예상|관측|가능성|예측|추정|전문가|컨센서스|forecast|expect|estimat|likely|consensus|\b(?:will|may|seen|projected)\b'
PERCENT = re.compile(r'(?<![\d.])(\d+(?:\.\d+)?)\s*%(?![pP]|포인트)')


FUTURE_RELEASE = (SPECULATION + r'|앞두|오는\s*\d+일|발표\s*전|유력|듯|[할될]까|[할될을]\s*(?:것|수도|수\s*있)|'
                  r'오를|내릴|올랐을|보인다|ahead of|next month|set to|to (?:rise|fall|increase|drop)')
UP = r'상승|올라|올랐|오르며|\b(?:rose|rises|risen|increased|climbed|up)\b'
DOWN = r'하락|내려|내렸|\b(?:fell|falls|dropped|declined|down)\b'
CORE = r'근원|\bcore\b|신선식품.{0,8}제외|excluding fresh food'
PRODUCER = r'생산자\s*물가|PPI|producer price'


ANNUAL = r'전년|작년|지난해|1년\s*전|year.on.year|year.earlier|last year|\byoy\b|annual(?:ly)?'
MONTHLY = r'전월|지난달|한\s*달\s*전|month.on.month|from .{1,12} month|\bmom\b'
CALENDAR = r'\b(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:tember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\b'
MONTH_NAMES = 'jan feb mar apr may jun jul aug sep oct nov dec'.split()


def release_month(part):
    # Publication dates such as "12월 25일" are not the reference month.
    match = re.search(r'(?<!\d)(1[0-2]|0?[1-9])월(?!\s*\d+\s*일)', part)
    if match:
        return int(match[1])
    match = re.search(CALENDAR + r'(?!\.?\s+\d{1,2}\b)', part)
    return MONTH_NAMES.index(match[0][:3].lower()) + 1 if match else None


class Release(NamedTuple):
    value: Decimal
    core: bool
    producer: bool
    direction: str
    region: str
    basis: str
    month: int | None

    def agrees(self, other):
        return (self.value == other.value and self.core == other.core and self.producer == other.producer
                and all(not left or not right or left == right for left, right in (
                    (self.direction, other.direction), (self.region, other.region),
                    (self.basis, other.basis), (self.month, other.month))))


def price_fact(text):
    """Keep the observed value and its qualifiers in the same clause."""
    text = re.sub(r'\bU\.([SK])\.', r'U\1', text)
    for part in re.split(r'…+|[;。!?]|\.(?=\s|$)|\n', text):
        # Keep the actual print in "rose 3.1%, beating expectations". An
        # estimate *before* the number must still fail the prediction check.
        part = re.split(r',\s*(?:(?:시장|전문가)\s*)?(?:예상치|전망치)|'
                        r'(?<=상승해)\s*(?:시장\s*)?예상치|(?<=하락해)\s*(?:시장\s*)?예상치|'
                        r',\s*(?:beating|below|above) (?:the )?(?:consensus|expectations)', part, maxsplit=1, flags=re.I)[0]
        observed = re.sub(r'\b(?:in|for) May\b|\bMay (?=(?:core )?(?:CPI|PPI|consumer prices|producer prices))', '', part)
        if re.search(FUTURE_RELEASE, observed, re.I) or not _all(part, INDEX, RELEASE + '|' + UP + '|' + DOWN):
            continue
        # Do not attribute a later policy rate or another index to this release.
        value = PERCENT.search(part)
        if not value or not re.search(INDEX, part[:value.start()], re.I):
            continue
        core = bool(re.search(CORE, part, re.I))
        producer = bool(re.search(PRODUCER, part, re.I))
        direction = 'up' if re.search(UP, part, re.I) else ''
        if re.search(DOWN, part, re.I) or part[:value.start()].endswith(('-', '−')):
            direction = 'down'
        basis = 'yoy' if re.search(ANNUAL, part, re.I) else 'mom' if re.search(MONTHLY, part, re.I) else ''
        region = next((p for p in REGIONS if re.search(p, part, re.I)), '')
        yield Release(Decimal(value[1]), core, producer, direction, region, basis, release_month(part))


def same_release(title, body):
    return any(observed.basis and headline.agrees(observed)
               for headline in price_fact(title) for observed in price_fact(body))


@lru_cache(maxsize=2048)
def scope(title):
    update = updates.scope(title)
    if update:
        return update
    international = world.scope(title)
    if international:
        return international
    # Existing categories keep their own source requirements and release dates.
    prior = _existing_scope(title)
    if prior:
        return prior
    official = verified.scope(title) or insights.scope(title) or public.scope(title) or digital.scope(title)
    # Existing routes keep their original evidence requirements and dates.
    candidate = official or finance.scope(title) or security.scope(title) or evidence.scope(title)
    return candidate if candidate and not coverage_scope({'title': title}) else ''


def _existing_scope(title):
    # Named views can contain "매수" or "could". Only the narrowly
    # attributed category may handle that language ahead of the policy filter.
    report = reports.scope(title)
    # Preserve the existing, more specific team routes and their own proof rules.
    if report and not coverage_scope({'title': title}):
        return report
    if not title or re.search(NOISE, title, re.I):
        return ''
    if _all(title, REGION, INDEX) and not re.search(
            r'비트코인|코인|가상자산|환율|선물|마감|가격|국채|증권|채권|\b(?:crypto|bitcoin|BTC|yields?|futures|market)\b', title, re.I):
        if any(price_fact(title)):
            return PRICES
    # A legislator's announced intention is a reportable step, even before filing.
    assessment = re.sub(r'\bwill (?=re-?(?:introduce|file|submit)\b)', '', title, flags=re.I)
    if re.search(SPECULATION, assessment, re.I) and not re.search(RETRACT, title, re.I):
        return ''
    industry_kind = industry.scope(title)
    if industry_kind:
        return industry_kind
    if _all(title, DIGITAL + r'|\bBRCA\b', LAW, RETURN):
        return BILL
    if _all(title, STABLE, PAY, PLAN):
        return PAYMENTS
    if _all(title, NETWORK, GOV, AGENDA, BALLOT + r'|개편\s*추진|제안서\s*제출'):
        return VOTE
    if _all(title, DIGITAL + r'|이더리움|ethereum|\b(?:BTC|ETH|XRP)\b', ETF, FUND_HOUSE,
            FUND_END + r'|\bpull[s]?\b.{0,45}ETFs? from') and not re.search(
            r'유입|유출|거래량|유동성|실적|주간|순자산|마감|inflows?|outflows?|weekly|volume|positions?|closes? (?:up|down|higher|lower|flat|in the|at|week|(?:mon|tues|wednes|thurs|fri)day)', title, re.I):
        return CLOSURE
    if _all(title, PROVIDER, EXPOSURE, DISCLOSURE):
        return NOTICE
    if _all(title, r'전세\s*(?:자금\s*)?대출', r'실거주|비거주|보증\s*(?:한도|대상|기준)', r'제한|변경|시행|확대|강화|조인다|축소|완화',
            r'새해부터|내년부터|다음\s*달|\d+월|금융위|주택금융공사|정부') and not re.search(
            r'특판|비교|금리|팁|노하우|절세|개별|추천|부동산\s*시세|상담|꿀팁', title):
        return GUARANTEE
    if _all(title, INSTITUTION, r'비트코인|\b(?:Bitcoin|BTC)\b', r'저점|약세장|약세\s*종료|bear market|bottom call', RETRACT):
        return CORRECTION
    return ''


PROOF = {
    **industry.PROOF,
    BILL: (DIGITAL, LAW, LEGISLATOR, RETURN),
    PAYMENTS: (STABLE, PAY),
    VOTE: (NETWORK, GOV, BALLOT, AGENDA, BALLOT_STEP),
    PRICES: (REGION, INDEX, ANNUAL + '|' + MONTHLY),
    CLOSURE: (FUND_HOUSE, ETF, FUND_END, r'공시|거래\s*종료|상장\s*폐지|청산일|최종\s*거래일|stop trading|cease trading|last day|trading end|final trading|last trading|liquidation date|liquidated on'),
    NOTICE: (PROVIDER, EXPOSURE, DISCLOSURE, r'고객|이용자|개인정보|사용자|users?|customers?|client'),
    GUARANTEE: (r'금융위|금융당국|국토부|국토교통부|주택금융공사|금융감독원', r'전세\s*(?:자금\s*)?대출', r'보증', r'적용|시행|확대|변경|제한', r'\d+월\s*\d+일|시행일'),
    CORRECTION: (INSTITUTION, r'비트코인|\b(?:Bitcoin|BTC)\b', r'저점|약세장|bear market|bottom', RETRACT),
}


def evidence_reason(kind, story):
    body = (story.get('article_text') or '').strip()
    title = story.get('title') or ''
    if story.get('_source_kind') in ('title_only', 'rss_description') or (not body and 'article_text' in story):
        return f'{kind} 원문 미확보'
    if not body:
        return ''  # Feed pass only. The enriched pass below must still succeed.
    missing = f'{kind} 원문에서 주체·조치 확인 불가'
    if body == title:
        return missing
    if kind in updates.NOTES:
        return updates.evidence_reason(kind, title, body)
    if kind in security.NOTES:
        return security.evidence_reason(kind, title, body)
    if kind in finance.NOTES:
        return finance.evidence_reason(kind, title, body)
    if kind in world.NOTES:
        return world.evidence_reason(kind, title, body)
    if kind in verified.NOTES:
        return verified.evidence_reason(kind, title, body)
    if kind in insights.NOTES:
        return insights.evidence_reason(kind, title, body)
    if kind in digital.NOTES:
        return digital.evidence_reason(title, body)
    if kind in public.NOTES:
        return public.evidence_reason(kind, title, body)
    if kind in reports.NOTES:
        return reports.evidence_reason(kind, title, body)
    if not _all(body, *PROOF[kind]):
        return missing
    if kind in industry.PROOF:
        return industry.evidence_reason(kind, title, body)
    if kind == VOTE and not any(_all(title, network) and _all(body, network) for network in NETWORKS):
        return '투표 대상 네트워크 불일치'
    if kind == PRICES:
        if not same_release(title, body):
            return '물가지표 발표 수치 불일치 또는 예상치'
        region = next((p for p in REGIONS if re.search(p, title, re.I)), None)
        if not region or not re.search(region, body, re.I):
            return '물가지표 발표 지역 불일치'
        if not re.search(REGIONS[0], title, re.I) and re.search(REGIONS[0], body, re.I) and re.search(REGIONS[1], title, re.I):
            if not re.search(r'전국|nationwide|national', body, re.I):
                return '도쿄와 일본 전국 지표 구분 불가'
    if kind == PAYMENTS:
        policy = _all(body, AUTH, r'제도화|법\s*개정|개정|규정|법안|legislat|revise|law|rules?|framework|regulation',
                      r'추진|시행|발표|계획|공개|법안|확정|revis|plan|announc|adopt|publish|approv')
        pilot = _all(body, PILOT, r'은행|결제대행사|금융기관|bank|payment provider|payments company',
                     r'이용자|고객|병원|환자|가맹점|매장|고객사|customers?|hospital|patient|merchant|users?')
        if not policy and not pilot:
            return missing
        if re.search(r'제도화|개정|법안|framework|sets? (?:a )?(?:20\d\d )?target|payment rules', title, re.I) and not policy:
            return missing
        if re.search(PILOT, title, re.I) and not pilot:
            return missing
    return ''


NOTES = {
    **updates.NOTES,
    **world.NOTES,
    **finance.NOTES,
    **security.NOTES,
    **public.NOTES,
    **digital.NOTES,
    **insights.NOTES,
    **verified.NOTES,
    **industry.NOTES,
    **reports.NOTES,
    BILL: '발의자와 법안 적용 대상을 확인한다. 재발의 의사·정식 제출·의결·시행을 구분한다. 자산을 직접 보관하는지 등 적용 조건을 생략하지 않는다.',
    PRICES: '지역·기간·지표명과 실제 발표치, 비교 기준만 쓴다. 도시와 국가, 근원과 종합, 잠정치와 확정치, 전년 대비와 전월 대비를 구분한다. 숫자가 예상치뿐이면 보류하고 금리 전망과 자산 가격 해석은 생략한다.',
    PAYMENTS: '정부의 제도 마련 목표와 시행을 구분한다. 별도로 진행된 실증은 실시 기관과 정산 통화를 명시한다. 시범 적용을 전면 허용으로 확대하지 않는다.',
    VOTE: '안건과 투표 단계, 확인된 기한을 중심으로 쓴다. 규정 변경 투표와 실제 메인넷 적용, 단순 제안과 가결을 구분한다. 시세는 생략한다.',
    CLOSURE: '운용사의 상품 종료 공지만 심사한다. 최종 거래일과 펀드 청산일을 구분한다. 선물 포지션 청산·ETF 수급과 배경 시황을 제외한다.',
    NOTICE: '서비스 운영자가 확인한 정보 노출 범위와 이용자 공지만 쓴다. 자금 피해나 체인 자체 결함을 추정하지 않는다.',
    GUARANTEE: '시행일과 적용 지역·차주·거주 조건·예외를 보존한다. 과거 대책 재탕, 개인별 대출 조언은 제외한다.',
    CORRECTION: '실명 기관·책임자가 이전 판단을 명시적으로 철회하거나 오판을 인정한 사실만 쓴다. 새 가격 예측이나 매매 의견은 생략한다.',
}


def enabled_at(kind):
    if kind in updates.coverage.economy.service.followups.NOTES:
        return updates.coverage.economy.service.followups.ENABLED_AT
    if kind in updates.coverage.economy.service.milestones.NOTES:
        return updates.coverage.economy.service.milestones.ENABLED_AT
    if kind in updates.coverage.economy.service.FINANCE_NOTES:
        return updates.coverage.economy.service.FINANCE_START
    if kind in updates.coverage.economy.service.NOTES:
        return updates.coverage.economy.service.ENABLED_AT
    if kind in updates.coverage.economy.NOTES:
        return updates.coverage.economy.ENABLED_AT
    if kind in evidence.RULES:
        return evidence.ENABLED_AT
    if kind in updates.coverage.notices.NOTES:
        return updates.coverage.notices.ENABLED_AT
    if kind in updates.coverage.material.NOTES:
        return updates.coverage.material.ENABLED_AT
    if kind in updates.coverage.actions.NOTES:
        return updates.coverage.actions.ENABLED_AT
    if kind in updates.coverage.oversight.NOTES:
        return updates.coverage.oversight.ENABLED_AT
    if kind in updates.coverage.banking.NOTES:
        return updates.coverage.banking.ENABLED_AT
    if kind in updates.coverage.disclosures.NOTES:
        return updates.coverage.disclosures.ENABLED_AT
    if kind in updates.coverage.markets.NOTES:
        return updates.coverage.markets.ENABLED_AT
    if kind in updates.coverage.NOTES:
        return updates.coverage.ENABLED_AT
    if kind in updates.confirmed.NOTES:
        return updates.confirmed.ENABLED_AT
    if kind == updates.RESERVE:
        return updates.RESERVE_ENABLED_AT
    if kind in updates.NOTES:
        return updates.ENABLED_AT
    if kind in security.NOTES:
        return security.ENABLED_AT
    if kind in finance.NOTES:
        return finance.ENABLED_AT
    if kind in world.NOTES:
        return world.ENABLED_AT
    if kind in digital.NOTES:
        return digital.ENABLED_AT
    if kind in public.NOTES:
        return public.ENABLED_AT
    if kind in insights.NOTES:
        return insights.ENABLED_AT
    if kind in verified.NOTES:
        return verified.ENABLED_AT
    if kind in reports.NOTES:
        return reports.ENABLED_AT
    return industry.ENABLED_AT if kind in industry.PROOF else ENABLED_AT


def guidance(title):
    kind = scope(title)
    note = f'\n{kind} 보도 지침. {NOTES[kind]}\n' if kind else ''
    if kind in updates.coverage.economy.service.NOTES:
        note += ("원문에서 실제 조치와 주체가 확인된 정책·보안·거래서비스·분쟁 후속 소식은 코인명 없이도 심사한다. "
                 "확정·제출·예고를 구분한다. 배경 시황은 빼고 미확인 주장·홍보·비지정 코인은 제외한다.\n")
    elif kind in updates.coverage.economy.NOTES:
        note += ("코인 언급 없이 독립 심사하는 국제 분쟁·은행·경제정책 보도다. 구체적인 조치나 당사자 발표가 원문에 있으면 허용 범주다. "
                 "단순 시세·해설, 추측, 홍보, 비지정 자산, 중복은 제외하고 주체와 조건을 확인한다.\n")
    if digital.scope(title):
        if kind != digital.POLICY:
            note += '\n' + digital.NOTES[digital.POLICY] + '\n'
        if re.search(r'감독|인가|규제|특례|유예|oversight|safe.harbo[u]?r|regulat', title, re.I):
            note += digital.TRANSITION + '\n'
    return note


@lru_cache(maxsize=2048)
def _announcement(title, summary='', year=None):
    """Only unambiguous re-reports. A different stage goes to full event review."""
    title = title.replace('#', '')
    text = title + ' ' + summary.replace('#', '')
    service = updates.coverage.economy.service
    followup = service.followups.announcement(title, summary)
    if followup:
        return followup
    update = updates.announcement(title, summary, year)
    if update:
        return update
    # An earlier airstrike can be context for a release or evacuation.
    # Without a precise key, compare its actual event rather than the strike.
    economy = updates.coverage.economy
    if economy.scope(title) in (economy.RETURN, economy.RELEASE, economy.DECISION, economy.service.STATEMENT,
                              economy.service.milestones.BRIEFING):
        return None
    international = world.announcement(title, summary)
    # A prior attack may be background to an independent oil report or agency action.
    # Keep all other duplicate checks, including economic and security releases.
    if international and service.scope(title) not in (
            service.followups.IMPORT, service.followups.FUEL, service.followups.TANKER,
            service.followups.OFFICIAL):
        return international
    financial = finance.announcement(title, summary)
    if financial:
        return financial
    finding = security.announcement(title, summary)
    if finding:
        return finding
    official = verified.announcement(title, summary.replace('#', ''))
    if official:
        return official
    claim = insights.announcement(title, summary.replace('#', ''))
    if claim:
        return claim
    report = public.announcement(title, summary) or digital.announcement(title, summary.replace('#', ''))
    if report:
        return report
    if re.search(r'정정|번복|철회|연장|연기|가결|통과|부결|승인|시행|지급\s*완료|'
                 r'\b(?:revers\w*|revises|amends?|extended|postpon\w*|reject\w*|pass(?:es|ed)|approved|enacted|effective)\b', title, re.I):
        return None
    if _all(title, r'바이낸스|Binance', r'해킹|hack|bridge|브리지|cross.chain|크로스체인',
            r'보전|지원|보호|보상|compensation|protection|relief',
            r'100만\s*달러|\$\s*1\s*(?:million|m\b)|1\s*million\s*(?:dollars|USD)'):
        return 'binance-bridge-support-1m'
    if _all(title, r'영국|HMRC|\bUK\b', r'가상자산|암호화폐|CARF|crypto|self.certif', r'납세|세무|세금|CARF|tax|self.certif',
            r'마감|deadline|제출|신고|certif', r'(?<!월)(?<!월 )31일|12월\s*31일|dec(?:ember)?\.?\s*31|31\s*dec'):
        return 'uk-tax-certification-dec31'
    if _all(title, r'에머|엠머|Emmer', r'BRCA|블록체인|blockchain',
            r'재발의.{0,14}(?:계획|방침|추진|예정)|revives|(?:plans?|aims?|will).{0,30}re-?introduce'):
        return 'emmer-brca-plan'
    if _all(title, r'21셰어스|21Shares', r'프로셰어스|ProShares', ETF, r'eight|8개',
            FUND_END + r'|pull[s]? .{0,32}ETFs? from'):
        return '21shares-proshares-eight-etfs'
    if _all(title, r'도쿄|Tokyo', r'근원|core', INDEX) and not re.search(r'확정치|revised|final|전월\s*대비|month.on.month', title, re.I):
        return next(price_fact(text), None)
    if _all(title, r'한국|^정부|외국환거래법|South Korea', STABLE, PAY,
            r'제도화|개정\s*추진|제도\s*정비|2027 target|payment rules|foreign exchange law') and _all(
            text, r'국경\s*간|외국환|무역대금|2027 target|cross.border|외환법|foreign exchange'):
        return 'korean-stablecoin-fx-proposal'
    if _all(title, r'카르다노|카다노|에이다|Cardano|\bADA\b', r'거버넌스|투표|vot(?:e|ing)|constitutional',
            r'개편\s*추진|투표.{0,8}(?:시작|개시|진행)|투표에\s*돌입|opens?|begin[s]?|starts?') and not re.search(
                r'활성화|가동|activation|activate|mainnet launch', title, re.I) and _all(
            text, r'다익스트라|Dijkstra', r'개정|거버넌스|헌법|constitutional|15.{0,10}(?:설정|매개변수|parameter|setting)'):
        return 'cardano-dijkstra-governance-open'
    return (industry.announcement(title, summary.replace('#', '')) or reports.announcement(title)
            or evidence.announcement(title, summary))


def repeated_announcement(story, posted, channel=None, summary=''):
    from news_resume import publication_time
    title = story.get('title') or ''
    when = publication_time(story)
    year = when.year if when else None
    market = updates.coverage.material.market_opening
    key = market(title, summary or story.get('desc') or '', when) or _announcement(title, summary, year)
    if not key and story.get('desc'):
        key = updates.announcement(title, story['desc'], year)
    if not key and security.scope(title) == security.TESTNET:
        key = security.announcement(title, story.get('desc') or '')
    if not key and digital.scope(title):
        key = digital.reporting_key(title + ' ' + (story.get('desc') or ''))
    notice = updates.coverage.notices.announcement
    notice_key = notice(title, summary or story.get('desc') or '', when)
    if not key and not notice_key:
        return False
    if when:
        for rows in (posted, channel or {}):
            for row in rows.values():
                stamp = publication_time({'pub': row.get('source_pub') or row.get('ts')})
                if stamp and abs((when - stamp).total_seconds()) <= 72 * 3600:
                    other_title, other_summary = row.get('title') or '', row.get('summary') or ''
                    if notice_key and notice_key == notice(other_title, other_summary, stamp):
                        return True
                    if notice_key and notice_key[0] == updates.coverage.notices.CREDIT:
                        # A roundup can cover a particular bank in its own bullet.
                        if (not re.search(updates.coverage.notices.REVISED, other_title + ' ' + other_summary)
                                and any(notice_key == notice(line) for line in other_summary.splitlines())):
                            return True
                    if not key:
                        continue
                    other = (market(other_title, other_summary, stamp)
                             or _announcement(other_title, other_summary, stamp.year))
                    if (key == other or finance.already_covered(key, other)
                            or security.same_timeline(key, other, title, row.get('title') or '')
                            or (isinstance(key, (Release, insights.Claim))
                                and type(other) is type(key) and key.agrees(other))):
                        return True
    return False
