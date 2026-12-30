"""Source checks for reported legislative plans, regulatory positions and court stays."""
from datetime import datetime, timezone
import re

from news_dec26_scope import _all


ENABLED_AT = datetime(2026, 12, 30, 7, 30, tzinfo=timezone.utc)
PLAN = '미 의회 정당의 디지털자산 감독·시장구조 입법 추진'
POSITION = '예측시장 관할권에 관한 금융당국 책임자의 공식 입장'
STAY = '법원의 개별주식 무기한 선물 승인 효력 정지'
NOTES = {
    PLAN: '미국 정당·의원, 가상자산 감독 대상 및 시장구조법 추진 내용을 밝힌다. 보도된 계획임을 표시하고 발의·의결·시행으로 쓰지 않는다. 선거·가격 전망은 생략한다.',
    POSITION: '위원장과 감독기관을 명시한다. 예측시장 관할권에 관한 당국의 입장을 확정 판결·권한 획득이나 베팅 전망으로 쓰지 않는다.',
    STAY: '법원, CFTC, 영향을 받는 거래소와 개별주식 무기한 선물 승인 효력의 잠정 정지를 구별해 전한다. 영구 금지, 모든 상품의 거래 중단으로 쓰지 않는다.',
}
TOPICS = {
    PLAN: ('미국', '민주당', '공화당', '미국의회', '하원', '상원', '가상자산', '암호화폐', '시장구조법', 'SEC', '감독'),
    POSITION: ('미국', '마이클셀리그', '셀리그', '상품선물거래위원회', 'CFTC', '예측시장', '규제권', '관할권', '이벤트계약'),
    STAY: ('미국', '연방법원', '법원', 'CFTC', '개별주식', '무기한선물', '코인베이스', '칼시', '비트노미얼'),
}
PARTIES = {'dem': r'민주당|\bDemocrats?\b', 'gop': r'공화당|\bRepublicans?\b'}
US = r'미국|美|미\s+(?:상원|하원|의회|민주당|공화당)|\b(?:U\.?S\b|Congress|Senate|House)\b'
CRYPTO = r'디지털\s*자산|가상\s*자산|암호화폐|\b(?:crypto|digital assets?)\b'
OVERSIGHT = r'감독|조사|규제|oversight|scrutiny|supervis\w+'
BILL = r'시장\s*구조\s*법|market.structure (?:legislation|bill|law)'
INTENT = r'추진|계획|예고|준비|방침|검토|plans?|prepar\w+|intends?|seeks?'
CFTC = r'상품\s*선물\s*거래\s*위원회|(?<![A-Za-z])CFTC(?![A-Za-z])|Commodity Futures Trading Commission'
MARKET = r'예측\s*시장|prediction markets?'
HEAD = r'위원장|chair(?:man|woman)?\b'
POWER = r'규제\s*(?:권|관할)|관할권|감독\s*권|jurisdiction|regulatory authority'
CLAIM = r'입장|강조|주장|추진|총력|확보에|나섰|밝혔|assert\w*|argu\w*|claim\w*|seek\w*'
COURT = r'법원|판사|\b(?:court|judge)\b'
PRODUCT = r'(?:(?:개별|단일)\s*)?주식\s*무기한\s*선물|\bstock[ -]perp(?:s|etuals?)?\b'
HALT = (r'효력(?:을|이)?\s*(?:최종\s*(?:판결|판단)\s*(?:전)?까지\s*)?(?:(?:일시|잠정|임시)\s*)?정지|'
        r'잠정\s*중단|일시\s*중단|\b(?:halt(?:s|ed|ing)?|stay(?:s|ed|ing)?|froze|freez\w+|block(?:s|ed)?)\b')
APPROVAL = r'승인|인가|approv\w+'
VENUES = {'coinbase': r'코인베이스|\bCoinbase\b', 'kalshi': r'칼시|\bKalshi\b', 'bitnomial': r'비트노미얼|\bBitnomial\b'}
LATER = (r'철회|기각|항소|번복|법안\s*통과|제정\s*완료|발의했|재개|정지\s*해제|승소|패소|'
         r'\b(?:resum\w*|appeal\w*|lift(?:ed|s)?|revers\w*|overturn\w*|reject\w*|denie[sd])\b')
NEGATIVE = r'사실무근|부인했|하지\s*않|제기할\s*계획|하지\s*못|루머|계획이?\s*없|가능성|denied|did not|no plans?|could|might'
UNSUPPORTED = r'영구|전면\s*금지|법안\s*가결|발의\s*완료|법제화|시행\s*확정|획득|권한\s*확정|(?:규제권|관할권|권한)을?\s*확보(?:했|함|$)'


