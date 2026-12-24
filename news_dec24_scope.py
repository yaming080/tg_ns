"""Additional institutional news from the December team review. Eligibility only."""
from datetime import datetime, timezone
import re

ENABLED_AT = datetime(2026, 12, 24, 12, 48, tzinfo=timezone.utc)
EVENING_ENABLED_AT = datetime(2026, 12, 24, 13, 30, tzinfo=timezone.utc)
PAYMENTS = '기관의 결제·정산 서비스 도입'
TOKENIZATION = '금융기관의 실물자산 토큰화·유통 사업'
ACCESS = '제도권 거래·담보·상장 상품의 구체적 진전'
RULES = '디지털자산 법안·감독 조치와 인준'
ADOPTION = '포트폴리오 네트워크의 토큰화 자산 활용 실적'
STATEMENT = '실명 금융·산업 책임자의 새 정책·사업 발언'
MACRO = '주요국 금리 결정과 물가·고용 지표 발표'

ASSETS = (r'\b(?:XRP|XRPL|XLM|Stellar|Cardano|ADA|Bitcoin|BTC|Ethereum|ETH|TRON|TRX|BNB|'
          r'SHIB|XRP Ledger|USDC|USDT|RLUSD)\b|리플|스텔라|비트코인|이더리움|카르다노|에이다|트론')
DIGITAL = r'crypto|blockchain|digital assets?|CBDC|stablecoins?|암호화폐|가상자산|디지털\s*자산|블록체인|스테이블코인'
INSTITUTION = (r'\bbanks?\b|bank\b|securities\b|brokerage|exchange\b|\b(?:DBS|BNY|UBS|JCB|Visa|KDAC|DTCC|SWIFT|'
               r'Nasdaq|BlackRock|Bitwise|Kraken|Payward|Coinbase|Binance|Mastercard|Securitize|Nomura|'
               r'Fidelity|RedotPay|Mercado Pago|Circle|xStocks|Stripe)\b|은행|(?<!토큰)증권|카카오페이|네이버페이|'
               r'코인베이스|소시에테제네랄|거래소|결제사|카드사|바이낸스|나스닥|블랙록|비트와이즈|시큐리타이즈')
ACTION = (r'\b(?:launch\w*|rolls? out|start\w*|enabl\w*|issu(?:es?|ed|ance)|partner\w*|signs?|'
          r'pilot\w*|integrat\w*|expand\w*|debut\w*|offer\w*|test(?:s|ing|ed)?|adopt\w*|introduc\w*)\b|'
          r'출시|최초|도입|맞손|시험|시범|실증|추진|확대|개시|발행|가동|제휴|협력|통합|체결|상용화|맡는다|착수')
RWA = r'\bRWA\b|tokeni[sz]ed (?:US |U\.S\. )?(?:assets|treasur|fund|securit)|토큰화.{0,8}(?:자산|국채|펀드|증권)'
EXCLUDE = (r'sponsored|advertorial|presale|airdrop|giveaway|promo code|zero (?:platform )?fees|price (?:target|prediction)|'
           r'\b(?:touts?|free bonus|raffle|price chart|discount code|paid content|discounted fees|bearish|plunge\w*|crash\w*)\b|'
           r'심사 불발|상장 불발|출시 무산|주가 급등|역대 최저|거래량 감소|주가 하락|최대.{0,10}수익|이벤트 참여|수수료 무료|보너스|증정|선착순|예치 보상|수익률 보장|'
           r'\b(?:rumou?r|rumou?red|unconfirmed|whales?|liquidations?|price analysis|weekly recap|muted debut|price drops?|weekly drop|zero transactions)\b|'
           r'\b[a-z0-9]+[/_-](?:USDT|USDC|BTC|ETH)\b|거래쌍|급락|폭락|상장폐지|목표가|고래|청산|사전판매|협찬|광고|시세 분석|미확인|루머|'
           r'\b(?:SUI|Dogecoin|Avalanche|Polygon|Litecoin|Polkadot)\b|수이|도지코인|폴리곤|아발란체')

