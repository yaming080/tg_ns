"""Headline routing and source checks for operational and public-policy changes."""
import re
from datetime import datetime, timezone
from functools import lru_cache

from news_asset_scope import outside_coin_reason
import news_public_milestones as milestones
import news_followup_events as followups

ENABLED_AT = datetime(2027, 1, 1, 12, 58, tzinfo=timezone.utc)

CERT = '가상자산사업자 인증·심사 변경'
NETWORK = '주요 원장 보안 변경'
HALT = '보안 사고에 따른 서비스 중단'
WITHHOLD = '거래소의 고객 원천징수 조건'
ORDER = '거래 플랫폼의 법원 명령 위반 제재'
FILING = '은행의 가상자산 업무 신고'
EXPIRY = '거래소 계약 만기 규정 변경'
KIOSK = '암호화폐 자동화기기 이용자 보호 규정'
VALIDATOR = '네트워크 검증자 등록 규칙'
TARIFF = '국가 간 관세·수입 제한 변경'
RESPONSE = '무역 제한에 대한 당국의 공식 대응'
STATEMENT = '분쟁 후 지도자의 첫 공개 입장'
CUSTODY = '실명 전문가의 디지털자산 보관 지침'
CARDS = '결제기관의 보안 통제 변경'
SECURITIES = '토큰증권 제도 시행'
BANK = '금융기관별 규제 개편 추진'
WAGE = '법정 최저임금과 연동 급여'
CREDIT = '기부금·지역화폐 세제와 지원 변경'
SAVINGS = '정책형 금융계좌 세제 변경'
RENT = '청년 주거비 지원 기준 변경'
INSURANCE = '고용보험 가입 기준 변경'

FINANCE_START = datetime(2027, 1, 1, 22, 50, tzinfo=timezone.utc)
LENDING_CASE = '가상자산 대출업 인허가 수사'
LOAN_ACCESS = '금융기관 대출 취급 대상 변경'
DIPLOMACY = '분쟁 당사국 외교 회의 추진'
SYSTEM_CHECK = '금융권 전산 보안 점검 및 대응'
TAX_RELIEF = '법인·사업자 세제 특례 변경'
CAPITAL = '금융사 자본 구조 변경 의결'
TAX_TALKS = '국제기구 디지털 기업 과세 협상'
BANK_TECH = '은행 경영진의 인공지능 업무 개편 발표'
FINANCE_NOTES = {
    LENDING_CASE: '수사기관과 대상 사업자를 명시한다. 등록 위반 혐의와 유죄 확정을 구분하고 과거 강제청산 수치는 생략한다.',
    LOAN_ACCESS: '시행 금융기관, 대출 종류, 변경된 이용 자격과 예외를 밝힌다. 신청과 승인 보장을 구분한다.',
    DIPLOMACY: '외무 당국이 밝힌 참가국과 회의 단계만 쓴다. 초청 계획을 개최나 합의로 확대하지 않는다.',
    SYSTEM_CHECK: '장애 공포와 일반 대비 요령은 생략하고 금융당국이 밝힌 점검 대상과 실제 조치만 쓴다. 추진 중인 면책은 확정으로 쓰지 않는다.',
    TAX_RELIEF: '세목과 적용 대상, 시행일을 명시한다. 상시화와 한시 연장을 구분한다.',
    CAPITAL: '의결 주체와 방식, 규모를 적는다. 액면 감액을 주식 병합으로 혼동하지 않는다. 주가 반응은 생략한다.',
    TAX_TALKS: '국제기구와 발언자를 명시한다. 합의 촉구나 협상 재개를 과세 확정으로 쓰지 않는다.',
    BANK_TECH: '실명 책임자와 은행의 구체적인 업무 개편 계획을 쓴다. 선언을 서비스 개시로 표현하지 않는다.',
}

