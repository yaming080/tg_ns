"""Check the facts behind a technology citation, transfer rule or annual FX figure."""
from datetime import datetime, timezone
from decimal import Decimal
import re

from news_dec26_scope import _all
from news_finance_events import BANK_ALIASES, NETWORKS
from news_world_policy import PARTIES

ENABLED_AT = datetime(2026, 12, 30, 8, 0, tzinfo=timezone.utc)
PATENT = '금융·대학의 블록체인 특허에 명시된 활용 사례'
HOLD = '금융당국의 해외·개인지갑 가상자산 이체 대기 규정'
FX = '통화정책과 관련된 주요 달러 지수의 연간 누적 변동'
NOTES = {
    PATENT: '특허 본문이 실제 열거한 네트워크만 언급한다. 공동 출원·등록 주체와 기술 용도를 밝히고 네트워크를 적용 예시로만 설명한다. 제휴·채택·결제 도입으로 확대하지 않는다.',
    HOLD: '시행 주체와 시행일, 이체 대기 시간, 수취 대상과 금액 기준을 명시한다. 초과와 이상, 해외 사업자와 개인 지갑을 구별한다. 전면 금지로 쓰지 않는다.',
    FX: '통화정책과 관련된 연간 누적 실측치만 전한다. 자료 제공자와 지수명, 연초부터 현재까지 확인된 등락률과 방향을 밝힌다. 연말 순위·금리 전망·내년 예상과 매매 의견은 빼고 연간 수익률이 확정된 것처럼 쓰지 않는다.',
}
TOPICS = {
    PATENT: ('비자', '마스터카드', '스탠퍼드대', '특허', '블록체인', '스마트계약', '개인정보보호', '리플', '스텔라', '이더리움'),
    HOLD: ('브라질', '중앙은행', '금융당국', '가상자산', '암호화폐', '해외송금', '거래소', '개인지갑', '이체', '스테이블코인'),
    FX: ('미국', '연준', '통화정책', '블룸버그', '달러현물지수', '달러인덱스', '달러지수', 'DXY', '달러', '현물지수', '연간', '환율'),
}
ORG = {'visa': r'(?<![A-Za-z])Visa(?![A-Za-z])|(?<!소)비자(?!금|발급|신청)', 'mc': r'\bMastercard\b|마스터카드',
       'stanford': r'\bStanford\b|스탠[퍼포]드', 'jpm': r'\bJPMorgan\b|JP\s*모[건간]',
       'bank': r'\bbank\b|은행', 'univ': r'\buniversit(?:y|ies)\b|대학'}
CHAIN = {'ripple': r'\b(?:Ripple|XRPL?|XRP Ledger)\b|리플|XRP레저', 'eth': r'\bEthereum\b|이더리움',
         'xlm': r'\bStellar\b|스텔라', 'btc': r'\bBitcoin\b|비트코인'}
ISSUERS = dict(BANK_ALIASES, Sberbank=r'스베르(?:방크|뱅크)|\bSberbank\b')
CURRENCIES = {'RUB': r'루블|\br(?:ou|u)ble\w*\b', 'KRW': r'원화|\bKRW\b|Korean won',
              'JPY': r'엔화|\b(?:JPY|yen)\b', 'EUR': r'유로|\beuro\b', 'USD': r'달러|\b(?:USD|dollar)\b'}
