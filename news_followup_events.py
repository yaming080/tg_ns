"""Evidence for service, security, supply and policy developments in mixed headlines."""
import re
from datetime import datetime, timezone
from functools import lru_cache

import news_security_reports as security
from news_asset_scope import outside_coin_reason
from news_public_milestones import AI, CRYPTO, DENIAL, match

ENABLED_AT = datetime(2027, 1, 2, 18, 22, tzinfo=timezone.utc)
DEV = '버전별 네트워크 시험 가동'
RESTORE = '블록체인 서비스 피해 확인과 복구'
WALLET = '지갑 운영사의 보안사고 대응'
TANKER = '원유 운송 제한 조치'
STRIKE = '군사 공격에 대한 실제 반격'
OFFICIAL = '분쟁 당사국 고위 인사 사망 보도'
FUEL = '정부의 석유 수급 점검 결과'
IMPORT = '원유 수입 실적'
AI_LAW = '인공지능 감독 법안 공개'
RATES = '주요 인사의 통화정책 발언'
INCIDENTS = '디지털자산 보유자 대상 물리적 공격 통계'
SOVEREIGN = '국영 투자기관의 지역별 투자 집계'

CHAIN = r'이더리움|비트코인|엑스알피|XRP(?:L)?|Ethereum|Bitcoin|Stellar|스텔라|\bBNB\b'
NETWORK = r'(?:[a-z0-9]+-)?(?:devnet|testnet)[- ]?v?\d+|(?:시험망|테스트넷)\s*v?\d+'
ATTACK = r'해킹|침해|보안\s*사고|침입|breach|hack|exploit|attack'
LOSS = r'피해|손실|탈취|loss(?:es)?|stolen|lost'
RECOVERY = r'(?:복구|재개)(?!(?:는|가|를|할|될)?\s*(?:시점|여부|일정|미정|예정|계획|불투명|준비|추진|검토|하지 않|되지 않))|(?<!not )\b(?:restored|resumed|back online)\b'
WALLETS = r'지갑|wallet'
HALT = r'중단|정지|차단|폐쇄|shut[s]? down|suspend|halt|disabl|offline'
TANKERS = r'유조선|원유\s*터미널|oil terminal|tanker'
ENTRY = r'입항|항행|선박 통행|port entry|entering|dock(?:ing)?|navigation|transit'
BAN = r'금지|제한|봉쇄|차단|폐쇄|ban(?:s|ned)?\b|restrict|prohibit|blockade'
SIDE = r'이란|이스라엘|러시아|우크라이나|미국|북한|파키스탄|인도|쿠바|Iran|Israel|Russia|Ukraine|Pakistan|India|Cuba'
AIR = r'공습|미사일|폭격|드론|airstrike|missile|bombing|air raid'
POSITION = r'협상\s*(?:수석)?대표|사령관|장관|참모총장|negotiator|commander|minister'
DEATH = r'사망|숨졌|숨진|killed|has died'
PRICE_CAP = r'최고가격제|가격\s*상한제|price cap'
OIL = r'석유|휘발유|경유|유가|원유|gasoline|petrol|oil price'
CRUDE = r'원유|crude oil|oil imports?'
YEAR = r'20\d{2}|지난해|작년|올해|전년|연간|last year|annual'
AMOUNT = r'\d[\d,.]*\s*(?:[조억만원]|%|million|billion|trillion)'
CENTRAL = r'연준|미 연방준비|한국은행|일본은행|유럽중앙은행|\b(?:Fed|ECB|BOJ|BOK)\b|Federal Reserve'
SPEAKER = r'톰\s*리(?=\W|$|는|가|의)|Tom Lee|펀드스트랫|Fundstrat|래리\s*핑크|Larry Fink|제이미\s*다이먼|Jamie Dimon|제롬\s*파월|Jerome Powell|라가르드|Lagarde|이창용|연준\s*의장|한국은행\s*총재|Fed chair|ECB president'
MONETARY = r'긴축|금리|통화정책|monetary|tightening|rate (?:cut|hike|policy)'
PHYSICAL = r'물리적\s*공격|강도\s*사건|신체\s*공격|physical (?:(?:bitcoin|crypto) )?attacks?|wrench attacks?'
FUNDS = r'국부펀드|국영 투자기관|sovereign wealth|state.owned investors?'
REGION = r'중국|한국|미국|유럽|일본|홍콩|中|美|China|Korea|United States|Europe|Japan|Hong Kong|\bUS\b'
LAW = r'법안|법률안|법\s*초안|법\s*제정|\blaw\b|legislation|\bbill\b'
DRAFT = r'공개|제안|제출|발의|초안|의견\s*수렴|draft|proposes?|unveils?|introduce'

