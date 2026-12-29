"""Source-backed cyber incident reports, network tests and bank sandbox measures."""
from datetime import datetime, timezone
from decimal import Decimal
from functools import lru_cache
import re

from news_dec26_scope import ASSET, _all
import news_digital_policy as digital
import news_finance_events as finance
import news_verified_events as verified

# Apply only to newly eligible routes, never replay the previous feed.
ENABLED_AT = datetime(2026, 12, 29, 7, 35, tzinfo=timezone.utc)
ASSESSMENT = '공공기관의 가상자산 탈취 평가'
TIMELINE = '거래소 사고의 사전 활동 조사 결과'
TRIAL = '금융당국의 은행 블록체인 실증 특례'
TESTNET = '주요 네트워크의 보안 시험망 가동'
NOTES = {
    ASSESSMENT: '기관이 발표한 새 평가의 출처, 대상, 기간, 탈취액과 통화를 보존한다. '
                '추산은 기관의 추산으로 쓰고 기간 표현은 원문을 따른다. 같은 사건 누계나 단순 피해액 수정은 제외한다.',
    TIMELINE: '원문에 실명이 있는 분석 기관에 귀속해 거래소와 사고 전 활동 기간을 쓴다. '
              '사전 활동을 실제 침해 기간이나 다른 거래소 피해로 바꾸지 않는다. '
              '제목보다 본문이 덜 정밀하면 본문의 보수적인 기간과 최소·약 등의 조건을 쓴다. 공격 절차는 쓰지 않는다.',
    TRIAL: '어느 당국이 금융사에 허용하려는 블록체인 시범 업무인지, 신청·심사·추진 단계를 명시한다. '
           '스테이블코인 제외 등 제한을 보존하고 전면 허용이나 시행 완료로 쓰지 않는다.',
    TESTNET: '실제로 가동한 시험망의 이름과 네트워크, 보안 테스트 목적을 명시한다. 테스트넷을 메인넷으로 '
             '쓰거나 기술의 안전성이 입증됐다고 표현하지 않는다. 검증자 수를 이용자 수로 쓰지 않는다.',
}
TOPICS = {
    ASSESSMENT: ('국가정보원', '국정원', '북한', '라자루스', 'FBI', '가상자산', '암호화폐', '탈취'),
    TIMELINE: ('비트오케이', 'BitOK', '체이널리시스', '엘립틱', '거래소', '해커', '보안', '해킹', '조사'),
    TRIAL: ('금융위원회', '금융위', '금융당국', '은행', '블록체인', '망분리', '규제특례', '스테이블코인'),
    TESTNET: ('테스트넷', '시험망', '개발망', '보안', '양자내성암호', '양자내성', '양자컴퓨팅', '검증자'),
}

AGENCIES = {
    'nis': r'국가정보원|국정원|\b(?:NIS|National Intelligence Service)\b',
    'fbi': r'연방수사국|\b(?:FBI|Federal Bureau of Investigation)\b',
    'police': r'경찰청|국가수사본부|\bNational Police Agency\b',
    'un': r'유엔|국제연합|\b(?:UN|United Nations)\b',
}
ANALYSTS = {**AGENCIES, 'bitok': r'비트\s*오케이|(?<![a-z])BitOK(?![a-z])',
            'chainalysis': r'체이널리시스|\bChainalysis\b', 'elliptic': r'엘립틱|\bElliptic\b',
            'trm': r'티알엠\s*랩스|TRM\s*랩스|\bTRM Labs\b', 'certik': r'서틱|\bCertiK\b',
            'slowmist': r'슬로우미스트|\bSlowMist\b', 'peckshield': r'펙실드|\bPeckShield\b'}
GROUPS = {'dprk': r'북한|(?<![가-힣])北(?![가-힣])|\b(?:DPRK|North Korea[n]?)\b',
          'lazarus': r'라자루스|\bLazarus\b'}
