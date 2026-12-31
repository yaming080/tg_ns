"""Reject outside-portfolio project adoption disguised by collateral tickers."""
import re

# The same symbols govern article relevance and visible assets in photos.
PORTFOLIO_COINS = ('BTC', 'ETH', 'XRP', 'XLM', 'ADA', 'TRX', 'BNB', 'BCH', 'SHIB', 'ETC', 'FLR', 'ATHENA', 'ENA', 'USDC', 'USDT')

POLICY = 'asset-subject-20261230-1'
# Distinct project names; ambiguous English words/tickers (LINK, OP, NEAR,
# DOT, PI) deliberately require semantic review rather than substring matching.
OUTSIDE_PROJECTS = (
    ('SUI', r'Sui|수이'), ('SOL', r'Solana|솔라나'),
    ('DOGE', r'Dogecoin|도지코인'), ('AVAX', r'Avalanche|아발란체'),
    ('DOT', r'Polkadot|폴카닷'), ('POL', r'Polygon|폴리곤'),
    ('LINK', r'Chainlink|체인링크'), ('LTC', r'Litecoin|라이트코인'),
    ('ATOM', r'Cosmos|코스모스'), ('ARB', r'Arbitrum|아비트럼'),
    ('OP', r'Optimism|옵티미즘'), ('APT', r'Aptos|앱토스'),
    ('HYPE', r'Hyperliquid|하이퍼리퀴드'), ('HBAR', r'Hedera|헤데라'),
    ('TAO', r'Bittensor|비트텐서'), ('AAVE', r'Aave|에이브'),
    ('PEPE', r'Pepe|페페코인'), ('BONK', r'Bonk|봉크코인'),
    ('INJ', r'Injective|인젝티브'), ('TIA', r'Celestia|셀레스티아'),
)

GUIDANCE = '''
최우선 포트폴리오 범위 보완: 코인 이름이 등장하는지와 새 소식의 주체를 구별하라.
도리 포트폴리오는 BTC, ETH, XRP, XLM, ADA, TRX, BNB, BCH, SHIB, ETC, FLR, ENA, ATHENA, USDC, USDT다. 수이(SUI)는 포트폴리오가 아니다.
수이 등 포트폴리오 밖 코인·체인의 자체 사업, 채택, 제휴, 플랫폼·메인넷 출시, 자금 유치, 생태계 확대가 기사의 중심이면 제외한다. BTC 담보·비트코인 보유 기업·USDC 결제·ETH 거래 지원이 나온다는 것만으로 포트폴리오 기사로 허용하지 않는다.
구체적 제외 예: Bitcoin treasury companies get two Anchorage routes into Sui's Hashi. BTC를 팔지 않고 현금을 조달하는 내용이어도 수이 해시 플랫폼의 신규 참여·도입이 중심이므로 SKIP. 수이 이름을 지우고 BTC 금융 서비스 뉴스처럼 바꾸면 안 된다.
제목에 수이가 없어도 원문에서 해당 서비스가 수이 체인의 생태계 확대임이 드러나면 같은 기준을 적용한다. 본문뿐 아니라 제목·원문을 함께 보고 판단한다.
원문 검토에서는 위 범주이면 allowed_category=false, publish=false. 기관 채택·결제·토큰화의 일반 허용 규칙보다 이 제한이 우선한다. 발행사/기업이 유명하다는 이유로 예외를 만들지 않는다.
반면 ETH 기관 스테이킹 서비스에 SOL도 함께 지원되는 경우처럼 포트폴리오 자산의 직접적인 새 서비스가 주제이고 비포트폴리오 코인은 병렬 지원 대상에 불과한 경우는 원문으로 확인해 심사한다. 포트폴리오 프로토콜 자체의 새 기능·제휴를 다른 체인 이름이 배경에 나온다는 이유만으로 제외하지 않는다.
외부 체인의 자체 실적·보고서가 주제이면 제외한다. 예를 들어 솔라나의 스테이블코인 이동액, DEX 거래액, 가동률, 지갑 수, 처리량은 USDC·USDT나 달러 금액이 있어도 솔라나 소식이다. 제목이나 본문에서 체인명만 지우거나 다른 사진을 써서 통과시키지 않는다. 이 제한이 개별 통계 허용 기준보다 우선한다.
포트폴리오 체인의 자료나 여러 체인을 합산한 시장 통계, 금융기관의 독립적인 결정·실제 배당 지급은 근거가 있으면 심사한다. 외부 체인이 단순 지급 경로·비교 항목이면 그 자체의 실적을 덧붙이지 않고, 외부 코인의 사진·티커 태그도 허용하지 않는다.
일반 규제·거시경제·금융기관 뉴스가 중심이면 코인 이름 없이도 기존 범위에 따라 심사한다. 하단의 고정 BTC 해시태그는 기사 선정 근거가 아니다. 암호화폐 관련성이 불분명하거나 새 사업 주체를 확인할 수 없으면 보류한다.
'''