# Three independent gates. A match on a headline only authorizes reading the source.
# Require supporting facts in a short passage, then check the edited Korean copy.
HEAD = {
    DEV: (CHAIN, NETWORK, r'가동|시험|검증|부하|테스트|launch|test |stress|validators|votes'),
    RESTORE: (ATTACK, LOSS, r'추산|확인|복구|재개|estim|confirms?|restor|resum', AMOUNT),
    WALLET: (WALLETS, ATTACK, HALT),
    TANKER: (TANKERS, ENTRY, BAN),
    STRIKE: (SIDE, r'보복\s*(?:공격|공습|타격)|미사일\s*반격|retaliatory (?:strike|attack)|strikes? back'),
    OFFICIAL: (POSITION, AIR, DEATH, SIDE+r'|국영방송'),
    FUEL: (OIL, PRICE_CAP, r'정부|당국|산업부|산업통상부|government|ministry', r'재도입|재시행|다시 도입|reinstate|reintroduc|restore'),
    IMPORT: (CRUDE, r'수입|import', YEAR, AMOUNT),
    AI_LAW: (AI, LAW, DRAFT, r'통제|감독|위험|안전|control|safety|oversight|risk'),
    RATES: (SPEAKER, CENTRAL, MONETARY, r'완화|인하|인상|동결|유지|eas(?:e|ing)|hike|rate cut|hold rates'),
    INCIDENTS: (CRYPTO, PHYSICAL, YEAR, r'\d+\s*(?:건|개국|개 국가|countries|recorded|cases|attacks)'),
    SOVEREIGN: (FUNDS, REGION, r'투자|배분|invest|allocat', AMOUNT+r'|\d+배|fourfold|doubled'),
}
ROLE_IN_SOURCE = POSITION + r'|핵협상을 이끌|협상단장|held .*negotiations'
PROOF = {
    DEV: (NETWORK, CHAIN, r'검증자|노드|validators?|nodes?', r'출시|개시|가동|개통|launched|went live|is live|activated', r'\d+'),
    RESTORE: (ATTACK, LOSS, AMOUNT, r'체인|브리지|blockchain|cross.chain|bridge', RECOVERY),
    WALLET: (WALLETS, ATTACK, HALT, r'확인|밝혔|공지|발표|confirm|disclos|announc|said'),
    TANKER: HEAD[TANKER]+(r'성명|명령|당국|항만청|정부|해군|경고|statement|authority|government|navy|warned',),
    STRIKE: (SIDE, AIR, r'발사했|발사하|발사한|공격했|보복에 나|공습했|launched|fired|struck'),
    OFFICIAL: (ROLE_IN_SOURCE, DEATH, AIR, r'국영|국방부|당국|정부|성명|state media|state broadcaster|ministry|officials?'),
    FUEL: (PRICE_CAP, OIL, r'정부|부처|산업부|산업통상부|government|ministry',r'검토|대책|회의|review|discuss|consider'),
    IMPORT: (CRUDE, r'수입액|수입 비용|import bill|import value|spent on.*imports', AMOUNT, YEAR, r'통계|자료|수출입 동향|산업통상부|관세청|세관|customs|ministry|data'),
    AI_LAW: (AI, LAW, DRAFT, r'의회|상무위원회|국회|입법부|정부|parliament|Congress|lawmakers|government|legislature', HEAD[AI_LAW][-1]),
    RATES: (SPEAKER, CENTRAL, MONETARY, r'인터뷰|밝혔|발언|기자회견|연설|말했|said|interview|told|speech'),
    INCIDENTS: (PHYSICAL, CRYPTO, YEAR, r'목록|보고서|집계|기록|public list|report|recorded|tracker',r'\d+'),
    SOVEREIGN: (FUNDS, r'투자|invest', REGION, YEAR, AMOUNT,r'집계|자료|발표|분석기관|따르면|according|reported|data'),
}
NOTES = {
    DEV:'새 시험망의 명칭, 버전과 시험 목적을 쓴다. 메인넷에 이미 적용됐다고 쓰지 않는다.',
    RESTORE:'서비스 중단 후 운영자가 확인한 복구 범위와 추정 피해를 구분한다. 전액이 사용자 손실이라고 추정하지 않는다.',
    WALLET:'지갑 사업자가 직접 확인한 중단 조치와 영향을 받은 서비스만 쓴다. 제3자 운영 장애를 기초 코인 자체의 악재로 간주하지 않는다. 탈취 방법은 생략한다.',
    TANKER:'운송 제한의 발표 주체와 실제 대상 해역·터미널을 쓴다. 해협 전체 봉쇄로 확대하지 않는다. 유가 등락은 생략한다.',
    STRIKE:'실제 반격한 주체와 상대 국가를 구분하고 미확인 피해는 생략한다. 경고나 계획은 제외한다.',
    OFFICIAL:'확인한 기관과 보도 출처, 인물과 직책을 명시한다. 생사 불명인 다른 인물을 포함하지 않는다.',
    FUEL:'회의 뒤의 구체적인 대응과 조건부 검토를 구분한다. 이미 시행된 것처럼 쓰지 않는다.',
    IMPORT:'공식 수입액 통계의 기간과 금액만 쓴다. 수입량이나 향후 유가와 혼동하지 않는다.',
    AI_LAW:'공개 주체와 초안의 의무, 의견 수렴 단계를 구분한다. 시행으로 단정하지 않는다.',
    RATES:'실명과 소속, 통화정책에 대한 직접 발언을 전망으로 귀속한다. 중앙은행 결정이나 가격 전망으로 쓰지 않는다.',
    INCIDENTS:'조사자와 공표된 집계 범위, 기간 및 건수를 명시한다. 신고나 공개 사례를 전 세계 공식 통계로 과장하지 않는다.',
    SOVEREIGN:'출처, 기간, 투자 주체와 지역을 적고 투자액과 투자 비중을 구분한다.',
}
TOPICS = {
    DEV:('이더리움','양자내성','검증자','테스트넷','시험망','노드'),
    RESTORE:('크로스체인','브리지','복구','서비스','블록체인','운영'),
    WALLET:('지갑','라이트닝','시스템','보안','해킹','서비스','중단'),
    TANKER:('유조선','원유','입항','터미널','항만','운송'),
    STRIKE:('미사일','공격','공습','보복','방공망'),
    OFFICIAL:('핵협상','국영방송','공습','협상','국방부'),
    FUEL:('산업통상부','최고가격제','휘발유','주유소','나프타'),
    IMPORT:('원유','수입액','산업통상부','관세청','수입'),
    AI_LAW:('AI','인공지능','전국인민대표대회','법안','안전','통제'),
    RATES:('연준','통화정책','금리','긴축','중앙은행'),
    INCIDENTS:('암호화폐','보유자','공격','보안','통계'),
    SOVEREIGN:('국부펀드','연기금','투자액','투자','국영'),
}
LABELS = ('릴레이','알비','알비허브','혁명수비대','페르시아만','오만만','이란','이스라엘','잘릴리',
          '펀드스트랫','톰리','제임슨롭','카사','프랑스','글로벌SWF','홍콩','중국','한국','미국')

