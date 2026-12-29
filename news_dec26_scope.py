"""Admit specific institutional actions, with separate headline and source checks."""
import re
from datetime import datetime, timezone

ENABLED_AT = datetime(2026, 12, 25, 19, 46, tzinfo=timezone.utc)
STAKE = '디지털자산 거래소 지분 거래·진출 협약'
TAX = '디지털자산 취득 내역·세제·신고 변경'
ISSUER = '스테이블코인 발행사 이행 기한'
SUPPORT = '거래소 피해 지원 프로그램'
INCIDENT = '거래소 공식 피해 확인'
RECOVERY = '당국의 가상자산 제재·회수'
COUNCIL = '디지털자산 정책 자문기구 참여'
BOND = '정부 개인투자용 국채 발행계획'

ASSET = (r'디지털\s*자산|가상\s*자산|암호화폐|가상화폐|코인\s*투자자|비트코인|'
         r'\b(?:crypto(?:currenc(?:y|ies)|[ -]?assets?)?|digital (?:assets?|currencies)|bitcoin)\b')
EXCHANGE = r'거래소|\bexchange[s]?\b'
EQUITY = r'지분|\b(?:stake|equity|shareholding)\b'
DEAL = (r'인수|확보|매입|취득|출자|협약|지분\s*투자|양해각서|'
        r'\b(?:buy\w*|acquir\w*|acquisition|explor\w*|seek\w*|take\w*|purchase\w*|mou|agreement)\b')
REPORT = (r'취득\s*(?:원가|내역|경로|정보|가액)|세무|과세|세제|납세|조세|세금|'
          r'\b(?:cost basis|lot relief|specific identification|tax(?:es|ation)?|CARF)\b')
CHANGE = (r'종료|만료|유예\s*연장|시행|의무화|알려야|신설|개정|마감|폐지|확대|도입|비과세\s*추진|'
          r'\b(?:ends?|expires?|expand\w*|extend\w*|exemption|deadline|mandat\w*|require\w*)\b')
AGENCY = (r'국세청|재무부|금융청|정부|세무\s*당국|세법|세제개편|과세당국|연방세무청|조세청|'
          r'\b(?:IRS|HMRC|FSA|CARF|OECD|Treasury|government|finance ministry|tax authorit\w*|tax agency|revenue service)\b')
PLATFORM = (r'바이낸스|코인베이스|크라켄|업비트|빗썸|바이비트|빗파이넥스|'
            r'\b(?:Binance|Coinbase|Kraken|Bybit|OKX|Upbit|Bithumb|Bitfinex)\b')
LOSS = r'해킹|탈취|도난|유출|침해|\b(?:hack\w*|exploit\w*|stolen|breach|theft)\b'
FUND = r'지원|보상|보호\s*프로그램|\b(?:protection|compensation|reimburse\w*|relief fund)\b'
AMOUNT = r'\d[\d,.]*\s*(?:만|억|조)?\s*(?:달러|원)|\$\s*[\d,.]+|\d+\s*(?:million|billion|USD)'
CONFIRM = r'인정|확인|공식\s*발표|밝혔|발표했|\b(?:confirm\w*|acknowledg\w*|disclos\w*|said)\b'
WALLET = r'지갑|주소|자금|wallet|address|funds'
ORDER = r'제재|압류|환수|회수|몰수|동결|sanction\w*|seiz\w*|recover\w*|freez\w*|froze\w*'
AUTHORITY = r'정부|경찰|검찰|재무부|국방부|당국|police|government|ministry|treasury|OFAC|DOJ|authorities'
GROUP = r'자문\s*(?:위원회|기구|단)|advisory (?:group|council|committee|board)'
JOIN = r'참여|합류|위촉|선임|\b(?:joins?|joined|appoint\w*|named|member\w*)\b'
DEBT = r'개인\s*투자용\s*국채'
MINISTRY = r'재정경제부|기획재정부|재경부|기재부'
BOND_PLAN = r'(?:20\d{2}년|내년|올해|연간|[1-4]분기|상반기|하반기)'
BOND_SIZE = r'\d[\d,.]*\s*(?:억|조)\s*(?:원|(?=발행))'
EXCLUDE = (r'루머|의혹|소문|미확인|추측|추천|급등|급락|주가|전망|시황|마감가|공략|수익률|절세법|협찬|사칭|'
           r'\b(?:rumou?rs?|unconfirmed|allegedly|could|might|prediction|price|rally|sponsored|how to|tips)\b')


def _all(text, *patterns):
    return all(re.search(pattern, text, re.I) for pattern in patterns)