DOC = r'\bpatents?\b|특허'
CITE = r'언급|명시|열거|예시|거론|기재|사례|\b(?:cites?|cited|names?|named|mentions?|mentioned|lists?|listed|references?|referenced)\b'
USE = r'스마트\s*계약|스마트\s*콘트랙트|기밀\s*거래|익명\s*거래|smart contracts?|confidential transactions?|private transactions?'
PROVIDER = r'중앙은행|금융당국|금융위|규제기관|\b(?:BCB|central bank|Banco Central|regulator|financial authority)\b'
DEST = r'해외|국외|국경\s*간|개인\s*지갑|자가\s*수탁|비수탁|자체\s*수탁|foreign|offshore|cross.border|self.custod\w*|unhosted|overseas'
ASSET = r'암호화폐|가상자산|디지털자산|스테이블코인|\b(?:crypto(?:currency)?|virtual assets?|digital assets?|stablecoins?)\b'
SEND = r'송금|이체|전송|출금|transfer\w*|withdrawal\w*|remittance\w*'
WAIT = r'보류|대기|지연|유예\s*시간|제동|\b(?:holds?|held|wait\w*|delay\w*|cooling.off)\b'
HOURS = r'(?<!\d)(\d{1,3})[\s-]*(?:시간|hours?|hrs?)'
RULE = r'규정|의무|시행|적용|발효|도입|명령|부과|\b(?:rules?|regulation|resolution|impos\w*|must|require\w*|takes? effect|mandat\w*)\b'
DATE = r'\d{1,2}월\s*\d{1,2}일|\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?\s+\d{1,2}\b'
DOLLAR = r'달러\s*(?:현물\s*)?(?:인덱스|지수)|(?:미국|美)\s*달러|\b(?:DXY|dollar (?:spot )?index)\b'
ANNUAL = r'올해|금년|연간|연초\s*(?:부터|대비)|year.to.date|\bYTD\b|this year|annual'
UP = r'상승|강세|올랐|올라|오른|rose|up\b|advanced|gained|climbed'
DOWN = r'하락|약세|내렸|내려|떨어[졌져]|fell|down\b|lost|declined|dropped'
POLICY = r'통화\s*정책|기준금리|연준|중앙은행|긴축|연방준비제도|monetary policy|\bFed\b|Federal Reserve|central bank'
IGNORE = (r'미확인|루머|제안|검토\s*중|무산|철회|취소|전면\s*금지|기각|승소|소송|사칭|베팅|추천|시황|광고|시세|고래|[?？]|'
          r'\b(?:rumou?rs?|lawsuits?|denied|repealed|proposal|proposes?|price targets?|sponsored|betting|whales?)\b')


def names(patterns, text):
    return {k for k, p in patterns.items() if re.search(p, text, re.I)}


def move(text):
    found = re.search(r'(?<![\d.])(\d{1,2}(?:\.\d+)?)\s*%\s*(?:넘게|이상|가량|넘는|이하)?\s*('
                      + UP + '|' + DOWN + ')', text, re.I)
    if not found:
        found = re.search(r'(' + UP + '|' + DOWN + r')\s*(?:by\s+)?(?:more than\s+|over\s+)?(\d{1,2}(?:\.\d+)?)\s*%', text, re.I)
        if not found:
            return None
        verb, amount = found.groups()
    else:
        amount, verb = found.groups()
    return format(Decimal(amount).normalize(), 'f'), bool(re.fullmatch(UP, verb, re.I))


def _projected_move(text):
    return re.search(r'(?:상승|하락)(?:할|세?\s*(?:예상|전망|예측))|오를|내릴|'
                     r'expected (?:to|gain|drop)|projected|could|would|may rise|may fall', text, re.I)


def scope(title):
    if re.search(IGNORE, title, re.I):
        return ''
    if _all(title, DOC, CITE, r'블록체인|blockchain|스마트\s*계약|smart contracts?|기밀|privacy') and names(ORG, title) and names(CHAIN, title):
        return PATENT
    if (_all(title, ASSET, SEND, WAIT, HOURS + '|' + DATE)
            and re.search(DEST + '|' + PROVIDER + '|브라질|Brazil', title, re.I)):
        return HOLD
    if (_all(title, DOLLAR, ANNUAL) and move(title) and not _projected_move(title)
            and (_index(title) or re.search(POLICY, title, re.I))
            and not re.search(r'장중|오늘|하루|주간|일간|어제|목표|목표가|이번\s*주|주가|증시|수익률|환율\s*전망|'
                              r'오를|내릴|(?:상승|하락)할|daily|weekly|today|forecast|projected|could|would|expected', title, re.I)):
        return FX
    return ''


def dates(text):
    def month(value):
        return int(value) if value.isdigit() else 1+'jan feb mar apr may jun jul aug sep oct nov dec'.split().index(value[:3].lower())
    return {(month(a or b), int(d)) for a, b, d in re.findall(
        r'(?:(\d{1,2})월\s*|\b((?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*)\.?\s+)(\d{1,2})(?:일|\b)', text, re.I)}


