"""Source-backed exchange obligations, oversight agreements and merger orders."""
from datetime import datetime, timezone
from functools import lru_cache
import re

from news_bank_events import CRYPTO, JURISDICTIONS, VENUE, one
from news_dec26_scope import _all
from news_financial_disclosures import names


ENABLED_AT = datetime(2026, 12, 30, 9, 13, tzinfo=timezone.utc)
TAX = '거래소 고객의 조세 거주지 확인 의무와 미제출 조건'
PACT = '가상자산 거래 감독을 위한 정부기관 간 협약 체결'
ORDER = '경쟁당국의 가상자산 거래소 기업결합 금지 결정'
REPORT = '의회 위원회의 가상자산 이용자 연령 확인과 보안 감사 권고'
NOTES = {
    TAX: 'EU 역내 암호화폐 거래소가 DAC8에 따라 고객의 세법상 거주지 정보를 수집할 의무를 다룬다. 미제출에 따른 거래 제한은 원문에 명시된 최초 요청 후 최소 60일 경과 및 두 차례 추가 안내 뒤에도 미제출이라는 조건을 모두 쓸 수 있을 때만 쓴다. 즉시 동결, 모든 거래 중지나 신규 과세로 쓰지 않는다.',
    PACT: '국가와 감독기관들의 디지털자산 거래 감독 협약 체결이 핵심이다. 개별 거래소의 면허, 서비스 출시, 확정된 개장일로 쓰지 않는다. 참여 기관과 실제 서명 여부를 확인한다.',
    ORDER: '경쟁당국의 기업결합 금지 결정을 보도한다. 인수자와 대상 사업자, 거래소 운영사를 구분한다. 인수 무산에 따른 주가, 금액, 당사자 반응과 파산·영업 중단 추정은 제외한다.',
    REPORT: '의회 위원회 보고서에서 제시한 가상자산 계정의 최소 이용 연령과 매년 보안 감사 권고만 쓴다. 법안 통과·시행이나 현행 의무로 쓰지 않는다.',
}
TOPICS = {
    TAX: ('유럽연합', 'EU', 'DAC8', '암호화폐', '가상자산', '거래소', '이용자', '납세정보', '거주지', '출금', '거래제한'),
    PACT: ('베트남', '한국', '일본', '인도', '태국', '인도네시아', '재무부', '공안부', '중앙은행', '가상자산', '암호화폐', '감독', '협약', '거래소'),
    ORDER: ('한국', '공정거래위원회', '공정위', '두나무', '업비트', '빗썸', '코빗', '네이버파이낸셜', '카카오페이', '토스', '거래소', '기업결합'),
    REPORT: ('인도', '의회', '재정위원회', '가상자산', '거래소', '암호화폐', '이용자', '연령', '보안', '감사', '보고서'),
}
EU = r'유럽연합|(?<![A-Za-z])(?:EU|DAC\s*8)(?![A-Za-z])|European Union'
RESIDENCE = r'납세\s*정보|(?:세법상|조세|납세)\s*거주|tax (?:residen\w*|information|self.certification)'
GATHER = r'수집|확보|확인|제출|제공|\b(?:collect\w*|obtain\w*|provid\w*|disclos\w*|certif\w*)\b'
REQUIRE = r'의무|해야|요구|필수|마감|\b(?:must|required?|mandatory|require\w*|deadline)\b'
COUNTRIES = {**JURISDICTIONS, 'kr':r'한국|대한민국|\b(?:South )?Korean?\b', 'vn':r'베트남|Viet\s*nam\w*', 'th':r'태국|\bThai\w*', 'id':r'인도네시아|Indonesia\w*'}
GOV = r'부처|당국|관계\s*기관|감독기관|정부\s*기관|재무부|중앙은행|금융위|공안부|\b(?:agenc(?:y|ies)|regulators?|ministr\w*|central bank|state bank|authorities)\b'
DEAL = r'협약|양해각서|공조\s*협정|\b(?:agreement|MoU|memorandum|pact)\b'
SUPERVISION = r'감독|공동\s*관리|규제|oversight|regulat\w+|supervis\w+'
SIGN = r'체결|서명|합의했|\b(?:sign(?:s|ed)?|formaliz\w+|entered into)\b'
ANTITRUST = r"공정위|공정거래위원회|\b(?:KFTC|Korea(?:n|['’]s)? Fair Trade Commission)\b"
KOREA = ANTITRUST + r'|한국|South Korea'
COMBINE = r'기업\s*결합|결합|합병|인수|주식\s*교환|merger|acquir\w*|acquisition|takeover|share swap|\bbid\b'
REJECT = r'불허|금지|승인\s*거부|\b(?:block(?:s|ed)?|prohibi\w+|reject(?:s|ed)?|bars?|barred)\b'
APPS = {'dunamu':r'두나무|업비트|\b(?:Dunamu|Upbit)\b', 'bithumb':r'빗썸|\bBithumb\b', 'korbit':r'코빗|\bKorbit\b'}
BUYERS = {'naver':r'네이버(?:파이낸셜)?|\bNaver\b', 'kakao':r'카카오페이|\bKakao\s*Pay\b', 'toss':r'토스|\bToss\b'}
COMMITTEE = r'의회|국회|재정위원회|금융위원회|committee|finance panel|parliament\w*|lawmakers?'
AUDIT = r'연례|매년|해마다|연\s*1회|annual\w*|yearly|every year'
AGE = r'(?<!\d)(1[6-9]|2[01])\s*(?:세|\+|years? old)|(?:under|younger than|age of)\s+(1[6-9]|2[01])\b'
SUGGEST = r'권고|제안|촉구|\b(?:backs?|recommen\w*|propos\w*|urges?|asks?)\b'
UNSURE = (r'예상|예측|루머|시세|전망|가격|주가|검토|불복|유감|재심|항소|소송|취소|철회|부인|정정|기한\s*(?:연장|변경)|유예|연기|'
          r'무산\s*우려|[?？]|\b(?:price|forecast\w*|rumou?rs?|sponsored|appeals?|denies|revers\w*|extend\w*|postpon\w*|consider\w*|proposed merger)\b')