def scope(title):
    if not title or re.search(EXCLUDE, title, re.I):
        return ''
    if re.search(r'[?？]', title) and not re.search(r'\b(?:launches|announces)\b.+\bwho qualifies\?$', title, re.I):
        return ''
    if (_all(title, DEBT, r'발행', BOND_SIZE) and re.search(MINISTRY + '|' + BOND_PLAN, title)
            and not re.search(r'금리|재테크|수혜|주식|종목|광고|수익|청약률|마감|회고|전략|가상자산|코인|암호화폐|완판|경쟁률', title)
            and ('청약' not in title or re.search(r'최소\s*청약|청약\s*(?:액|금액|시간|한도).{0,12}(?:확대|인하|조정|축소)', title))):
        return BOND
    if _all(title, PLATFORM):
        if _all(title, LOSS + r'|브릿지|브리지|\bbridge\b', FUND, AMOUNT):
            return SUPPORT
        if _all(title, LOSS, CONFIRM, r'피해|자금|자산|funds|assets|users?'):
            return INCIDENT
    if _all(title, r'스테이블코인|stablecoin', r'발행사|issuers?', r'시한|기한|유예|deadline|\d+\s*months?',
            AGENCY + r'|GENIUS|OCC|FDIC'):
        return ISSUER
    if not _all(title, ASSET):
        return ''
    if _all(title, EXCHANGE, EQUITY, DEAL, r'\d+(?:\.\d+)?\s*%|경영권|대주주|majority|controlling|협약|\bMOU\b'):
        return STAKE
    if _all(title, REPORT, CHANGE, AGENCY + r'|거래소|중개업체|신고|세무(?:정보|.{0,6}정보\s*수집)|비과세|tax reporting|tax exemption'):
        return TAX
    if _all(title, ORDER, r'경찰|검찰|police|OFAC|DOJ|제재|sanction', WALLET + '|' + LOSS):
        return RECOVERY
    if _all(title, GROUP, JOIN, r'리플|은행|금융|정부|Ripple|Bank|BlackRock|government|Treasury'):
        return COUNCIL
    return ''


# The feed is only a candidate. Require independent article text before review.
PROOF = {
    STAKE: (ASSET, EXCHANGE, EQUITY, DEAL, r'계약|협약|확인|공시|발표|밝혔|승인|agreement|MOU|signed|filing|announc|confirm'),
    TAX: (ASSET, AGENCY, REPORT, CHANGE + r'|추진|적용|제출|전달|relief|effect'),
    ISSUER: (r'스테이블코인|stablecoin', r'발행사|issuer', AGENCY + r'|GENIUS|OCC|FDIC', r'개월|기한|months?|deadline'),
    SUPPORT: (PLATFORM, FUND, AMOUNT, r'출범|도입|시행|투입|발표|밝혔|출시|마련|launch|announc|allocat'),
    INCIDENT: (PLATFORM, LOSS, CONFIRM, r'공식|회사|고객|이용자|corporate|customer|user|company|spokesperson'),
    RECOVERY: (ASSET, AUTHORITY, ORDER, WALLET + '|' + LOSS),
    COUNCIL: (ASSET, GROUP, JOIN, r'정부|재무부|당국|government|minist|department|treasury'),
    BOND: (MINISTRY, DEBT, AMOUNT, r'발행'),
}


def evidence_reason(kind, story):
    if story.get('_source_kind') in ('title_only', 'rss_description'):
        return f'{kind} 원문 미확보'
    body = story.get('article_text') or ''
    if body and (body.strip() == str(story.get('title') or '').strip() or not _all(body, *PROOF[kind])):
        return f'{kind} 원문에서 주체·조치 확인 불가'
    if body and kind == BOND and not re.search(MINISTRY, story.get('title') or ''):
        if not _all(body, BOND_PLAN, BOND_SIZE, r'발행\s*(?:계획|방침)|발행할\s*계획|발행하기로|발행한다고|확정'):
            return '개인투자용 국채 공식 발행 기간·규모 확인 불가'
    return ''


NOTES = {
    STAKE: '협약 체결, 지분 확보 추진, 승인, 인수 완료를 구별한다. 공동 지분을 한 회사의 확정 보유로 쓰지 않는다.',
    TAX: '적용 국가·대상, 유예 종료일과 시행일, 취득 내역을 누구에게 언제 알리는지 구분한다. 매도 절차는 매매 동향이 아니다. 세제안과 확정 제도를 구분하고 모든 투자자의 의무로 확대하지 않는다.',
    ISSUER: '대상 발행사의 자격과 유예 기간, 기산일을 확인한다. 검토 중인 안을 시행으로 쓰지 않는다.',
    SUPPORT: '실제 지원 주체와 대상, 예산을 확인한다. 예산 한도를 피해액이나 지급 완료액으로 쓰지 않는다.',
    INCIDENT: '거래소가 직접 확인한 사실만 쓴다. 회사 자산과 고객 자산을 구분하고 추정 피해액과 공격 방법은 제외한다.',
    RECOVERY: '당국의 실제 조치와 대상을 확인한다. 동결과 환수, 제재와 형 확정을 구분한다.',
    COUNCIL: '공식 자문기구 참여와 별도의 사업 제휴 또는 투자 계약을 구분한다.',
    BOND: '한국 정부의 발행 규모·대상 기간·계획을 확인한다. 국채 금리 시황과 투자 권유는 제외한다.',
}


def guidance(title):
    kind = scope(title)
    return f'\n{kind} 보도 지침. {NOTES[kind]}\n' if kind else ''