THEFT = r'탈취|빼돌|도난|훔[친쳤쳐]|해킹|\b(?:stole[n]?|thefts?|steal[s]?|hacks?|hacking)\b'
ANNUAL = r'올해|올\s*한\s*해|지난해|작년|연간|20\d{2}년|\b(?:this year|last year|annual|in 20\d{2})\b'
NUMBER = r'\d[\d,]*(?:\.\d+)?'
AMOUNT = re.compile(rf'(?<![\d.])(\$)?\s*({NUMBER})\s*(?:(조)\s*(?:({NUMBER})\s*억)?|'
                    r'(억|만|trillion|billion|million|[mb]\b))?\s*(원|달러|won\b|dollars?\b|USD\b|KRW\b)?', re.I)
MULTIPLIER = {'만': 10**4, '억': 10**8, '조': 10**12, 'million': 10**6, 'billion': 10**9,
              'trillion': 10**12, 'm': 10**6, 'b': 10**9}
REPORT = (r'평가|조사|집계|분석|밝[혔힘]|보고서|공개|발표|확인|따르면|추산|'
          r'\b(?:says?|said|according to|found|reports?|reported|estimates?|investigation|analysis|analytics|traced|identified|confirmed)\b')
EXCHANGES = {**finance.ACTORS, **verified.EXCHANGES, '쿠코인': r'쿠코인|\bKuCoin\b'}
HACK = verified.INCIDENT + r'|해커|공격|\bhackers?\b'
BEFORE = (r'(?:공격|해킹|사고|침해|범행).{0,8}(?:이전|전|준비)|사전\s*(?:활동|탐색|조사|준비)|'
          r'\b(?:before|prior to|ahead of|prepar(?:e[ds]?|ing|ations?)|prepp(?:ing|ed)|probed|pre-attack)\b')
DURATION = re.compile(r'(?<![\d.])(\d{1,3})[ -]?(개월|달|주간?|일간|년간|years?\b|months?\b|weeks?\b|days?\b)', re.I)
BANKS = r'금융(?:권|사|회사|기관|위|당국)|은행|\b(?:banks?|banking|financial (?:institutions?|firms?))\b'
BLOCKCHAIN = r'블록체인|\bblockchain\b'
RELIEF = (r'특례|규제\s*(?:완화|예외)|시범.{0,14}허용|실증.{0,12}허용|'
          r'\b(?:exemptions?|sandbox|allow\w*|ease\w* .{0,22}restrictions?)\b')
EXEMPT = (r'스테이블\s*코인.{0,38}(?:제외|포함되지\s*않|대상.{0,7}아니)|'
          r'\b(?:exclud\w*|leaves? out|except|excluding).{0,18}stablecoins?\b|'
          r'\bstablecoins?\b.{0,85}\b(?:exclud\w*|outside|not included)\b')
SEPARATION = r'망\s*분리|network (?:separation|segmentation)'
TEST = r'테스트\s*(?:넷|네트워크)|시험망|개발망|데브넷|\b(?:devnet|testnet|test network)\b'
LIVE = r'가동|출시|개시|오픈|공개|출범|\b(?:launch(?:es|ed)?|goes live|went live|deploy(?:s|ed)|rolls? out)\b'
SECURITY = r'보안|양자\s*(?:내성|컴퓨)|\b(?:security(?!\s+tokens?)|post.quantum|quantum.safe|quantum.resistant)\b'
NOT_LIVE = (verified.PENDING + r'|(?:가동|출범|개시|출시|오픈)\s*(?:할\s*)?(?:계획|예정|추진|준비|예고|연기)|'
            r'\b(?:launch (?:planned|expected|scheduled)|has yet to|not live|to go live|will go live)\b')
NON_LOSS = (r'해킹\s*(?:방지|대응|예방)|예산|보상금|투자\s*(?:예정|계획)|'
            r'\b(?:budget|bounty|prevention|prevented|averted|foiled|rewards?)\b')