NOT_DONE = (r'서명할|체결할|금지할|서명\s*(?:전|예정)|체결\s*(?:전|예정)|불허\s*(?:전|예정)|(?<!제출)하지\s*않|(?<!제출)하지\s*못|'
            r'\b(?:not (?:yet )?(?:signed|blocked|required)|not been|refused to|failed to|to sign|to block|plans? to|denied signing|unsigned|pending)\b')


def age(text):
    values = {a or b for a, b in re.findall(AGE, text, re.I)}
    return next(iter(values)) if len(values) == 1 else None


@lru_cache(maxsize=4096)
def key(title):
    if not title or re.search(UNSURE + '|' + NOT_DONE, title, re.I):
        return None
    if _all(title, EU, VENUE, RESIDENCE, GATHER, REQUIRE):
        return TAX, 'eu-residence'
    if _all(title, KOREA, REJECT, COMBINE):
        buyer, target = one(BUYERS, title), one(APPS, title)
        if buyer and target:
            return ORDER, buyer, target
    if not re.search(CRYPTO, title, re.I):
        return None
    country = one(COUNTRIES, title)
    if country and _all(title, DEAL, SUPERVISION, SIGN, GOV):
        return PACT, country
    if country and _all(title, COMMITTEE, AUDIT, r'감사|audits?', SUGGEST) and age(title):
        return REPORT, country, age(title)
    return None


def scope(title):
    value = key(title)
    return value[0] if value else ''