def without_market_name(text):
    return re.sub(MARKET, 'event contracts', text, flags=re.I)


def _names(patterns, text):
    return {name for name, pattern in patterns.items() if re.search(pattern, text, re.I)}


def scope(title):
    if re.search(LATER+'|'+NEGATIVE+r'|[?？]|추천|수익률|매매|배당률|베팅|투자전략|승률|odds|wagers?', title, re.I):
        return ''
    if (_all(title, US, CRYPTO, OVERSIGHT, INTENT) and len(_names(PARTIES, title)) == 1):
        return PLAN
    if _all(title, CFTC, HEAD, MARKET, POWER, CLAIM) and not re.search(r'전직|전\s*위원장|former', title, re.I):
        return POSITION
    if _all(title, COURT, PRODUCT, HALT) and (re.search(CFTC, title, re.I) or _names(VENUES, title)):
        return STAY
    return ''


def supports(kind, title, line, passage):
    if re.search(NEGATIVE+'|'+LATER, line, re.I):
        return False
    if kind == PLAN:
        return (_names(PARTIES, title) == _names(PARTIES, line)
                and _all(line, CRYPTO, INTENT, OVERSIGHT)
                and _all(passage, US, BILL, r'의회|하원|상원|congress|senat\w*|house',
                         r'증권거래위원회|SEC|투자자\s*보호|investor protection'))
    if kind == POSITION:
        return (_all(line, CFTC, HEAD, MARKET, POWER, CLAIM)
                and (not re.search(r'셀리그|\bSelig\b', title, re.I) or re.search(r'셀리그|\bSelig\b', passage, re.I))
                and _all(passage, r'독점|전속|배타|exclusive', r'성명|인터뷰|발언|밝혔|강조|입장|statement|said|interview')
                and not re.search(r'전직|전\s*위원장|former', passage, re.I))
    if kind == STAY:
        # A ruling can call the product "the contracts" on first reference
        # and identify those contracts in an adjacent sentence.
        identified = re.search(PRODUCT, line, re.I) or (
            re.search(r'\b(?:the|those|these) (?:contracts|products)\b|해당\s*(?:상품|계약)', line, re.I)
            and re.search(PRODUCT, passage, re.I)
            and not re.search(r'비트코인|암호화폐|다른\s*계약|\b(?:crypto|bitcoin|different|unrelated)\b',
                              passage, re.I))
        return (_all(line, COURT, HALT, CFTC, APPROVAL) and identified
                and _names(VENUES, passage) and _names(VENUES, title) <= _names(VENUES, passage)
                and not re.search(LATER+r'|청구|요청|filed for|sought|seeks?|asked', line, re.I))
    return False


def caption_reason(kind, title, body, text):
    if re.search(LATER+'|'+UNSUPPORTED+'|'+NEGATIVE, text, re.I):
        return '보도된 계획·입장·효력정지와 확정 조치를 구분할 필요'
    if kind == PLAN:
        if _names(PARTIES, title) != _names(PARTIES, text) or not _all(text, CRYPTO, INTENT, BILL, OVERSIGHT):
            return '감독 및 입법 계획 주체·추진 단계 확인 필요'
    if kind == POSITION:
        if (not _all(text, CFTC, HEAD, POWER, MARKET, CLAIM)
                or (re.search(r'셀리그|\bSelig\b', title+' '+text, re.I)
                    and not re.search(r'셀리그|\bSelig\b', body, re.I))):
            return '예측시장 규제 권한에 대한 당국자 입장 표시 필요'
    if kind == STAY:
        if (not _all(text, COURT, PRODUCT, HALT, CFTC, APPROVAL, r'잠정|임시|일시|효력(?:을|이)?\s*정지')
                or not _names(VENUES, text) or not _names(VENUES, text) <= _names(VENUES, body)):
            return '법원 결정의 대상·승인·효력정지 범위 대조 필요'
    return ''


def announcement(title, text):
    if re.search(LATER+'|'+NEGATIVE+r'|새\s*소송|추가\s*소송|소송\s*제기|청문회|표결|발의|시행|lawsuit|hearing|vote', text, re.I):
        return None
    if _all(title, COURT, PRODUCT, HALT) and _all(text, CFTC, APPROVAL) and _names(VENUES, text):
        return STAY, 'cftc-single-stock'
    if _all(title, CFTC, MARKET) and _all(text, HEAD, POWER, r'독점|전속|배타|exclusive', r'셀리그|\bSelig\b'):
        return POSITION, 'selig'
    parties = _names(PARTIES, text)
    if len(parties) == 1 and _all(title, US, CRYPTO, OVERSIGHT) and _all(text, INTENT, BILL):
        return PLAN, next(iter(parties))
    return None
