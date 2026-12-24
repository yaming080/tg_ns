"""Additional team topics. Scope only admits a story for normal editorial review."""
import re
from datetime import datetime, timezone

ENABLED_AT = datetime(2026, 12, 24, 21, 17, tzinfo=timezone.utc)
STAKE = '금융기관의 비트코인 보유 기업 지분 공시'
DENIAL = '실명 인사의 비트코인 매도설 반박'
PLACEMENT = '주요 매체의 디지털자산 광고 게재 보도'
MOBILE = '모바일 기기의 암호화폐 지갑 보안 경고'
AD = r'\b(?:ads?|advertising|advertisements?)\b|광고'
HEDGE = r'\b(?:put|call)\s+(?=options?\b)|(?:풋|콜)\s*(?=옵션)'
EXCLUDE = (r'sponsored|advertorial|presale|airdrop|giveaway|promo code|price (?:target|prediction)|'
           r'\b(?:rumored to|unconfirmed|whales?|liquidations?|price analysis|technical analysis|'
           r'might|will|forecast|SUI|DOGE|Solana)\b|시세 분석|목표가|가격 전망|협찬|증정|사전판매|수이|도지코인|솔라나')


def scope(title):
    has = lambda p: bool(re.search(p, title, re.I))
    if not title or has(EXCLUDE):
        return ''
    if (has(r'\b(?:J\.?P\.?\s*Morgan|Goldman Sachs|Morgan Stanley|BlackRock|Fidelity)\b|JP모건|골드만삭스|모건스탠리|블랙록|피델리티')
            and has(r'\b(?:MicroStrategy|MSTR|Strategy Inc|Bitcoin treasury (?:firm|company)|Bitcoin holder)\b|'
                    r'(?-i:\bStrategy\b)(?! (?:Fund|ETF))|스트래티지|비트코인 보유 (?:기업|회사)')
            and has(r'\b(?:increases?|raises?|boosts?|expands?|doubles?)\b.{0,35}\b(?:stake|holdings?|position|bet)\b|지분.{0,14}(?:확대|늘려|증가)')
            and not has(r'\b(?:options?|derivatives?|rumou?rs?|share price)\b|주가|옵션|매수설')):
        return STAKE
    if (has(r'Scaramucci|Saylor|Brian Armstrong|Larry Fink|스카라무치|마이클\s*세일러|브라이언\s*암스트롱|래리\s*핑크')
            and has(r'\b(?:Bitcoin|BTC)\b|비트코인')
            and has(r'debunks?|refutes?|denies|dismisses?|반박|일축|부인')
            and has(r'sell(?:ing|[- ]off)?|dumping|매도|매각')
            and has(r'rumou?rs?|claims?|루머|매도설|매각설|주장')):
        return DENIAL
    if (has(r'\b(?:XRP|Ripple|Bitcoin|BTC)\b|리플|비트코인')
            and has(r'\b(?:Wall Street Journal|WSJ|Financial Times|New York Times)\b|월스트리트저널|파이낸셜타임스|뉴욕타임스')
            and has(AD + r'|takes center stage') and not has(r'price|rally|급등|전망')):
        return PLACEMENT
    if (has(r'\b(?:iPhone[s]?|iOS|Android)\b|아이폰|안드로이드')
            and has(r'(?:crypto(?:currency)?|bitcoin|BTC)\s+wallet|(?:가상자산|암호화폐|비트코인)\s*지갑')
            and has(r'drain|theft|steal|stolen|탈취|도난|유출') and not has(r'how to|사용법|방법')):
        return MOBILE
    return ''


def evidence_reason(kind, story):
    title = story.get('title') or ''
    body = story.get('article_text') or ''
    evidence = body or story.get('desc') or ''
    if body and story.get('_source_kind') == 'rss_description':
        return '팀원 유형 원문 미확보'
    if kind == STAKE:
        if not re.search(r'\bstake\b|shares|지분|보유 주식', title + ' ' + evidence, re.I):
            return '기관 지분 변동 확인 불가'
        if body and not re.search(r'\b(?:Bitcoin|BTC|MSTR|MicroStrategy)\b|비트코인|스트래티지', body, re.I):
            return '비트코인 보유 기업 근거 부족'
        if body and not re.search(r'\b13F\b|\bfilings?\b|disclos|공시|보유 보고서', body, re.I):
            return '기관 지분 공시 근거 부족'
    if kind == PLACEMENT and not re.search(AD, evidence if body else title + ' ' + evidence, re.I):
        return '광고 게재 사실 확인 불가'
    if kind == DENIAL and body and not re.search(r'debunk|refut|denie|false|baseless|dismiss|반박|허위|일축|부인', body, re.I):
        return '매도설 반박 근거 부족'
    if kind == MOBILE and body and not re.search(r'security|investigation|advisory|warn|보안|조사|경고', body, re.I):
        return '보안 경고 근거 부족'
    return ''


def market_check_text(kind, text):
    # Keep "options market", expiry, strike and positioning checks intact.
    return re.sub(HEDGE, '', text, flags=re.I) if kind == STAKE else text


NOTES = {
    STAKE: '공시상 주식 보유량 변동을 기준일과 비교 기간별로 구분한다. 당일 매수나 코인 직접 매수로 바꾸지 않는다. 풋옵션 등 중요한 반대 포지션을 함께 밝히되 동기를 단정하지 않는다.',
    DENIAL: '실명 인사가 무엇을 반박했는지 귀속한다. 미확인 매도설을 사실이나 실제 매도로 전달하지 않는다.',
    PLACEMENT: '독립 보도가 확인한 광고의 게재 매체와 위치만 전달한다. 매체의 추천·제휴로 해석하지 않는다. 유료 기사와 광고 문구는 제외한다.',
    MOBILE: '보안 조사 주체와 영향을 받는 기기·조건을 한정한다. 모든 기기나 코인 자체의 결함으로 확대하지 않는다. 원문이 권고한 보호 조치만 소개한다.',
}


def guidance(title):
    kind = scope(title)
    return f'\n{kind} 보도 지침. {NOTES[kind]}\n' if kind else ''
