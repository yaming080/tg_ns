"""Narrow admission and source checks for changes in the crypto industry."""
from datetime import datetime, timezone
import re

from news_dec26_scope import AMOUNT, ASSET, EXCLUDE, LOSS, PLATFORM, _all

ENABLED_AT = datetime(2026, 12, 26, 19, 31, tzinfo=timezone.utc)
LICENSING = '디지털자산 사업자 허가 제도'
TRANSFER = '거래소 이용계약 법인 변경'
MINING = '비트코인 채굴 자회사 인수·매각'
FREEZE = '거래소의 탈취 자금 동결'

PROVIDER = r'사업자|거래소|서비스\s*제공자|\b(?:VASPs?|providers?|exchanges?|operators?|firms?)\b'
LICENSE = r'허가제|인가제|등록제|면허제|라이선스\s*제도|licen[cs](?:ing|e requirements?)'
ADOPT = r'도입|적용|의무화|시행|신설|발표|추진|\b(?:introduc\w*|adopt\w*|launch\w*|implement\w*|mandat\w*|roll\w* out|require\w*|unveil\w*)\b'
REGULATOR = r'정부|당국|금융위|중앙은행|위원회|감독원|의회|\b(?:government|regulator\w*|central bank|bank of|parliament|commission|authorit\w*|SEC)\b'
CLIENT = r'이용자|회원|고객|계정|이용\s*계약|\b(?:users?|clients?|customers?|accounts?)\b'
ENTITY = r'법인|계약\s*(?:당사자|주체|상대방)|\b(?:entit(?:y|ies)|counterpart(?:y|ies)|contracting party|subsidiary)\b'
MOVE = r'이전|변경|이관|전환|\b(?:chang\w*|transfer\w*|mov\w*|migrat\w*|shift\w*|switch\w*)\b'
TERMS = r'약관|계약|권리와\s*의무|\b(?:terms|contract\w*|counterpart(?:y|ies)|user agreement)\b'
BTC = r'비트코인|\b(?:bitcoin|BTC)\b'
MINE = r'채굴|\bmining\b'
UNIT = r'자회사|자기업|사업부|\b(?:subsidiar(?:y|ies)|division|unit|arm)\b'
SALE = r'매각|인수|양도|넘겼|\b(?:sell[s]?|sold|sale|divest\w*|acquir\w*|acquisition|buy[s]?|bought)\b'
FUNDS = r'자금|자산|도난금|피해금|\b(?:funds?|proceeds|assets?|USDC|USDT)\b'
FROZEN = r'동결|\b(?:freezes?|freezing|froze|frozen)\b'
ATTRIBUTED = r'밝혔|공시|확인했|발표|따르면|설명했|\b(?:confirmed|announced|disclosed|according to|says?|said|reported)\b'

HEADLINES = {
    LICENSING: (ASSET + r'|\bVASPs?\b', PROVIDER, LICENSE, ADOPT),
    TRANSFER: (PLATFORM, CLIENT, ENTITY, MOVE),
    MINING: (BTC, MINE, UNIT, SALE),
    FREEZE: (PLATFORM, LOSS, FUNDS + '|' + AMOUNT, FROZEN),
}
PROOF = {
    LICENSING: (ASSET + r'|\bVASPs?\b', PROVIDER, LICENSE, ADOPT, REGULATOR),
    TRANSFER: (*HEADLINES[TRANSFER], TERMS),
    MINING: (*HEADLINES[MINING], r'지분|경영권|공식\s*발표|계약|공시|완료|\b(?:stake|equity|shares|agreement|completed|announced|confirmed|filing|ownership)\b'),
    FREEZE: (*HEADLINES[FREEZE], AMOUNT + r'|\d[\d,.]*\s*(?:만|억)?\s*(?:USDC|USDT|BTC|ETH)\b', ATTRIBUTED),
}
NOTES = {
    LICENSING: '관할국, 감독기관, 대상 사업자와 시행 단계를 쓴다. 허가제 추진과 발효, 개별 사업자의 허가 취득을 구별한다.',
    TRANSFER: '공지·약관에 명시된 대상 이용자와 계약 법인, 적용일과 조건을 쓴다. 계약 주체 변경을 신규 인가나 모든 자산·수탁의 이전으로 확대하지 않는다.',
    MINING: '채굴 자회사의 인수·매각 주체, 지분과 거래 단계를 확인한다. 공시일과 실제 거래일을 분리하고 비트코인 매도로 표현하지 않는다.',
    FREEZE: '해킹 발생과 후속 동결 조치를 구분한다. 거래소, 피해처, 동결액과 근거를 확인하고 조사자 발표는 실명·출처를 밝힌다. 피해 총액이나 피해자 반환액으로 바꾸지 않는다. 추정 지갑 귀속과 입금 경로는 생략한다.',
}