def _institution_scope(story):
    title = str(story.get('title') or '')
    has = lambda pattern: re.search(pattern, title, re.I) is not None
    if not title or has(EXCLUDE):
        return ''
    # A comparison headline alone is ambiguous. Only its own brief can supply
    # the missing RWA subject, never a sidebar, a trailing tag or a price move.
    if has(r'\b(?:Stellar|XLM|XRPL|XRP Ledger|Cardano|TRON)\b|스텔라|리플레저|카르다노|트론') and has(
            r'\b(?:passed|surpass\w*|overtakes?|dethrones?|rank\w*|top[- ]?\d+|hits?|crosses?)\b|추월|돌파|탈환|점유율|[0-9]+위'):
        brief = str(story.get('desc') or '')[:300]
        if not has(r'\b(?:market cap|price|rally|crash)\b|시총|시가총액|가격|급등') and (
                has(RWA) or (re.search(RWA, brief, re.I) and re.search(r'\d', brief))):
            return ADOPTION
    if has(r'\bSOL\b|Solana|솔라나'):
        return ''
    if has(r'\b(?:Senate|Congress|SEC|CFTC|OCC|FCA|AUSTRAC|central bank|regulator|parliament)\b|'
           r'금융위|금융당국|국회|중앙은행|상원|하원|금감원|금융감독원|국세청'):
        if has(r'crypto|digital assets?|stablecoin|CBDC|가상자산|암호화폐|디지털자산|스테이블코인|보관형 지갑|SEC and CFTC') and has(
                r'\b(?:proposes?|approves?|enacts?|passes|extends?|confirms?|cancels?|adopts?|mandates?)\b|'
                r'인준|발의|가결|의결|규제.{0,8}손본다|기준 마련|법안.{0,6}통과|의무화|인가 (?:취소|승인)|압류.{0,28}보관'):
            return RULES
    if not has(r'forecast|expected to|likely|odds|appears|reacts|set to|would|could|전망|가능성|확률|예고|예측|예상된다|방침|기조|향방|효과|[?]'):
        # Require a decision by a central bank or a released economic number.
        lead = r'^\s*(?:\[[^\]]{1,10}\]\s*)?(?:\d{1,2}월\s*)?'
        if (has(lead + r'(?:The )?(?:ECB|Fed(?:eral Reserve)?|Bank of (?:Japan|England|Korea))\s+'
                       r'(?:cuts|raises|holds|keeps|hikes) (?:its )?(?:key )?(?:interest )?rates?\b')
                or has(lead + r'(?:(?:美|미국|中|중국|日|일본)\s*)?(?:ECB|한국은행|한은|일본은행|유럽중앙은행|영국은행|연준|美|미국|中|중국)'
                              r'[\s,]*(?:기준|정책|예금)금리.{0,20}(?:인상|인하|동결)')
                or has(lead + r'(?:美|미국|中|중국|유로존|일본|한국|U\.?S\.?\b|Eurozone|Japan|China).{0,20}'
                              r'(?:CPI|PCE|소비자물가|실업수당 청구|비농업 고용).{0,24}\d[\d.,]*\s*(?:%|만|건|명)')):
            return MACRO
    if has(r'Powell|Lagarde|Brian Armstrong|Brad Garlinghouse|Larry Fink|파월|라가르드|브라이언\s*암스트롱|'
           r'갈링하우스|래리\s*핑크|(?:Coinbase|Ripple|BlackRock|코인베이스|리플|블랙록)\s*CEO') and has(
           r'says?|announc|confirms?|(?:밝|발표|발언)|["“]') and has(
           r'custody|tokeni[sz]|settlement|regulat|stablecoin|스테이블코인|토큰화|결제망|수탁|디지털자산 규제'):
        return STATEMENT
    if not has(INSTITUTION) and not has(r'wholesale CBDC|도매형 CBDC'):
        return ''
    if has(ACTION) and has(r'stablecoin|CBDC|\b(?:USDC|USDT|RLUSD|Binance Pay)\b|스테이블코인|바이낸스페이') and has(
            r'payments?|settlement|transfers?|retail.{0,40}pilot|pilot.{0,40}retail|remittance|card spending|checkout|QR code|결제|정산|송금|카드|접근성|유통|가맹'):
        return PAYMENTS
    if (has(ACTION) or has(r'\btokeni[sz]es\b')) and has(
            r'tokeni[sz](?:ation|ed|es)|토큰화|토큰증권') and has(
            r'gold|equit|assets?|securities|stocks?|bond|treasur|fund|deposit|Securitize|토큰증권|주식|채권|펀드|예금|국채|자산|실물'):
        return TOKENIZATION
    if has(ASSETS+'|'+DIGITAL) and has(ACTION) and has(
            r'trading|trades\b|brokerage|custody|거래 서비스|거래 개시|수탁|보관·관리|거래 지원'):
        return ACCESS
    return ''