NOTES = {
    **followups.NOTES,
    **milestones.NOTES,
    **FINANCE_NOTES,
    CERT: '신규 신청과 기존 접수분을 구분하고 심사 기관을 명시한다.',
    NETWORK: '서명·결제 등 실제 바뀐 검증 규칙을 쓴다. 투표와 실제 적용을 구분한다.',
    HALT: '중단된 기능과 운영 주체를 적고 안전 여부는 운영 측 발언으로만 쓴다.',
    WITHHOLD: '적용 지역과 서류 미비 조건, 대상 금액과 비율을 쓴다. 의무와 가능성을 구분한다.',
    ORDER: '법원·관할과 위반한 명령, 제재를 적는다. 일일 제재와 일시금을 합산하지 않는다.',
    FILING: '은행의 업무 신고와 실제 개시를 구분한다. 신고 수를 서비스 개시 수로 쓰지 않는다.',
    EXPIRY: '제출한 계약 규정의 변경점과 만기를 쓴다. 제출을 승인으로 쓰지 않는다.',
    KIOSK: '관할과 시행일, 이용자별 거래 한도나 환불 조건을 명시한다.',
    VALIDATOR: '업그레이드에서 바뀌는 등록 조건과 기존 검증자 적용 여부를 구분한다.',
    TARIFF: '대상국·품목과 조치, 시행 단계를 쓴다. 서명과 발효를 구분한다.',
    RESPONSE: '어느 정부가 어떤 무역 제한에 어떻게 대응했는지 쓴다. 예고는 시행과 구분한다.',
    STATEMENT: '공격은 배경이다. 발표자와 첫 공개 발언의 내용만 요약한다.',
    CUSTODY: '발언자 실명과 구체적인 자산 보호 권고를 인용한다. 가격 평가는 생략한다.',
    CARDS: '기관명과 내부 통제 등 구체적인 조치를 쓴다. 사업 준비와 운영을 구분한다.',
    SECURITIES: '종합 기사에서도 토큰증권 관련 법·제도의 시행 시점과 변경만 요약한다.',
    BANK: '제안한 금융기관 또는 협회와 차등 적용 기준을 쓴다. 추진과 실제 시행을 구분한다.',
    WAGE: '법정 임금과 적용 시점, 직접 연동되는 급여만 다룬다.',
    CREDIT: '대상 지역과 공제·할인 조건을 구분하고 지역별 최대 혜택을 일반화하지 않는다.',
    SAVINGS: '국내 금융계좌 유형과 세제 적용 요건을 쓴다. 개별 상품 추천은 제외한다.',
    RENT: '월세 지원 대상 연령·소득·재산 조건과 적용 시점을 구분한다.',
    INSURANCE: '소득·시간 등 고용보험 가입 기준과 시행일을 명시한다.',
}
TOPICS = {
    **followups.TOPICS,
    **milestones.TOPICS,
    LENDING_CASE: ('경찰','검찰','금융당국','빗썸','거래소','가상자산','대부업','대출','수사'),
    LOAN_ACCESS: ('주택담보대출','주담대','가계대출','전세대출','신용대출','비회원','대출','새마을금고','신협','은행'),
    DIPLOMACY: ('외무장관','외교장관','외무부','외교부','이란','미국','사우디아라비아','카타르','휴전','회담'),
    SYSTEM_CHECK: ('금융위원회','금융보안원','금융감독원','금융권','전산망','보안패치','전산장애','보안','해킹'),
    TAX_RELIEF: ('법인세','소득세','배당소득세','부가가치세','세액공제','과세특례','농업법인','중소기업','소상공인'),
    CAPITAL: ('무상감자','유상감자','유상증자','액면가','보험사','주주총회','자본금','재무건전성'),
    TAX_TALKS: ('유엔','OECD','G20','디지털세','과세','조세','AI','미국','중국','빅테크'),
    BANK_TECH: ('은행장','인공지능','AI','시중은행','디지털전환','금융서비스','업무자동화'),
    CERT: ('금융보안원','가상자산사업자','정보보호관리체계','ISMS','한국인터넷진흥원','보안인증'),
    NETWORK: ('XRP레저','XRPL','이더리움','거래서명','결제채널','보안','검증자','개정안'),
    HALT: ('릴레이프로토콜','블록체인','크로스체인','해킹','브리지','거래소','출금','서비스중단'),
    WITHHOLD: ('미국','국세청','원천징수','매도대금','암호화폐','세금','거래소'),
    ORDER: ('법원','워싱턴주','미국','칼시','폴리마켓','예측시장','제재금','거래중단'),
    FILING: ('독일','미카','MiCA','협동조합은행','유럽연합','암호화폐','가상자산','은행'),
    EXPIRY: ('코인베이스','파생상품','ETF','주식','만기','선물계약','상품선물거래위원회'),
    KIOSK: ('미국','플로리다주','암호화폐','ATM','키오스크','거래한도','환불'),
    VALIDATOR: ('이더리움재단','이더리움','검증자','헤고타','업그레이드','출금','스테이킹'),
    TARIFF: ('미국','관세','중국','캐나다','자동차','수입','통상','트럼프'),
    RESPONSE: ('중국','상무부','미국','자동차','수입','관세','수출','통상'),
    STATEMENT: ('쿠바','라울카스트로','미국','대통령','공습','성명','휴전','국방부'),
    CUSTODY: ('블록스트림','아담백','개인키','지갑','보안','콜드월렛','수탁'),
    CARDS: ('KB국민카드','신한카드','카드사','제로트러스트','접근통제','정보보호','전산망'),
    SECURITIES: ('한국','토큰증권','블록체인','전자증권법','자본시장법','STO','발행','유통'),
    BANK: ('저축은행중앙회','저축은행','금융위원회','정책보증대출','차등규제','서민금융','자산규모'),
    WAGE: ('한국','최저임금','구직급여','실업급여','산재보험','출산급여','고용노동부'),
    CREDIT: ('행정안전부','행안부','고향사랑기부금','지역사랑상품권','세액공제','지역화폐'),
    SAVINGS: ('한국','ISA','생산적금융','개인종합자산관리계좌','비과세','분리과세','배당소득'),
    RENT: ('한국','청년월세지원','기준중위소득','청년','월세','무주택','국토교통부'),
    INSURANCE: ('한국','고용보험','근로복지공단','근로시간','고용노동부','근로자','월보수'),
}