TEST_ID = re.compile(r'(?<![a-z0-9-])(?:[a-z][a-z0-9]*-)?(?:devnet|testnet)-\d+(?![a-z0-9-])', re.I)
FOLLOWUP = r'추가\s*(?:피해|탈취|집계)|피해액\s*(?:증가|수정)|누적|정정|기존\s*경고|\b(?:revised|corrections?|additional losses|ongoing|losses grow)\b'
DENIED = verified.DENIED + r'|미확인|인정하지\s*않|확인되지\s*않|\b(?:unconfirmed|unverified|speculation|did not|false report)\b'


def _has(pattern, text):
    return bool(re.search(pattern, text, re.I))


def _name(table, text):
    # A later mention of another exchange should not change the subject.
    hits = ((m.start(), k) for k, pat in table.items() if (m := re.search(pat, text, re.I)))
    return min(hits, default=(0, ''))[1]


def _period_text(text):
    return re.sub(r'\b(?:a|one) year and a half\b|1년\s*반', '18 months', text, flags=re.I)


def _duration(text):
    match = DURATION.search(_period_text(text))
    if not match:
        return None
    unit = match[2].lower()
    label = {'개월': 'm', '달': 'm', '주': 'w', '주간': 'w', '일간': 'd', '년간': 'y'}.get(unit, unit[0])
    return int(match[1]), label


def _amount(text):
    for match in AMOUNT.finditer(text):
        dollar, value, trillion, tail, unit, currency = match.groups()
        if not currency and not dollar:
            continue
        scale = MULTIPLIER.get((trillion or unit or '').lower(), 1)
        total = Decimal(value.replace(',', '')) * scale
        if tail:
            total += Decimal(tail.replace(',', '')) * MULTIPLIER['억']
        return ('KRW' if (currency or '').lower() in ('원', 'won', 'krw') else 'USD',
                format(total.normalize(), 'f'))
    return None


def _year(text):
    if _has(r'올해|올\s*한\s*해|\bthis year\b', text):
        return 'current'
    if _has(r'지난해|작년|\blast year\b', text):
        return 'previous'
    stamp = re.search(r'(?<!\d)(20\d\d)(?:년|\b)', text)
    return stamp[1] if stamp else 'annual'


def _assessment(title):
    return (_all(title, THEFT, ASSET, ANNUAL) and not _has(NON_LOSS, title) and _amount(title)
            and _name(GROUPS, title) and _name(AGENCIES, title))


def _sandbox(title):
    if not _all(title, BANKS, BLOCKCHAIN, RELIEF):
        return False
    # A network separation exemption is a specific Korean financial measure.
    if _has(r'망\s*분리', title):
        return True
    return bool((digital.PLACE.search(title) or digital.AUTHORITY.search(title))
                and _has(verified.PILOT + r'|결제|송금|\b(?:payments?|remittances?)\b', title))


@lru_cache(maxsize=4096)
def scope(title):
    if not title or _has(finance.EXCLUDE + '|' + DENIED + '|' + FOLLOWUP, title):
        return ''
    if _assessment(title):
        return ASSESSMENT
    if _all(title, HACK, BEFORE) and _duration(title) and _name(EXCHANGES, title):
        return TIMELINE
    if _sandbox(title) and not digital.UNSUPPORTED.search(title):
        return TRIAL
    if (_all(title, TEST, LIVE, SECURITY) and _name(finance.NETWORKS, title)
            and not _has(NOT_LIVE + r'|예정|추진|취약점|결함|에어드롭|\b(?:flaw|vulnerability|incentivized)\b', title)):
        return TESTNET
    return ''


def _jurisdiction(title):
    label = digital.PLACE.search(title)
    if label:
        return label.lastgroup
    if _has(r'망\s*분리|금융위원회|금융위\b', title):
        return 'kr'
    return ''