def product_scope(title):
    """A new institutional product can be named without the issuer in the headline."""
    if re.search(EXCLUDE, title, re.I) or not re.search(ASSETS, title, re.I):
        return ''
    if re.search(r'\b(?:Solana|SOL)\b|솔라나', title, re.I):
        return ''
    if re.search(r'(?:new use case|pilot|accepts?|now|adds?).{0,45}(?:loan collateral|collateral for loans)|'
                 r'(?:futures|ETP|ETF).{0,16}(?:listed on|lists on|to list on|begins trading on)|'
                 r'heads to.{0,28}stock exchange.{0,60}(?:investors|Bitwise)|'
                 r'담보.{0,18}(?:시범|기업금융|대출 출시)|(?:선물|ETP|ETF).{0,22}(?:거래 개시|신규 상장|상장 확정)', title, re.I):
        return ACCESS
    return ''


def scope(story):
    return _institution_scope(story) or product_scope(str(story.get('title') or ''))


def evening_scope(title):
    """Last-resort subject match only. Keep normal market, promo and safety checks."""
    has = lambda pattern: re.search(pattern, title, re.I) is not None
    if not title or has(EXCLUDE) or has(
            r'\b(?:Solana|SOL|HYPE|Hyperliquid|Aptos|Chainlink|Zcash|could|might|should|rumors?|'
            r'price|rally|prediction|whales?|buy|sell|delisting|roundup|recap|referral|cancel\w*|denies|fails?)\b|'
            r'솔라나|하이퍼리퀴드|앱토스|체인링크|전망|가능성|루머|추천|매수|매도|시황|시세|브리핑|급등|'
            r'무산|중단|실패|철회|취소|부인|[?]'):
        return ''
    bank = has(r'\bbanks?\b|bank\b|\b(?:BOJ|ECB|MUFG|Mizuho|SMBC|Nomura)\b|은행|한은|미즈호|노무라')
    if (bank and has(r'blockchain|distributed ledger|tokeni[sz]ed deposits?|블록체인|분산원장|토큰화\s*예금')
            and has(r'\b(?:settlements?|clearing|payments?|transfers?)\b|결제|정산|송금')
            and has(r'\b(?:tests?|tested|testing|pilots?|trials?|launch\w*)\b|실증|시범|시험|테스트|가동')):
        return '은행의 블록체인 결제·정산 실증'
    if ((bank or has(r'asset manage(?:r|ment)|investment firm|securities|자산운용|증권사|금융그룹'))
            and has(r'\bETFs?\b|상장지수펀드') and has(r'tokeni[sz](?:ation|ing|ed|e)\b|토큰화')
            and has(r'\b(?:explor\w*|study|studies|pilots?|tests?|MOU|agree\w*|signs?)\b|검토|모색|협약|실증|추진')):
        return '금융기관의 ETF 토큰화 검토·실증'
    if (has(r'\b(?:Binance|Coinbase|Kraken|Bybit)\b|바이낸스|코인베이스|크라켄|바이비트')
            and (bank or has(r'금융|자산운용|\bfinancial\b'))
            and has(r'\bRWA\b|실물자산|자산 토큰화|asset tokeni[sz]ation')
            and has(r'\bMOU\b|양해각서|협약\s*체결|맞손.{0,35}협력')):
        return '거래소와 금융기관의 실물자산 토큰화 협력'
    if ((bank or has(r'금융지주|금융그룹|(?:KB|신한|하나|우리|NH|농협|BNK|DGB|iM|JB)금융|증권사|자산운용'))
            and has(r'(?:디지털\s*자산|가상자산)\s*(?:전담\s*)?(?:조직|부서|본부|사업부|센터|팀)\s*(?:신설|출범|설립)|'
                    r'\b(?:forms?|creates?|establish\w*|launch\w*)\b.{0,30}digital[- ]assets? (?:unit|division|team)\b')):
        return '금융사의 디지털자산 전담 조직 신설'
    if (has(r'crypto(?:currency)?|digital assets?|암호화폐|가상자산|디지털\s*자산')
            and has(r'brokerage|broker\b|중개|수탁|보관·관리|장외거래|대출')
            and has(r'\b(?:grants?|secures?|receives?|wins?)\b.{0,50}\b(?:licen[cs]e|approval)\b|'
                    r'예비\s*승인|예비\s*인가|최종\s*승인|(?:인가|승인|면허)\s*획득|중개\s*허가')
            and not has(r'신청|불허|반려|거절|철회|취소|보류|denied|reject|revok')):
        return '가상자산 사업자의 중개·수탁 예비 승인 또는 허가'
    if (has(r'crypto|stablecoins?|USDT|USDC|암호화폐|가상자산|스테이블코인|코인으로')
            and has(r'utility bills?|공과금|전기·수도요금') and has(r'payments?|결제|납부')
            and has(ACTION) and has(INSTITUTION + r'|Bybit|바이비트|BitPay|비트페이')):
        return '암호화폐 공과금 납부 서비스 도입'
    if (has(r'\b(?:court|judge)\b|법원|재판부') and has(r'crypto|\bcoin\b|암호화폐|가상자산|코인')
            and has(r'\b(?:fraud|ponzi|scam|laundering)\b|사기|자금세탁')
            and has(r'\bsentences?\b.{0,90}\b(?:years?|prison|jail)\b|징역.{0,18}선고')
            and not has(r'\b(?:faces?|seeks?|requests?)\b|구형|선고\s*(?:예정|연기)')):
        return '법원의 암호화폐 사기·자금세탁 사건 선고'
    if (has(r'crypto|stablecoins?|GENIUS Act|디지털자산|가상자산|암호화폐|스테이블코인')
            and has(r'\b(?:Treasury|SEC|central bank|regulator)\b.{0,45}\bfinali[sz]es?\b.{0,45}\brules?\b|'
                    r'\bTreasury (?:gives|grants) stablecoin issuers\b.{0,30}\bgrace period\b|'
                    r'\bsigns?\b.{0,40}\b(?:law|bill)\b.{0,60}\btax\w*|\bsigns?\b.{0,40}\btax law\b|'
                    r'\blegali[sz]es crypto\w*\b.{0,45}\bnew law\b.{0,30}\btax\b|'
                    r'법안.{0,15}서명|(?:재무부|금융위|중앙은행|금융당국|SEC).{0,50}(?:공동\s*감독\s*체계\s*마련|감독\s*(?:규정|기준)\s*확정)')):
        return '가상자산 세법 서명·감독 규정 확정'
    return ''