# A headline selects a candidate. Confirm the underlying action independently
# in source sentences and again in the generated Korean copy.
LEDGER = r'XRP\s*(?:L(?:edger)?|레저)|이더리움|Ethereum|비트코인|Bitcoin'
PLATFORM = r'거래소|exchange|코인베이스|Coinbase|Kraken|크라켄|바이낸스|Binance|업비트|Upbit'
COIN = r'가상\s*자산|디지털\s*자산|암호화폐|비트코인|bitcoin|crypto|virtual currency|digital assets?'
ACTION = r'개편|변경|확대|도입|강화|신설|인상|인하|시행|적용|시작|완화|상향|하향|늘리|달라지|오른다|축소|조정|→'
TRADE = r'관세|(?:수출|판매|수입).{0,15}(?:금지|제한)|tariff|(?:import|export|sales?) ban'
RETORT = r'반발|보복|맞대응|대응\s*조치|retaliat|countermeasures'
LEADER = r'대통령|총리|의장|국가\s*주석|최고\s*지도자|국방장관|카스트로|젤렌스키|트럼프|president|prime minister'
CONFLICT = r'공습|침공|휴전|폭격|교전|airstrike|invasion|ceasefire'
FIRST = r'(?:첫|처음|최초|first).{0,30}(?:메시지|성명|연설|담화|발언|입장|statement|address|message)'
COURT = r'법원|판사|court|judge|contempt'
SECURE = r'보안|안전|보호|보관|개인키|지갑|custody|secur|protect|wallet'
CUSTODIAN = r'아담\s*[백벡]|Adam Back|브래드\s*갈링하우스|Brad Garlinghouse|리처드\s*텅|Richard Teng|브라이언\s*암스트롱|Brian Armstrong'
CARD = r'카드사|카드업계|(?:국민|신한|우리|하나|롯데|삼성|현대|농협|비씨|BC)카드'
PAYMENT = r'고향사랑\s*기부|지역\s*(?:화폐|사랑\s*상품권)'
MACHINE = r'(?:암호화폐|가상자산|비트코인|crypto|bitcoin|virtual currency)\s*(?:ATM|키오스크|kiosk)'
AMOUNT = r'\d[\d,.]*\s*(?:원|만|%|세|달러|개월|년|시간)|\$\s*\d'
LENDER = r'은행|금고|농협|수협|신협|신용협동조합|금융사|bank|credit union'
MORTGAGE = r'주담대|주택\s*담보\s*대출|가계\s*대출|전세(?:자금)?\s*대출|신용\s*대출|mortgage'
ACCESS = r'다시|재개|허용|완화|확대|제한|중단|축소|변경|resume|reopen|ease|restrict|suspend'
FOREIGN = r'외(?:무|교)(?:부|장관|차관)|국무장관|foreign minister|foreign ministry|secretary of state'
MEETING = r'회의|회담|협상|중재|초청|대화|meeting|talks|summit|invit'
PARTY = r'(?<![가-힣])이란|이스라엘|우크라이나|러시아|쿠바|북한|가자지구|팔레스타인|레바논|수단|시리아|휴전|종전|평화\s*협상|Iran|Israel|Ukraine|Russia|Cuba|North Korea|Gaza|ceasefire|peace talks'
TAXPAYER = r'기업|법인|농업인|조합원|사업자|소상공인|자영업|상공인|벤처'
FISCAL = r'법인세|배당소득세|부가가치세|부가세|취득세|양도세|세액\s*공제|조세\s*특례|과세\s*특례'
CAPITAL_CHANGE = r'(?:무상|유상)?감자|유상증자|자본금\s*(?:감소|확충)|액면\s*감액'
MULTILATERAL = r'유엔|국제연합|\bUN\b|United Nations|OECD|G20|경제협력개발기구'
AI_TECH = r'인공지능|\bAI\b|AI기업|AI은행|AI전환|artificial intelligence'
CRYPTO_LOAN = (r'코인베이스|업비트|빗썸|바이낸스|크라켄|코인원|코빗|가상자산|암호화폐|Bithumb|Upbit|Coinbase|Binance|Kraken|crypto', r'대부업|대출|대여|lend|loan')
INQUIRY = r'수사|조사|입건|압수수색|investigat|probe|questioned'
LICENSE = r'무등록|미등록|무허가|무인가|등록 없이|등록.{0,8}위반|unregistered|unlicensed|without.{0,25}(?:registra|licen)'
AUTHORITY = r'경찰|검찰|수사기관|금융당국|금감원|police|prosecutor|regulator|authorities'
BANKING = r'은행|금융사|금융권|증권사|보험사|손해보험|손보|생명보험|화재보험|카드사|캐피탈|금융지주'
FINANCE_HEAD = {
    LENDING_CASE: (*CRYPTO_LOAN, INQUIRY, LICENSE),
    LOAN_ACCESS: (LENDER, MORTGAGE, ACCESS),
    DIPLOMACY: (FOREIGN, MEETING, PARTY, r'추진|초청|예정|개최|개시|합의|재개|발표|제안|invit|announc|agree|plans?|resume'),
    SYSTEM_CHECK: (BANKING + r'|금융위|금융보안원|금감원', r'보안|전산|망\s*장애|해킹|먹통|사이버', r'점검|대응|검사|패치|복구|대책|조사|보안\s*강화'),
    TAX_RELIEF: (FISCAL, r'감면|공제|특례|비과세', r'상시|연장|일몰|폐지|신설|확대|전환|축소|시행', TAXPAYER),
    CAPITAL: (BANKING, CAPITAL_CHANGE, r'의결|결의|승인|결정|가결'),
    TAX_TALKS: (MULTILATERAL, r'과세|조세|디지털세|tax', AI_TECH + r'|빅테크|디지털\s*기업|big tech|tech giants', r'촉구|제안|협상|합의|urges?|calls? for|negotiat|deal'),
    BANK_TECH: (r'은행장|은행.{0,12}(?:대표|CEO|행장)', AI_TECH, r'전환|개편|재설계|재편|자동화', r'선언|발표|취임|착수|계획'),
}