def _matches_place(place, text):
    return bool(place and (_has(digital.PLACES[place], text) or (
        place == 'kr' and _has(r'금융위|금융당국|망\s*분리|\bFinancial Services Commission\b', text))))


def _test_id(text):
    match = TEST_ID.search(text)
    return match[0].lower() if match else ''


def _validator_count(text):
    # Only compare numbers explicitly linked to validators.
    matches = re.search(r'(?:검증자(?:가|는|수는|가\s*총)?\s*([\d,만]+)|'
                        r'([\d,만]+)\s*(?:명|개)?(?:의)?\s*(?:검증자|validators?\b))', text, re.I)
    if matches:
        count = (matches[1] or matches[2]).replace(',', '')
        parts = re.fullmatch(r'(?:(\d{1,4})만)?(\d{0,12})', count)
        if parts and any(parts.groups()):
            return int(parts[1] or 0) * 10000 + int(parts[2] or 0)
    return None


def _analyst(title, body):
    return _name(ANALYSTS, title) or _name(ANALYSTS, body)


def _qualifier(text):
    normalized = _period_text(text)
    match = DURATION.search(normalized)
    if not match:
        return ''
    before = normalized[:match.start()].rstrip()
    if _has(r'(?:최소|적어도|\bat least)$', before) or re.match(r'\s*이상', normalized[match.end():]):
        return 'minimum'
    if _has(r'(?:(?<![가-힣])약|거의|\b(?:nearly|about|approximately|roughly))$', before):
        return 'approximate'
    return ''


def _period_agrees(title, body, caption=''):
    # Prefer a conservative bound from the text to a more precise headline.
    duration, source = _duration(title), _duration(body)
    if not duration or not source:
        return False
    qualifier = _qualifier(body)
    if duration != source and not (qualifier == 'minimum' and duration == (source[0] + 1, source[1])):
        return False
    if not caption:
        return True
    return _duration(caption) == source and _qualifier(caption) == qualifier


def evidence_reason(kind, title, body):
    if _has(DENIED, body[:380]):
        return '원문이 해당 발표나 사실을 부인함'
    lead = body[:1600]
    if kind == ASSESSMENT:
        agency, group = _name(AGENCIES, title), _name(GROUPS, title)
        if agency and group and not _has(NON_LOSS, title) and any(
                _all(part, AGENCIES[agency], GROUPS[group], REPORT, ASSET, ANNUAL, THEFT)
                and _amount(part) == _amount(title) and _year(part) == _year(title)
                for part in finance._passages(lead)):
            return ''
    if kind == TIMELINE:
        exchange = _name(EXCHANGES, title)
        analyst = _analyst(title, lead)
        if exchange and analyst and any(
                _all(part, EXCHANGES[exchange], ANALYSTS[analyst], REPORT, HACK, BEFORE + r'|working on an attack|준비')
                and _period_agrees(title, part) for part in finance._passages(lead)):
            return ''
    if kind == TRIAL:
        place = _jurisdiction(title)
        if not place and _has(r'금융위원회|금융감독원', lead):
            place = 'kr'
        if _has(EXEMPT, title) and not _has(EXEMPT, lead):
            return '스테이블코인 제외 원문 근거 부족'
        if (digital.AUTHORITY.search(lead[:700]) and any(
                _all(part, BANKS, BLOCKCHAIN, RELIEF) and _matches_place(place, part)
                for part in finance._passages(lead))):
            return ''
    if kind == TESTNET:
        network = _name(finance.NETWORKS, title)
        if (network and _has(SECURITY, lead)
                and (_validator_count(title) is None or _validator_count(title) == _validator_count(lead))
                and any(_all(part, finance.NETWORKS[network], TEST, LIVE)
                        and not _has(NOT_LIVE, part)
                        and (not _test_id(title) or _test_id(title) == _test_id(part))
                        for part in finance._passages(lead))):
            return ''
    return f'{kind} 원문에서 주체·조치·핵심 근거 확인 불가'