def scope(title):
    if re.search(EXCLUDE + r'|검토설|매각설|무산|부인|실패|미수|동결\s*(?:요청|촉구|해제)|'
                 r'\b(?:denies|fails?|requests?|urges?|unconfirmed|denied|seeks?|plans? to freeze)\b', title, re.I):
        return ''
    if _all(title, MINE, UNIT) and re.search(
            r'보유\s*(?:중인\s*)?(?:비트코인|BTC)|(?:비트코인|BTC)(?:을|를)?\s*(?:전량\s*)?매각|'
            r'\b(?:sale of (?:its )?(?:BTC|bitcoin)|sells? (?:its )?(?:\d[\d,.]* )?(?:BTC|bitcoin)(?! mining))\b', title, re.I):
        return ''
    for kind, patterns in HEADLINES.items():
        if _all(title, *patterns):
            return kind
    return ''


def evidence_reason(kind, title, body):
    if kind in (TRANSFER, FREEZE):
        names = {m.group().lower() for m in re.finditer(PLATFORM, title, re.I)}
        if not names.issubset({m.group().lower() for m in re.finditer(PLATFORM, body, re.I)}):
            return '원문과 거래소 불일치'
    if kind == FREEZE and re.search(
            r'동결(?:했다는|됐다는|한)\s*(?:주장|설|소문).{0,30}(?:부인|사실이\s*아)|동결한\s*적이?\s*없|'
            r'\b(?:not|never|falsely)\s+(?:been\s+)?(?:frozen|froze|confirmed)\b', body, re.I):
        return '자금 동결 사실 미확인'
    if kind == FREEZE and not re.search(
            r'동결(?:했|한|됐|된|함|시켰|이\s*완료|에\s*성공)|\b(?:froze|frozen|freezes|help(?:s|ed) freeze)\b', body, re.I):
        return '실제 자금 동결 확인 불가'
    if kind == MINING and re.search(r'매각\s*(?:추진|검토|논의|계획|예정)|인수\s*(?:추진|검토|논의)|\b(?:in talks|considering|exploring)\b', title, re.I):
        return '채굴 자회사 매매 미확정'
    return ''


def announcement(title, summary=''):
    """High precision bilingual matches only. Other stages still get event review."""
    if re.search(r'추가|정정|철회|변경안|연기|완료|해제|반환|환급|취소|시행|승인|'
                 r'\b(?:additional|another|more|revised|delayed|completed|returned|approved|effective|unfrozen)\b', title, re.I):
        return None
    if _all(title, r'바이비트|Bybit', r'코인베이스|Coinbase', LOSS, FROZEN):
        # A translated title can omit the amount. Use only the reviewed brief,
        # never arbitrary amounts elsewhere in the source article.
        amount_text = title if re.search(AMOUNT, title, re.I) else summary
        if re.search(r'(?<!\d)60\s*만\s*달러|\$\s*(?:600,?000|600k)\b|(?<!\d)60(?:4,?095|만\s*4095)\s*USDC',
                     amount_text, re.I) and not re.search(r'추가\s*동결|동결\s*해제|반환\s*완료', summary):
            return 'bybit-coinbase-freeze-600k'
    if _all(title, r'도쿄전력|\bTEPCO\b|Tokyo Electric Power', MINE, UNIT, r'매각|\bsells?\b|\bsold\b'):
        return 'tepco-mining-sale'
    if _all(title, r'바이낸스|Binance', r'부탄|Bhutan', CLIENT, ENTITY, MOVE, r'(?<!\d)1월|January|\bJan\b'):
        return 'binance-bhutan-january-contract'
    if _all(title, r'가나|\bGhana\b', *HEADLINES[LICENSING], r'내년|2027|next year'):
        return 'ghana-vasp-licensing-plan'
    return None