HEAD = {
    CERT: (COIN, r'ISMS|정보보호\s*관리체계', r'심사|심의|인증|인계'),
    NETWORK: (LEDGER, r'보안|security|signature|서명|결제\s*채널', r'업데이트|적용|활성화|강화|boost|activat|upgrad|tighten'),
    HALT: (r'프로토콜|거래소|브리지|protocol|bridge|' + PLATFORM, r'해킹|침해|공격|hack|exploit|breach', r'중단|정지|halt|paus|suspend|stopped', r'서비스|출금|입출금|거래|service|withdrawal|operation|transfer'),
    WITHHOLD: (PLATFORM, r'원천징수|withhold', r'검증|미제출|서류|신고|세금|W-?\d|tax|verifi|\d+%'),
    ORDER: (r'칼시|폴리마켓|Kalshi|Polymarket|예측\s*시장|prediction market|' + PLATFORM, COURT, r'제재금|벌금|과태료|fine[ds]?|penalty'),
    FILING: (r'은행|bank', r'미카|MiCA', r'신고|통지|notif|filing'),
    EXPIRY: (PLATFORM, r'만기|expir', r'선물|계약|파생상품|contract|futures|derivative', r'설정|변경|규정|제출|sets?|changes?|files?'),
    KIOSK: (MACHINE, r'규정|한도|규제|환불|시행|rule|refund|law|limit'),
    VALIDATOR: (LEDGER, r'검증자|validator', r'신규|등록|중단|생성|creat|registr|stop|deprecat'),
    STATEMENT: (LEADER, CONFLICT, FIRST),
    RESPONSE: (TRADE, RETORT, r'정부|상무부|통상부|중국|미국|한국|캐나다|일본|유럽연합|minister|government|China|Canada'),
    TARIFF: (TRADE, r'대통령|총리|정부|백악관|트럼프|행정부|president|Trump|government', ACTION + r'|서명|예고|인상|impose|raise|signs?|announc'),
    CUSTODY: (CUSTODIAN, COIN, SECURE, r'해야|강조|경고|촉구|권고|조언|urges?|warns?|calls for'),
    CARDS: (CARD, r'보안|접근통제|전산망|제로트러스트', ACTION + r'|재편|재정비|착수'),
    SECURITIES: (r'토큰\s*증권|증권형\s*토큰|\bSTO\b', r'시행|발효|법제화'),
    BANK: (r'은행|금융위|금융감독원', r'차등|규모별|비례|규모에\s*따라.{0,16}(?:다르|다르게|달리)', r'규제|감독|건전성', ACTION + r'|추진|제시|검토'),
    WAGE: (r'최저\s*임금', ACTION + r'|결정|확정|고시', AMOUNT + r'|급여'),
    CREDIT: (PAYMENT, r'공제|할인|지원율', ACTION + r'|차등|달리'),
    SAVINGS: (r'(?<![A-Za-z])ISA(?![A-Za-z])|개인종합자산관리계좌|청년(?:도약계좌|미래적금)', r'과세|공제|세제|조세', ACTION),
    RENT: (r'청년', r'월세|주거비', r'지원', ACTION, AMOUNT + r'|기준|소득'),
    INSURANCE: (r'고용보험', r'가입|적용\s*대상', AMOUNT + r'|기준|요건'),
}