CONFLICT_PARTIES = (
    r'이란|\bIran(?:ian)?\b', r'이스라엘|Israel', r'러시아|Russia', r'우크라이나|Ukraine',
    r'미국|(?-i:\bUS\b)|United States', r'쿠바|Cuba', r'북한|North Korea', r'파키스탄|Pakistan', r'(?<![가-힣])인도(?!네시아)|\bIndia\b',
)
PARTIES = CONFLICT_PARTIES + (
    r'중국|China|Chinese', r'한국|South Korea|우리나라|산업통상부', r'캐나다|Canada', r'일본|Japan',
    r'릴레이|\bRelay\b', r'알비|앨비|\bAlby\b', r'잘릴리|Jalili',
    r'비트코인|\bBitcoin\b', r'이더리움|Ethereum', r'톰\s*리(?=\s|,|$|는|가|의)|Tom Lee',
    r'래리\s*핑크|Larry Fink', r'제이미\s*다이먼|Jamie Dimon', r'파월|Powell',
    r'연준|Federal Reserve|\bFed\b', r'한국은행|\bBOK\b', r'일본은행|\bBOJ\b',
)
NEGATED = re.compile(r'오보|미확인|가정하|거짓|부인|사망설|위협만|생사\s*불명|추측|루머|허위'
                     r'|(?:반격|금지|재개|가동|중단|발사|사망|복구|개시|발표)(?:를|을)?\s*(?:부인|철회|하지 않|되지 않|한 적 없)'
                     r'|\b(?:hoax|false report|unconfirmed|denied|denies|did not|has not yet resumed)\b',re.I)