def evidence_reason(kind, title, body, parts):
    value = key(title)
    missing = '거래소 관련 규정의 결정 주체·단계·조건 확인 필요'
    if not value or value[0] != kind:
        return missing
    if kind == REPORT:
        # A long committee report states the recommendations separately from
        # the report title. Age and annual audits must appear together.
        if not (value[1] in names(COUNTRIES, body[:1200]) and _all(
                body[:1200], COMMITTEE, CRYPTO, r'보고서|report', r'제시|발표|제출|공개|presented|published|submitted|tabled')
                and re.search(SUGGEST, body, re.I)):
            return missing
    for line, passage in parts:
        if re.search(NOT_DONE, line, re.I):
            continue
        if kind == TAX and _all(line, RESIDENCE, REQUIRE, GATHER, VENUE, CRYPTO) and _all(passage, EU, r'DAC\s*8'):
            return ''
        if kind == ORDER and (value[1] in names(BUYERS, line) and value[2] in names(APPS, line)
                              and _all(line, ANTITRUST, COMBINE, REJECT)):
            return ''
        if kind == PACT and value[1] in names(COUNTRIES, passage) and _all(
                line, GOV, DEAL, SIGN, r'공동|부처\s*간|기관\s*간|기관이|agencies|regulators|authorities|ministries|ministr\w+.*(?:bank|minist)'):
            if _all(passage, SUPERVISION, CRYPTO):
                return ''
        if kind == REPORT and age(line) == value[2] and _all(
                passage, AUDIT, r'보안\s*감사|cyber[- ]?security audit|security audit', r'가입|계정|계좌|accounts?'):
            return ''
    return missing


def caption_reason(kind, title, body, text):
    value = key(title)
    if not value or value[0] != kind or re.search(UNSURE + '|' + NOT_DONE, text, re.I):
        return '감독 조치의 단계 또는 주체 확인 필요'
    if kind == TAX:
        if not _all(text, EU, RESIDENCE, GATHER, REQUIRE, VENUE, CRYPTO) or re.search(
                r'즉시|곧바로|자동으로|과세\s*시작|동결|전면|영구|모든\s*거래', text):
            return '거주지 확인과 과세·동결 구분 필요'
        if re.search(r'제한|차단|정지|중단|불가|금지|출금', text):
            if not all(_all(t, r'최초\s*요청|첫\s*요청|최초\s*정보\s*제출\s*요청|initial request',
                            r'(?:최소|적어도)\s*60일|60일\s*이상|at least 60 days',
                            r'(?:두|2)\s*(?:차례|회).{0,12}(?:안내|요청|통지)|two reminders',
                            r'미제출|제출하지\s*않|내지\s*않|does not provide|fail to provide') for t in (body, text)):
                return '정보 미제출에 따른 두 차례 추가 안내·최소 60일 조건 확인 필요'
    elif kind == ORDER:
        if (names(BUYERS, text) != {value[1]} or names(APPS, text) != {value[2]} or
                not _all(text, ANTITRUST, COMBINE, REJECT) or re.search(r'파산|폐쇄|영업\s*정지|수혜|붕괴|청산', text)):
            return '기업결합 금지와 영업 중단 구분 필요'
    elif kind == PACT:
        # A signed supervisory agreement may include a separate, explicitly
        # future service target. Never turn this into a licence or actual launch.
        stage = text
        if _all(body, r'계획|목표|준비|plans? to|prepares? to|aims? to|targets?', r'출시|개시|launch'):
            stage = re.sub(r'인가받은\s*사업자(?:의)?', '대상 사업자', stage)
            stage = re.sub(r'(?:서비스|거래)\s*(?:개시|출시)를?\s*목표로', '서비스 목표로', stage)
        if (names(COUNTRIES, text) != {value[1]} or not _all(text, CRYPTO, GOV, DEAL, SIGN, SUPERVISION)
                or re.search(r'면허|인가|승인|개장|개시|출시|확정', stage)):
            return '기관 간 감독 협약과 면허·거래 개시 구분 필요'
    elif kind == REPORT:
        if (names(COUNTRIES, text) != {value[1]} or age(text) != value[2]
                or not _all(text, CRYPTO, SUGGEST, COMMITTEE, AUDIT, r'보안\s*감사')
                or re.search(r'의무화|확정|가결|통과|법제화|시행|명령', text)):
            return '위원회 권고와 법령 시행 구분 필요'
    return ''