HEAD.update(FINANCE_HEAD)

PROOF = {
    LENDING_CASE: (*CRYPTO_LOAN, AUTHORITY, INQUIRY, LICENSE),
    LOAN_ACCESS: (*FINANCE_HEAD[LOAN_ACCESS], r'회원|차주|가입|보유|무주택|가구|소득|자격|대상|한도|연소득|members?|borrowers?|households?|eligib|income'),
    DIPLOMACY: FINANCE_HEAD[DIPLOMACY],
    SYSTEM_CHECK: (r'금융위원회|금융위|금융보안원|금융감독원|금감원|금융당국|중앙은행', r'금융사|금융권|은행|금융기관|증권사|보험사', r'접속|접점|취약점|망분리|패치|전산|보안|사이버', r'점검|검사|조사|도입|시행|조치|의무화'),
    TAX_RELIEF: FINANCE_HEAD[TAX_RELIEF],
    CAPITAL: (*FINANCE_HEAD[CAPITAL], r'주주총회|주총|이사회|액면|자본금|주당|\d+\s*(?:대|억|조|주)'),
    TAX_TALKS: (MULTILATERAL, r'조세|과세|디지털세|tax', FINANCE_HEAD[TAX_TALKS][2], r'의장|사무총장|장관|대표|chair|secretary.general|minister', r'합의|촉구|협상|제안|agreement|negotia|urges?|calls? for|called for|deal'),
    BANK_TECH: (r'은행|행장', AI_TECH, r'업무|일하는\s*방식|영업점|여신\s*심사|고객\s*서비스|내부\s*통제', r'개편|재설계|전환|재편|자동화'),
    CERT: (COIN, r'ISMS|정보보호\s*관리체계', r'심사|심의', r'맡|담당|이관|위탁|전담|변경|신규|인계'),
    NETWORK: (LEDGER, r'서명|결제\s*채널|signature|payment channel|취약점|vulnerabilit', r'적용|강화|활성화|패치|activat|stricter|patch|deployed'),
    HALT: HEAD[HALT],
    WITHHOLD: (PLATFORM, HEAD[WITHHOLD][1], r'신고|확인|미제출|TAX|W-?\d|verifi', r'매도|대금|거래|proceeds|sale|payment'),
    ORDER: (HEAD[ORDER][0], COURT, HEAD[ORDER][2], r'위반|불이행|모독|violat|contempt|injunction'),
    FILING: (r'은행|bank|lender', HEAD[FILING][2], r'미카|MiCA|ESMA', r'주문|중개|업무|서비스|orders?|services?|trading'),
    EXPIRY: (PLATFORM, HEAD[EXPIRY][1], HEAD[EXPIRY][2], r'제출|신고|규정|변경안|변경|설정|file[sd]|amend|set|rule'),
    KIOSK: (MACHINE, r'한도|요건|환불|제한|limit|refund|cap|require|takes? effect', r'거래|이용자|고객|customer|transaction|user', r'제한|요건|한도|환불|limit|refund|cap|require'),
    VALIDATOR: (LEDGER, HEAD[VALIDATOR][1], r'신규|등록|생성|new|creation|deposit', r'중단|종료|제한|불가|변경|폐지|stop|clos|end|disable|deprecat'),
    RESPONSE: (TRADE, RETORT, r'정부|상무부|대통령|통상부|외교부|총리|minister|government|president', r'발표|예고|밝혔|경고|성명|시행|warn|announc|said'),
    TARIFF: (TRADE, HEAD[TARIFF][1], HEAD[TARIFF][2], r'포고령|행정명령|서명|공표|발표|확정|시행|인상하기로|공식|proclamation|executive order|signed|announced'),
    STATEMENT: (LEADER, CONFLICT, FIRST, r'촉구|강조|밝혔|호소|전했|지시|선언|요구|said|urged|called for'),
    CUSTODY: (CUSTODIAN, COIN, SECURE, r'소액|보유분|개인키|보안\s*기준|콜드|백업|private key|backup|cold storage|small'),
    CARDS: (CARD, r'접근\s*통제|제로\s*트러스트|망\s*분리|다중\s*인증|마이크로세그멘테이션', ACTION + r'|추진|착수|구축|준비'),
    SECURITIES: (*HEAD[SECURITIES], r'제도|법|개정', r'\d+\s*(?:월|일)|상반기|하반기|분기|내년|올해'),
    BANK: (*HEAD[BANK][:3], r'도입|제시|추진|개편|개선|논의|검토|제안|적용'),
    WAGE: (r'최저\s*임금', r'시간당|시급|급여|시간급', AMOUNT, ACTION + r'|올라|오름|고시|결정|확정'),
    CREDIT: (PAYMENT, r'세액공제|할인|지원율', ACTION + r'|차등|달리|권역별|지원↑'),
    SAVINGS: (*HEAD[SAVINGS], r'계좌|요건|조건|유지|이자|배당|가입'),
    RENT: (r'청년', r'월세|주거비', r'지원', r'소득|재산|무주택', AMOUNT),
    INSURANCE: (r'고용보험', r'가입|대상', r'보수|소득|근로시간|월급', AMOUNT),
}
NOISE = re.compile(
    r'단순\s*시황|협찬|낚시|허위|가짜뉴스|루머|미확인|재조명|가격\s*전망|가상\s*시나리오|추측|예상|추천|특가|주가|폭등|급등|급락|목표가|매수세|투자\s*전략|홍보|사설|광고|[?？]'
    r'|\b(?:rumou?rs?|forecast|predictions?|speculation|sponsored|presale|rally|price target|price analysis|could|might)\b', re.I)