def _countries(text):
    # The currency in a threshold does not identify the jurisdiction.
    clean = re.sub(r'\b(?:US\$|U\.S\. dollars?|USD)\s*', ' ', text, flags=re.I)
    countries = {name for name, pattern in PARTIES.items() if pattern.search(clean)}
    if re.search(r'브라질|\bBra[sz]il(?:ian)?\b', clean, re.I):
        countries.add('br')
    return countries


def thresholds(text):
    text = re.sub(r'(?<!\d)(\d[\d,]{0,14})\s*만\s*(\d[\d,]{0,6})\s*달러',
                  lambda m: str(int(m[1].replace(',', ''))*10000 + int(m[2].replace(',', ''))) + '달러', text)
    def usd(n, scale=''):
        return Decimal(n.replace(',', ''))*(10000 if scale else 1)
    ko = {usd(n, u) for n, u in re.findall(r'(?<![\d.])(\d[\d,]*(?:\.\d+)?)\s*(만?)\s*달러', text)}
    return ko | {usd(n) for n in re.findall(r'(?:US\$|\$|USD\s*)(\d[\d,]*(?:\.\d+)?)', text, re.I)}


def supports(kind, title, line, passage):
    if re.search(r'사실무근|존재하지|없었다|계획일\s*뿐|하지\s*않|철회|거짓|오보|did not|does not mention|has not|fake|hoax|retracted', line, re.I):
        return False
    if kind == PATENT:
        return (names(ORG, title) <= names(ORG, passage) and names(CHAIN, title) <= names(CHAIN, line)
                and _all(line, DOC, CITE) and _all(passage, USE, r'출원|등록|공개|공동|명세서|assign\w*|granted|filing|application|patent lists'))
    if kind == HOLD:
        return (_all(line, WAIT, SEND, HOURS) and _all(passage, ASSET, DEST, PROVIDER, RULE, DATE)
                and set(re.findall(HOURS, title, re.I)) <= set(re.findall(HOURS, line, re.I))
                and _countries(title) <= _countries(passage)
                and thresholds(title) <= thresholds(passage) and dates(title) <= dates(passage)
                and not re.search(IGNORE+r'|예상|제안|계획만|may delay|could|considering', line, re.I))
    if kind == FX:
        return (_all(line, DOLLAR, ANNUAL, r'블룸버그|ICE|Bloomberg|DXY|달러\s*현물\s*지수')
                and re.search(POLICY, passage, re.I) and move(line) == move(title)
                and (not _index(title) or _index(title) == _index(line)) and _over(line) == _over(title)
                and not _projected_move(line) and not re.search(r'예상치|전망치|목표', line, re.I))
    return False


def _destinations(text):
    return names({'foreign':r'해외|국외|국경\s*간|foreign|offshore|cross.border|overseas',
                  'personal':r'개인\s*지갑|자가\s*수탁|비수탁|자체\s*수탁|self.custod\w*|unhosted'}, text)


def _index(text):
    if re.search(r'달러\s*현물\s*지수|dollar spot index|BBDXY', text, re.I):
        return 'spot'
    if re.search(r'\bDXY\b|ICE\s*(?:미국|美)?\s*달러|달러\s*인덱스', text, re.I):
        return 'dxy'
    return ''


def _over(text):
    return bool(re.search(r'초과|넘는|넘게|웃돌|웃도|more than|exceed\w*|\bover\b|above', text, re.I))


def _comparison(text):
    if _over(text):
        return 'gt'
    if re.search(r'이상|at least|or more|minimum', text, re.I):
        return 'ge'
    if re.search(r'이하|up to|at most|or less', text, re.I):
        return 'le'
    if re.search(r'미만|below|under|less than', text, re.I):
        return 'lt'
    return 'amount'