NO_TRADE = re.compile(r'시황|매수\s*추천|청산|차트|목표가|하락\s*전망|가격\s*(?:예측|전망)|매도\s*권고|광고|협찬|고래'
                      r'|\b(?:price target|whales?|presale|sponsored|price prediction|chart analysis)\b', re.I)


@lru_cache(maxsize=2048)
def scope(title):
    if not title or outside_coin_reason(title) or DENIAL.search(title) or NEGATED.search(title) or NO_TRADE.search(title):
        return ''
    for kind, patterns in HEAD.items():
        if not match(title, patterns):
            continue
        if kind == DEV and (security.scope(title) or re.search(security.NOT_LIVE, title, re.I)):
            # Keep established security reports on their original evidence and duplicate rules.
            continue
        if kind != RATES and '가능성' in title:
            continue
        if kind == STRIKE and (len([p for p in CONFLICT_PARTIES if re.search(p,title,re.I)]) < 2
                               or re.search('경고|예고|검토|계획|위협|대비|발언|warn|vows?|threat', title, re.I)):
            continue
        if kind == TANKER and re.search('검토|우려|예고|계획|if |consider|proposes?', title, re.I):
            continue
        if kind == RATES and re.search(r'목표|\d+\s*(?:달러|만원)|\$\d|매수|매도',title):
            continue
        return kind
    return ''


def names(s):
    return {p for p in PARTIES if re.search(p,s,re.I)}


def version(s):
    return {re.sub(r'[- ]','',m.lower()) for m in re.findall(NETWORK,s,re.I)}


def evidence_reason(kind, title, parts, body):
    missing = kind + ' 원문에서 같은 주체와 조치 확인 불가'
    if outside_coin_reason(body) or not names(title) <= names(body):
        return missing
    if kind == DEV and not version(title) <= version(body):
        return missing
    if kind == RATES and (not re.search(CRYPTO,body,re.I) or not re.search(HEAD[RATES][-1],body,re.I)):
        return missing
    for sentence, passage in parts:
        if not match(sentence, PROOF[kind][:2]) or DENIAL.search(passage) or NEGATED.search(sentence):
            continue
        if kind != RATES and '가능성' in sentence:
            continue
        if kind == RESTORE and re.search(
                r'재개.{0,8}미정|복구.{0,8}미정|not (?:yet |been )?(?:restored|resumed|back online)', passage, re.I):
            continue
        if kind == DEV and not version(title).intersection(version(sentence)):
            continue
        if kind == STRIKE and not names(title) <= names(passage):
            continue
        if kind != INCIDENTS and names(title) and not names(title).intersection(names(passage)):
            continue
        if match(passage,PROOF[kind]):
            return ''
    return missing


COPY = {
    DEV: (NETWORK, CHAIN, r'가동|출시|시험|개시|테스트'),
    RESTORE: (LOSS, RECOVERY, r'체인|브리지', r'추산|추정|잠정'),
    WALLET: (WALLETS, HALT, ATTACK),
    TANKER: HEAD[TANKER],
    STRIKE: (AIR, r'발사|반격|타격|보복'),
    OFFICIAL: (POSITION, DEATH, r'보도|발표|밝힘|전함|확인'),
    FUEL: (OIL, PRICE_CAP, r'검토|논의', r'점검|확보|대책'),
    IMPORT: (CRUDE, r'수입액|수입 비용', YEAR, AMOUNT),
    AI_LAW: (AI, LAW, r'초안|의견\s*수렴|발의|제출|제안', HEAD[AI_LAW][-1]),
    RATES: (SPEAKER, CENTRAL, MONETARY, r'전망|분석|내다|예상|평가|견해|가능성.{0,9}언급'),
    INCIDENTS: (PHYSICAL, CRYPTO, YEAR, r'기록|집계|공개|목록|보고서',r'\d+건'),
    SOVEREIGN: (FUNDS, REGION, YEAR, AMOUNT, r'발표|집계|분석|따르면'),
}