DENIED = re.compile(
    r'사실무근|확정된\s*바\s*없|(?:시행|제출|중단|발표|도입|추진|적용|변경|확대|부과|활성화|강화|이관).{0,7}(?:취소|철회|보류|무산|부인|하지\s*않|되지\s*않|사실이\s*없)'
    r'|(?:did not|has not|never|not yet|denies)\s+(?:activat|halt|paus|fil|chang|rais|implement|announc|suspend)', re.I)
# Require matching names when a headline actually identifies an operator,
# network or speaker. Generic "exchange" is insufficient to support a name.
NAMES = (
    r'코인베이스|Coinbase', r'크라켄|Kraken', r'바이낸스|Binance', r'업비트|Upbit',
    r'릴레이\s*프로토콜|Relay Protocol', r'칼시|Kalshi', r'폴리마켓|Polymarket',
    r'XRP\s*(?:L(?:edger)?|레저)', r'이더리움|Ethereum', r'비트코인|bitcoin',
    r'아담\s*[백벡]|Adam Back', r'갈링하우스|Garlinghouse', r'암스트롱|Armstrong', r'텅\b|Richard Teng',
    r'카스트로|Castro', r'젤렌스키|Zelensky', r'금보원|금융보안원', r'저축은행',
    r'플로리다|Florida', r'독일|German', r'캐나다|Canada|Canadian', r'중국|China|Chinese',
)


# Check the institution in the headline against the supporting passage and
# caption. Do not turn a common job title or an unrelated name into a tag.
INSTITUTION = re.compile(
    r'(?<![가-힣A-Za-z])(?:[가-힣A-Z]{2,8}(?:은행|손해보험|손보|생명보험|화재보험)|새마을금고|신협|수협|농협)')
GENERIC = {'시중은행', '중앙은행', '저축은행', '국내은행', '지방은행', '인터넷은행', '외국은행'}
ACTORS = (r'빗썸|Bithumb', r'코인원|Coinone', r'코빗|Korbit', r'(?<![가-힣])이란|Iran', r'이스라엘|Israel',
          r'러시아|Russia', r'우크라이나|Ukraine', r'유엔|United Nations|\bUN\b', r'OECD|경제협력개발기구')


def finance_labels(kind, title, text):
    labels = []
    for name in INSTITUTION.findall(title):
        if name in GENERIC:
            continue
        if name.endswith('손보') and name[:-2] + '손해보험' in text:
            name = name[:-2] + '손해보험'
        if kind == BANK_TECH and name + '장' in text:
            name += '장'
        if name in text:
            labels.append(name)
    if kind == BANK_TECH:
        person = re.search(r'(?<![가-힣])([가-힣]{3,4})\s+(?:신임\s*)?[가-힣A-Z]+은행장', title)
        if person and person[1] not in ('새로운', '차기', '신임', '차기신임') and person[1] in text:
            labels.append(person[1])
    return labels