def caption_reason(kind, title, body, text):
    if re.search(IGNORE+r'|단정|매수|매도|확정|목표가|전망|예상|내년에도|예측|가능성|추세|지속될', text, re.I):
        return '발표와 전망·광고 구분 필요'
    if kind == PATENT:
        if (not _all(text, DOC, CITE, USE) or not names(ORG, title) <= names(ORG, text)
                or not names(CHAIN, title) <= names(CHAIN, text) or not names(CHAIN, text) <= names(CHAIN, body)
                or not names(ORG, text) <= names(ORG, body) or re.search(
                    r'협력|제휴|상용화|채택|통합|도입|파트너|독점|결제망|협약|합작|공동\s*개발|수혜|매입|라이선스', text)):
            return '특허 주체와 예시로 언급된 네트워크·용도만 전달'
        if re.search('등록|취득|획득', text) and not re.search(r'등록|취득|획득|granted|issued patent', body, re.I):
            return '출원과 등록 구분 필요'
    if kind == HOLD:
        quoted = set(re.findall(HOURS, text, re.I))
        cited = [s for s in re.split(r'(?<=[.!?])\s+|\n+', body) if thresholds(s)]
        if (not _all(text, ASSET, WAIT, SEND, PROVIDER, DATE, DEST, RULE) or not quoted
                or not set(re.findall(HOURS, title, re.I)) <= quoted <= set(re.findall(HOURS, body, re.I))
                or not dates(text) <= dates(body) or not dates(text)
                or not set(re.findall(r'20\d\d년', text.replace(' ', ''))) <= {n+'년' for n in re.findall(r'20\d\d', body)}
                or _destinations(text) != _destinations(body)
                or not _countries(title) <= _countries(text) <= _countries(body)
                or (cited and not any(thresholds(text) and thresholds(text) == thresholds(s)
                                      and _comparison(text) == _comparison(s) for s in cited))
                or thresholds(text)-thresholds(body) or re.search('모든|금지|동결|차단|무조건', text)):
            return '시행일·이체 대상·대기 시간·금액 기준 대조 필요'
    if kind == FX:
        if (not _all(text, DOLLAR, ANNUAL) or move(text) != move(title) or _over(text) != _over(title)
                or not _index(text) or _index(text) != _index(body)
                or ('블룸버그' in text and not re.search(r'블룸버그|Bloomberg', body, re.I))
                or len(re.findall(r'\d[\d.]*\s*%', text)) != 1
                or re.search(r'사상|최고|최대|최저|전망|돌파할|금리\s*(?:인상|인하)|마감|내년|예정|연말', text)):
            return '지수·기간·실측 등락률과 방향만 전달'
    return ''


def announcement(title, text, year):
    if re.search(IGNORE+r'|정정|변경|개정|연장|해제|추가|채택|제휴|시범|소송|revis\w*|updat\w*|extend\w*|amend\w*', text, re.I):
        return None
    if (_all(title, r'스테이블코인|stablecoin', r'발행|출시|issued|launched|issues|launches')
            and not re.search('예정|계획|추진|검토|상환|만기|확대|계약|제안|중단|준비|시험|시범|발행사|'
                              'plans?|redemption|maturity|rollout|stops?|pilot|test|prepares?', text, re.I)):
        groups = [names(patterns, title) for patterns in (ISSUERS, CURRENCIES, NETWORKS)]
        if all(len(group) == 1 for group in groups):
            return ('bank-stablecoin-issue', *(next(iter(group)) for group in groups))
    if _all(text, DOC, CITE, USE) and not re.search('출원|등록|취득|획득|granted|filing|application', title, re.I):
        # A reprint must refer to the same named parties and technology. A
        # new filing, grant or adoption is left to the normal event review.
        owners = names(ORG, text) - {'bank', 'univ'}
        primary = re.search('|'.join(CHAIN.values()), title, re.I)
        if len(owners) >= 2 and primary and re.search('기밀|익명|프라이버시|private|confidential|privacy', text, re.I):
            return PATENT, tuple(sorted(owners)), tuple(sorted(names(CHAIN, primary[0]))), 'privacy'
    if _all(text, ASSET, SEND, WAIT, DEST) and dates(text) and thresholds(text) and len(_countries(text)) == 1:
        hours = re.findall(HOURS, text, re.I)
        if hours and len(set(hours)) == 1 and len(dates(text)) == 1 and len(thresholds(text)) == 1:
            return (HOLD, next(iter(_countries(text))), next(iter(dates(text))), int(hours[0]),
                    format(next(iter(thresholds(text))).normalize(), 'f'), _comparison(text))
    if _all(text, ANNUAL, DOLLAR) and year and move(text) and _index(text) and not _projected_move(title):
        return FX, year, _index(text), move(text), _over(text)
    return None