def caption_reason(kind, title, body, text):
    if outside_coin_reason(text) or NO_TRADE.search(text) or DENIAL.search(text) or NEGATED.search(text):
        return '비지정 자산·매매 권유·부정 표현 확인 필요'
    required = names(title)
    if kind in (IMPORT, FUEL):
        # A foreign conflict may explain the domestic measure without being its subject.
        required = names(title.split('…')[0]) if kind == IMPORT else set()
    if kind in (RATES, INCIDENTS):
        required -= names('비트코인 이더리움')
    if not required <= names(text) or names(text) - names(title+' '+body):
        return '기사와 다른 발언자·기관·당사국'
    if not match(text, COPY[kind]):
        return kind + ' 요약의 대상·조치·단계 확인 필요'
    if kind == DEV and (version(title) != version(text) or re.search('메인넷.{0,8}(?:출시|적용|가동)',text)):
        return '시험망 단계 불일치'
    if kind == FUEL and re.search(r'재시행 확정|재도입 확정|시행하기로', text):
        return '조건부 검토를 시행으로 표현'
    if kind == AI_LAW and re.search('법안 통과|의무화 확정|시행 확정',text):
        return '초안을 확정된 제도로 표현'
    if kind == RATES and re.search(r'반등|상승장|가격|달러|포인트|확정|결정함|(?:코인|자산|시장|시세).{0,12}(?:상승|강세|하락|전망)',text):
        return '정책 견해 이외의 시세·확정 표현'
    if kind == TANKER and re.search('해협 전체|전면 봉쇄',text):
        return '운송 제한 대상 확대'
    if kind == RESTORE and re.search('전면 복구|완전 복구|전액 피해',text):
        return '복구 범위·피해액 단정'
    if kind == INCIDENTS:
        if re.search('공식 통계|전체 범죄',text):
            return '관측치와 공식 통계 혼동'
        counts = set(re.findall(r'(?<!\d)(\d+)(?=\s*(?:건|개국|개 국가|년))', text.replace(',', '')))
        if not counts <= set(re.findall(r'\d+', body.replace(',', ''))):
            return '원문과 다른 사건 집계'
    if kind == RATES and re.search(r'금리.{0,8}인상|긴축.{0,8}강화', text) and not re.search(
            r'인상|강화|hike|raise rates', body, re.I):
        return '원문과 다른 금리 방향'
    return ''


def market_context(kind, text):
    # Only normalize the words that collide with price rules, never the source.
    if kind == IMPORT:
        return re.sub(r'(?<![가-힣])(?:국제)?유가가?\s*하락세', '유가 둔화',text)
    if kind == SOVEREIGN:
        return re.sub(r'(투자액.{0,14})반등', r'\1증가', text)
    if kind == RATES:
        return re.sub(r'(?:비트코인|가상자산|시장(?:의)?)\s*(?:시장(?:의)?\s*)?(?:급격한\s*)?반등', '시장 회복', text)
    return text


def announcement(title, summary):
    """Coalesce a versioned rollout or a dated figure, not every update on that subject."""
    text = (title + ' ' + summary).replace('#', '')
    if re.search(r'정정|수정치|취소|연기|철회|종료|중단|지연|예정|revised|cancelled|postponed|outage', title, re.I):
        return None
    if summary and re.search(NETWORK, title, re.I) and scope(title) == DEV:
        # Reuse the launch key used by security reports and by team posts.
        lead = summary.splitlines()[0]
        if version(title) == version(lead):
            return security.announcement(title) or security.announcement(lead)
    if re.search(PHYSICAL, text, re.I) and re.search(CRYPTO, text, re.I):
        # Country-level figures in later paragraphs are not the global total.
        lead = text.splitlines()[0]
        totals = set(re.findall(r'(\d+)\s*(?:건|recorded|cases|attacks)', lead, re.I))
        periods = set(re.findall(r'\b(20\d\d)(?:년|\b)', lead))
        regions = set(re.findall(r'(\d+)\s*(?:개 국가|개국|countries)', lead, re.I))
        if len(periods) == len(totals) == len(regions) == 1:
            return INCIDENTS, next(iter(periods)), next(iter(totals)), next(iter(regions))
    if not re.search(r'원유\s*수입액', text) or re.search('전망|수정치|정정',text):
        return None
    years = set(re.findall(r'20\d\d(?=년)',text))
    amounts = set(re.findall(r'(?:수입액|수입 비용)[^\d\n]{0,10}(?:20\d\d년\s*)?([\d,.]+)\s*억\s*달러',text))
    if len(years)==len(amounts)==1 and re.search('한국|산업통상부|관세청|우리나라',text):
        return IMPORT, '한국', next(iter(years)), next(iter(amounts)).replace(',','')
    return None