def _matches(text, *pats):
    return all(re.search(p, text, re.I) for p in pats)


@lru_cache(maxsize=4096)
def scope(title):
    if not title or DENIED.search(title) or outside_coin_reason(title):
        return ''
    specific = followups.scope(title)
    if specific:
        lead = title
        if specific == followups.TANKER:
            lead = re.sub(r'[.…⋯]+.{0,8}유가.{0,10}급등$', '', title)
        if not NOISE.search(lead):
            return specific
    if NOISE.search(title.replace('?', '').replace('？', '')):
        return ''
    milestone = milestones.scope(title)
    if milestone:
        return milestone
    if '?' in title or '？' in title:
        return ''
    # A signed tariff can draw a conditional reply in the same headline.
    if _matches(title, *HEAD[TARIFF]) and re.search(r'관세.{0,24}(?:%|인상|인하)|tariffs?.{0,16}%|포고령', title, re.I):
        return TARIFF
    kind = next((k for k, pats in HEAD.items() if _matches(title, *pats)), '')
    if kind in FINANCE_NOTES and re.search(
            r'무산|철회|부인|부결|관측|전망|특판|판촉|사은품|경품|이벤트|가입\s*혜택|한정\s*판매|(?:planning|talks?) denied|\b(?:denies|promotion|promotional|giveaway)\b', title, re.I):
        return ''
    # Governance scheduling and mainnet activation are separate events.
    if kind == NETWORK and re.search(r'투표|표결|제안|예정|vot(?:e|ing)|ballot|propos|planned|postpon', title, re.I):
        return ''
    return kind


def _supports(kind, title, text):
    if not _matches(text, *PROOF[kind]) or DENIED.search(text):
        return False
    if kind in FINANCE_NOTES:
        if re.search(r'(?:의결|조사|초청|추진|전환|상시화|합의|재개|발표)(?:을|를|에)?\s*(?:무산|철회|부인|하지\s*않|사실무근)|부결|미의결', text):
            return False
        if any(re.search(p, title, re.I) and not re.search(p, text, re.I) for p in ACTORS):
            return False
        if kind in (BANK_TECH, CAPITAL, LOAN_ACCESS):
            names = set(INSTITUTION.findall(title)) - GENERIC
            if any(name.replace('손해보험', '손보') not in text.replace('손해보험', '손보') for name in names):
                return False
    return all(not re.search(p, title, re.I) or re.search(p, text, re.I) for p in NAMES)


def evidence_reason(kind, title, parts, body):
    if kind in followups.NOTES:
        return followups.evidence_reason(kind, title, parts, body)
    if kind in milestones.NOTES:
        return milestones.evidence_reason(kind, title, parts, body)
    if outside_coin_reason(body):
        return '원문에 비지정 자산'
    if kind == FILING and not _matches(body, *HEAD[FILING]):
        return '원문에서 신고 근거 미확인'
    for sentence, passage in parts:
        if _supports(kind, title, sentence):
            return ''
        if _matches(sentence, *PROOF[kind][:2]) and _supports(kind, title, passage):
            return ''
    return kind + ' 원문에서 주체와 세부 조치 확인 불가'