# A network's performance report is still about that network when the unit
# happens to be USDC. Keep real-world payments, policy and comparisons distinct.
_METRIC = re.compile(
    r'(?:이동|전송|이체|송금|거래|결제|대출|차입|판매)\s*(?:액|량|대금|금액|건수|규모|총액)|'
    r'가동률|무중단|(?:스테이블코인|USDC|USDT)\s*거래\s*처리|'
    r'(?:활성|신규)\s*(?:지갑|계정|주소)|(?:지갑|계정|주소|이용자|사용자|트랜잭션)\s*수|'
    r'처리량|처리\s*건수|예치\s*총액|수수료\s*수익|거래\s*(?:처리\s*)?속도|'
    r'\b(?:uptime|throughput|tps|tvl|(?:wallet|user|account|address|transaction) counts?|(?:active|new|unique) (?:addresses|users|wallets)|'
    r'(?:trading|transaction|transfer|payment|stablecoin|DEX|on.chain) volumes?|'
    r'(?:stablecoins?|USDC|USDT) (?:transfers?|transactions?|flows?|borrowing|movements?|payments?|volume)|'
    r'(?:transfers?|flows?|volume) (?:of|in) (?:stablecoins?|USDC|USDT)|'
    r'(?:fee|protocol) revenue|collectibles sales|(?:processed|settled|moved|handled)\s+\$?[\d,.]+'
    r'[^.!?]{0,35}\b(?:stablecoins?|USDC|USDT))\b|'
    r'(?:스테이블\s*코인|USDC|USDT)(?:이|가|을|를)?\s*(?:[\d,.]+\s*조?\s*달러\s*)?(?:이동|전송|이체|송금)',
    re.I)
_PERFORMANCE = re.compile(
    r'(?:네트워크|메인넷|생태계|온체인)\s*(?:현황|성과|실적|성장세|통계|결산|이용\s*지표)|'
    r'\b(?:state of the network|(?:network|ecosystem|on.chain) (?:performance|activity|statistics|metrics|growth)|'
    r'year in review)\b', re.I)
_MEASURE = re.compile(r'\d|사상\s*최|신기록|역대|돌파|달성|집계|증가|감소|보고서|'
                      r'\b(?:record|hit[s]?|surge[ds]?|reach\w*|grow\w*|rise[sn]?|report)\b', re.I)
_BROAD_TOTAL = re.compile(r'전체\s*(?:시장|체인|네트워크)|시장\s*전체|여러\s*체인|전\s*세계|'
                          r'(?:체인|네트워크)별|체인\s*합산|\b(?:market.wide|all chains|across (?:\d+|multiple|all) '
                          r'(?:chains|blockchains|networks)|global stablecoin)\b', re.I)
_INDEPENDENT = re.compile(
    r'정부|재무부|감독기관|금융결제원|금융위|금감원|금융당국|은행|증권사|규제기관|'
    r'\b(?:banks?|regulators?|government|treasury department|payments? firm|financial institution)\b', re.I)
# Ignore ambiguous tickers such as LINK, OP and DOT in ordinary prose.
_METRIC_PROJECTS = tuple(
    (symbol, re.compile(r'(?<![A-Za-z0-9가-힣])(?:' + names +
                        (r'|(?-i:' + symbol + ')' if symbol not in {'LINK', 'OP', 'DOT', 'POL', 'HYPE', 'NEAR', 'BASE'} else '') +
                        r')(?![A-Za-z0-9])', re.I))
    for symbol, names in (*OUTSIDE_PROJECTS, ('TON', r'The Open Network|톤코인'),
                          ('LDO', r'Lido DAO Token|라이도(?:다오)?\s*토큰|리도(?:다오)?\s*토큰'),
                          ('BASE', r'Base(?: L2| network| chain)|(?-i:Base)(?=\s+(?:stablecoin|USDC|USDT|DEX)|[’\x27]s)|(?<=on )Base|베이스(?:체인| 네트워크)'),
                          ('NEAR', r'Near Protocol|니어프로토콜'), ('SEI', r'Sei Network|세이 네트워크'))
)
_PORTFOLIO_NETWORK = re.compile(
    r'이더리움|비트코인|트론|스텔라|리플|카르다노|에이다|플레어|'
    r'(?<![A-Za-z0-9])(?:Ethereum|ETH|Bitcoin|BTC|Tron|TRX|Stellar|XLM|XRP[L]?|Ripple|BNB|'
    r'Cardano|ADA|BCH|SHIB|ETC|Flare|FLR|ENA|Ethena)(?![A-Za-z0-9])', re.I)