def caption_reason(kind, title, body, text):
    if kind not in NOTES:
        return ''
    if not body or evidence_reason(kind, title, body):
        return '원문 근거 누락'
    if kind == ASSESSMENT:
        if (not _all(text, AGENCIES[_name(AGENCIES, title)], GROUPS[_name(GROUPS, title)], ASSET, THEFT, ANNUAL)
                or _amount(text) != _amount(title) or _year(text) != _year(title)):
            return '탈취 평가의 기관·대상·기간·금액 확인 필요'
    if kind == TIMELINE:
        if (not _all(text, EXCHANGES[_name(EXCHANGES, title)], ANALYSTS[_analyst(title, body[:1600])], HACK, BEFORE)
                or not _period_agrees(title, body, text)):
            return '분석기관·거래소·사전 활동 기간 확인 필요'
    if kind == TRIAL:
        place = _jurisdiction(title) or 'kr'  # Unnamed place required Korean regulator evidence above.
        if (not _matches_place(place, text) or not _all(text, BLOCKCHAIN, BANKS)
                or not _has(RELIEF + '|' + verified.PILOT, text)
                or (_has(EXEMPT, body[:1600]) and not _has(EXEMPT, text))
                or _has(r'전면\s*(?:허용|도입)|시행\s*(?:완료|확정)', text)
                or (digital.TENTATIVE.search(title+' '+body[:230]) and not digital.TENTATIVE.search(text))):
            return '실증 특례의 주체·단계·제외 조건 확인 필요'
    if kind == TESTNET:
        count = _validator_count(text)
        if (not _all(text, finance.NETWORKS[_name(finance.NETWORKS, title)], TEST, LIVE, SECURITY)
                or _has(NOT_LIVE, text)
                or (count is not None and count != _validator_count(body))
                or (_test_id(title) and _test_id(title) != _test_id(text))
                or _has(r'메인넷.{0,9}(?:도입|적용|가동|출시)|안전성\s*(?:확인|입증)', text)):
            return '시험망 명칭·실제 가동 단계 확인 필요'
    return ''


@lru_cache(maxsize=4096)
def announcement(title, summary=''):
    """Use stable facts across feeds and channel headlines, not shared coin names."""
    lead = (title or '').replace('#', '')
    if not lead or _has(DENIED + '|' + FOLLOWUP + r'|철회|취소|재개|수정|연기|개정|중단|거부|반박|착수|승인|시행|정식\s*가동|운영\s*개시|확대|'
                         r'\b(?:denies|reverses|withdraws|approv(?:es?|ed|al)|revises?|starts?|effective|rejects?|expands?)\b', lead):
        return None
    if _assessment(lead):
        return ASSESSMENT, _name(AGENCIES, lead), _name(GROUPS, lead), _year(lead), _amount(lead)
    if _all(lead, HACK, BEFORE) and _duration(lead) and _name(EXCHANGES, lead):
        return TIMELINE, _name(EXCHANGES, lead), _duration(lead)
    if _all(lead, LIVE, TEST) and _test_id(lead) and _name(finance.NETWORKS, lead) and not _has(NOT_LIVE, lead):
        return TESTNET, _name(finance.NETWORKS, lead), _test_id(lead)
    if (_all(lead, BANKS, BLOCKCHAIN, RELIEF) and _jurisdiction(lead) == 'kr'
            and not _has(r'신청\s*(?:개시|접수)|최종|다시|시범.{0,12}(?:실시|돌입)|\b(?:grants?|granted|went live)\b', lead)
            and not _has(r'허용을?\s*확정|허용했|확정|개시|시작|\b(?:launched|begins?|finalizes?|enacts?)\b', lead)):
        text = lead + ' ' + summary.replace('#', '')
        if (_has(SEPARATION + '|' + EXEMPT, text)
                or _all(lead, r'banking restrictions', r'payments?', r'remittances?')):
            return TRIAL, 'kr', 'blockchain-sandbox-plan'
    return None