def caption_reason(kind, title, body, text):
    if kind in followups.NOTES:
        reason = followups.caption_reason(kind, title, body, text)
        if reason:
            return reason
    elif kind in milestones.NOTES:
        reason = milestones.caption_reason(kind, title, body, text)
        if reason:
            return reason
    elif not _supports(kind, title, text) or outside_coin_reason(text):
        return kind + ' 요약에 주체 또는 구체적인 조치 누락'
    if not set(re.findall(r'\d+(?:\.\d+)?(?=\s*%)', text)) <= set(re.findall(r'\d+(?:\.\d+)?(?=\s*%)', body)):
        return '요율·비율 원문 불일치'
    if kind in (NETWORK, VALIDATOR) and re.search(r'가격|시세|상승장|차트|목표가', text):
        return '네트워크 변경과 무관한 가격 논평'
    if kind == LENDING_CASE and (not re.search(r'혐의|의혹|여부|의심', text)
                                 or re.search(r'유죄|위법\s*확정|강제\s*청산', text)):
        return '수사 단계와 위반 확정 구분 필요'
    if kind == DIPLOMACY and re.search(r'추진|계획|초청|invit|plan', title, re.I):
        if not re.search(r'추진|계획|예정|초청|제안', text) or re.search(r'개최(?:했|함)|합의\s*도출|타결', text):
            return '외교 회의 추진 단계 확인 필요'
    if kind == TAX_TALKS and re.search(r'촉구|제안|urges?|calls? for', title, re.I):
        if not re.search(r'촉구|제안|요청|강조', text) or re.search(r'타결|확정|합의에\s*도달', text):
            return '국제 과세 합의 촉구와 확정 구분 필요'
    if kind == SYSTEM_CHECK and ('면책' in text or '면제' in text) and '면책' in body and '추진' in body:
        if not re.search(r'추진|검토|계획', text):
            return '제재 면책 추진 단계 확인 필요'
    if kind == BANK_TECH and not re.search(r'은행장|행장|CEO', text):
        return '은행 경영진의 발언 주체 누락'
    if kind == LOAN_ACCESS and re.search(r'누구나|무조건|모든\s*고객', text):
        return '대출 적용 대상 일반화'
    if kind == WITHHOLD and re.search(r'\b(?:may|can|could)\b|수 있', title + body[:900], re.I):
        if '수 있' not in text or not re.search(r'미제출|미확인|않|없|누락|미완료', text):
            return '원천징수 가능성과 적용 조건 누락'
    if kind == FILING and re.search(r'(?:시작|개시|출시|승인|허가)(?!\s*(?:여부|와|와는|전|가 아))', text):
        return '은행의 신고와 영업 개시 구분 필요'
    if kind in (BANK, EXPIRY, TARIFF, RESPONSE, CARDS, VALIDATOR) and _matches(
            title + body[:750], r'추진|제시|검토|예고|준비|미정|제출|amendment|filed|will\b'):
        if not re.search(r'추진|제시|검토|계획|예고|준비|미정|예정|확정되지|제출|방침|시행되면', text):
            return kind + ' 시행 전 단계 확인 필요'
    if kind == CUSTODY and not re.search(r'강조|주장|권고|설명|밝힘|발언|경고|촉구|조언|말함', text):
        return '자산 보호 권고의 발언자 귀속 누락'
    if kind in (WAGE, CREDIT, RENT, INSURANCE, SAVINGS, KIOSK) and re.search(
            r'누구나|무조건|전\s*국민|모든\s*(?:고객|근로자|청년)|일괄\s*적용', text):
        return '정책 적용 조건 일반화'
    return ''


def announcement(title, summary):
    """Only coalesce reports sharing a concrete action, terms and party."""
    text = (title + ' ' + summary).replace('#', '')
    if re.search(r'철회|번복|정정|재개|취소|유예|연기|가결|확정|승인|정지 해제|revers|delay|extend|approv|resum|cancel|lifted', title, re.I):
        return None
    annual = milestones.announcement(title, summary)
    if annual:
        return annual
    # Stage changes still go through the regular event comparison.
    if _matches(text, LICENSE, INQUIRY, AUTHORITY, *CRYPTO_LOAN) and not re.search(
            r'입건|기소|송치|판결|처분|압수수색|종결|indict|raid|prosecut|charged|verdict', text, re.I):
        exchanges = [p for p in (*NAMES[:4], *ACTORS[:3]) if re.search(p, text, re.I)]
        if len(exchanges) == 1:
            return LENDING_CASE, exchanges[0], 'investigation'
    if _matches(text, r'무상감자', BANKING, r'의결|결의|가결') and not re.search(
            r'반대|부결|무산|변경|철회|취소|정정|완료|효력\s*발생', title):
        issuers = {x.replace('손해보험', '손보') for x in INSTITUTION.findall(text) if x not in GENERIC}
        ratios = set(re.findall(r'(\d+)\s*(?:대|:)\s*(\d+)', text))
        if len(issuers) == len(ratios) == 1:
            return CAPITAL, next(iter(issuers)), '무상감자', next(iter(ratios))
    if _matches(text, r'원천징수|withhold', r'W-?9\b', r'매도대금|sale proceeds'):
        firms = [i for i, name in enumerate(NAMES[:4]) if re.search(name, text, re.I)]
        rates = set(re.findall(r'(\d+(?:\.\d+)?)\s*%', text))
        if len(firms) == len(rates) == 1 and _matches(text, r'미확인|미제출|미검증|않은|without|unverified|lack'):
            return WITHHOLD, firms[0], 'W-9', next(iter(rates))
    if _matches(text, r'코인베이스|Coinbase', r'만기|expir', r'ETF', r'계약|contract', r'만기.{0,10}설정|sets?|규정\s*변경안'):
        count = re.search(r'계약\s*(\d+)종|(\d+)\s+(?:stock and ETF |perpetual )+contracts', text, re.I)
        year = re.search(r'(20\d\d)\s*(?:년?\s*만기|expiry|년\s*\d+월)', text, re.I)
        if count and year:
            return EXPIRY, 'Coinbase', count[1] or count[2], year[1]
    return None