def outside_metric_reason(title, lead=''):
    """Reject an outside network's own usage figures, not incidental settlement rails."""
    title = re.sub(r'\s+', ' ', (title or '').replace('#', '')).strip()
    first = re.split(r'(?<=[.!?])\s+|\n+', (lead or '').replace('#', '').strip()[:600], 2)
    intro = ' '.join(first[:2])
    text = title if not intro else title + ' ' + intro
    if not (_PERFORMANCE.search(text) or (_METRIC.search(text) and _MEASURE.search(text))):
        return ''
    # A portfolio network report or a market-wide study may name a competitor.
    # A quoted founder, bank action or stock dividend is a separate event.
    if re.search(r'주식.{0,12}배당|규제\s*의무|과징금|조사\s*착수|'
                 r'\b(?:dividends?|investigates?|fines?|sanctions?)\b', title, re.I):
        return ''
    if not (_METRIC.search(title) or _PERFORMANCE.search(title) or _PERFORMANCE.search(intro)):
        return ''
    primary = _PORTFOLIO_NETWORK.search(title) or _INDEPENDENT.search(title)
    broader = _BROAD_TOTAL.search(title)
    for symbol, pattern in _METRIC_PROJECTS:
        subject = pattern.search(title)
        reference = subject or pattern.search(intro)
        if not reference:
            continue
        if primary and (not subject or primary.start() < subject.start()):
            continue
        if broader and (not subject or broader.start() < subject.start()
                        or re.search(r'합산|across |전체\s*시장', title, re.I)):
            continue
        if not subject:
            # A title without the network needs attribution in the article's lead.
            if _BROAD_TOTAL.search(intro) or _PORTFOLIO_NETWORK.search(intro[:reference.start()]):
                continue
            if not (_PERFORMANCE.search(intro) or _METRIC.search(intro)):
                continue
        return f'포트폴리오 외 {symbol} 네트워크 자체 실적·이용 지표 중심'
    return ''


def outside_coin_reason(text, *, tagged_only=False):
    """Never promote a non-portfolio asset in a hashtag or a newly admitted topic."""
    tags = re.findall(r'#([a-zA-Z0-9가-힣_]+)', text)
    for symbol, pattern in _METRIC_PROJECTS:
        if any(tag.upper() == symbol or pattern.fullmatch(tag) for tag in tags):
            return f'포트폴리오 외 {symbol} 태그'
        if not tagged_only and pattern.search(text):
            return f'포트폴리오 외 {symbol} 자산 포함'
    return ''


def outside_project_reason(story):
    """High precision project ownership/adoption gate, before model calls.

    Parallel asset support is intentionally not a blanket blacklist. Broader
    context is handled by the existing source review with GUIDANCE above.
    """
    title = str(story.get('title', '') or '')
    lead = str(story.get('article_text') or story.get('desc') or '')
    # Explicit ETF closures identify the underlying coins, not incidental
    # payment networks. Reject mixed outside-coin funds before paid review.
    if (re.search(r'(?<![A-Za-z])ETFs?(?![A-Za-z])|상장지수펀드', title, re.I)
            and re.search(r'\b(?:clos(?:e[sd]?|ures?|ing)|liquidat\w*|shut\w*)\b|청산|상장폐지|운용\s*종료', title, re.I)):
        outside = outside_coin_reason(title)
        if outside:
            return outside
    performance = outside_metric_reason(title, lead)
    if performance:
        return performance
    for symbol, names in OUTSIDE_PROJECTS:
        name = r'(?<![A-Za-z0-9가-힣])(?:' + names + r')(?![A-Za-z0-9])'
        if not re.search(name, title, re.I):
            continue
        ownership = name + r"(?:['’]s\s+|의\s*|\s+기반\s*)"
        destination = r'\b(?:into|via|through|built on|powered by)\s+' + name
        adoption = r'launch|mainnet|platform|ecosystem|partner|adopt|joins?|contribut|routes?|treasury|collateral|출시|메인넷|플랫폼|생태계|제휴|도입|참여|담보|금융망|서비스'
        if re.search(r'^\s*(?:\[[^\]]+\]\s*)?' + name, title, re.I) and re.search(adoption, title, re.I):
            return f'포트폴리오 외 {symbol} 사업·채택 중심'
        if (re.search(ownership, title, re.I) or re.search(destination, title, re.I)) and re.search(adoption, title, re.I):
            return f'포트폴리오 외 {symbol} 플랫폼·생태계 도입 중심'
        # Explicit "USDC launches on Sui" expands the outside chain, not USDC itself.
        on_chain = (r'\b(?:on|to)\s+' + name + r'(?:\b|\s+network)|' + name + r'(?:에서|에)\s*.{0,35}(?:출시|도입|배포)')
        if re.search(on_chain, title, re.I) and re.search(r'launch|deploy|expand|출시|도입|배포', title, re.I):
            return f'포트폴리오 외 {symbol} 체인 서비스 도입 중심'
    return ''