def guidance(title):
    extra = evening_scope(title)
    category = scope({'title':title}) or extra
    if not category and re.search(r'(?:stellar|XLM|스텔라).{0,30}(?:passed|surpassed|추월)', title, re.I):
        category = ADOPTION
    if not category:
        return ''
    details = ''
    if category == extra:
        details = '''
검토·실증과 출시, 예비 승인과 최종 인가, 구형과 선고를 엄격히 구별한다. 조직 신설만으로 서비스 개시를 추정하지 않는다.
ETF 토큰화는 금융기관의 실제 공동 사업·검토가 핵심일 때만 심사한다. 특정 코인 홍보나 가격 기사는 제외한다.
참여사 명단이나 설명만 추가한 재보도는 제외한다. 새 단계의 근거와 대상·기간·혜택의 적용 조건은 생략하지 않는다.
'''
    return f'''
추가 심사 범위 — {category}. 원문에서 기관·서비스·대상·새로운 단계가 확인될 때만 허용한다.
기관 또는 정부의 구체적 결정·시범·협력은 지정 코인명이 없어도 심사한다. 예측시장 감독과 인준은 가격 전망이 아니다.
거래소의 단순 거래쌍 추가, 순위만 바뀐 시황과 투자 조언은 제외한다. 토큰화 자산 실적은 원문의 금액·점유율·대상 자산 등 실제 활용 근거가 필요하다.
방침·제안·시범·계약·출시를 구분하고 발언은 실명과 맥락을 명시한다. 포트폴리오 악재, 비대상 코인 중심 기사, 광고·루머·중복 금지는 그대로 적용한다.
''' + details
