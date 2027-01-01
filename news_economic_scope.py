"""Coin-independent public decisions. A headline only opens source review."""
import news_service_updates as service
from datetime import datetime, timezone
from functools import lru_cache
import re

from news_asset_scope import outside_coin_reason
from news_world_policy import PARTIES

ENABLED_AT = datetime(2027, 1, 1, 8, 20, tzinfo=timezone.utc)
DECISION = '군사행동 여부에 관한 공식 결정 상태'
RETURN = '분쟁 지역 자국민 보호 조치'
RELEASE = '국제 분쟁 이후 구금자 신병 변화'
CREDIT = '은행권 부실채권 처리 대책'
INCLUSION = '금융기관의 취약계층 금융지원 체계'
TAX = '가계 조세 감면·공제 요건 변경'
HOUSING = '공적 주거금융 보증 조건 변경'
AGENDA = '정부가 발표한 민생금융 대책'
FAIRNESS = '예측시장 거래 공정성 관련 공식 입장'

NOTES = {
    **service.NOTES,
    DECISION: '공식 발언자를 밝히고 추가 작전 미결정을 승인·철회로 바꾸지 않는다. 유가와 증시 반응은 생략한다.',
    RETURN: '주체, 현지 국가와 대상, 귀국 지원 추진·철수 명령·실제 귀국을 구분한다. 공습이 핵심이 아니다.',
    RELEASE: '누가 어느 나라에서 풀려났는지, 가택연금 등 석방 조건을 명시한다. 배경인 공습을 새 공격으로 쓰지 않는다.',
    CREDIT: '기관과 대상, 구체적인 부실채권 처리 조치를 명시한다. 임직원에게 한 주문을 집행으로 바꾸지 않는다.',
    INCLUSION: '실제 지정·신설된 직책과 해당 금융기관을 밝힌다. 누적 공급 목표는 기간을 붙여 계획으로 한정한다.',
    TAX: '세목, 적용 시점, 거주·연령 등 적용 대상과 한도를 명시한다. 조건에 따라 다른 감면을 일반화하지 않는다.',
    HOUSING: '보증기관, 대상 주택과 계약 기간별 신청 요건을 쓴다. 특례를 일반 주택 전체에 확대하지 않는다.',
    AGENDA: '책임자와 주거·고용·서민금융 등 구체 과제를 명시한다. 발표한 과제를 이미 시행한 것처럼 쓰지 않는다.',
    FAIRNESS: '보도 주체가 제기한 의혹과 거래소의 반론을 함께 쓴다. 불공정 행위를 확정하거나 베팅을 홍보하지 않는다.',
}
TOPICS = {
    **service.TOPICS,
    DECISION: ('미국', '이란', '트럼프', '공습', '호르무즈해협', '백악관', '이스라엘', '군사작전'),
    RETURN: ('쿠바', '미국인', '국무부', '외교부', '대사관', '트럼프', '귀국', '철수', '교민'),
    RELEASE: ('쿠바', '반체제인사', '가택연금', '조건부석방', '석방', '인질', '포로'),
    CREDIT: ('농협중앙회', '농협중앙회장', '지역농협', '저축은행', '부실채권', '연체채권', '채무조정'),
    INCLUSION: ('신한금융지주', '신한금융', '신한은행', '금융지주', '포용금융', '서민금융', '금융취약계층'),
    TAX: ('한국', '수도권', '비수도권', '실거주', '종합부동산세', '종부세', '양도소득세', '양도세', '소득세', '세액공제'),
    HOUSING: ('주택도시보증공사', '주택금융공사', 'HUG', '위반건축물', '전세보증금반환보증', '전세보증', '사용승인'),
    AGENDA: ('대통령', '정부', '주거', '일자리', '서민금융', '부동산감독원', '금융위원회', '정책금융'),
    FAIRNESS: ('예측시장', '칼시', '폴리마켓', '마켓메이커', '월스트리트저널', '거래소'),
}

# Require the actor and the action in the same story, without guessing a
# qualifying subject from the presence of a coin in a related-articles list.
OFFICIAL = r'대통령|총리|총통|국무부|국방부|백악관|트럼프|정부|외교부|대사관|국가안보회의|\b(?:president|Trump|government|embassy|White House|ministry)\b'
STRIKE = r'공격|공습|군사\s*(?:행동|작전|대응)|타격|파병|\b(?:strikes?|military action|attacks?)\b'
UNDECIDED = r'미결정|미정|정하지\s*않|결정.{0,16}(?:안\s*해|안\s*했|않|없|못|아직)|결론.{0,5}(?:못|안\s*나|없)|no decision|undecided|yet to decide|(?:not|n.t) (?:yet )?(?:decided|made a decision)'
NATIONALS = r'자국민|교민|국민|미국인|한국인|체류자|재외국민|\b(?:citizens|nationals|Americans)\b'
RETURNING = r'귀국|대피|철수|송환|탈출|수송기|전세기|repatriat|evacuat|bring.{0,25}home|get.{0,20}out'
CONFLICT = STRIKE + r'|전쟁|분쟁|전투|교전|포격|무력\s*충돌|침공|휴전|전시|전선|\b(?:war|conflict|fighting|ceasefire)\b'
PRISONER = r'반체제|반정부|야권\s*인사|포로|인질|정치범|구금자|dissident|opposition (?:activist|leader)|prisoner|hostage'
FREED = r'석방|풀려|풀어[준줬]|released?|freed'
CONDITION = r'가택\s*연금|조건부|조건으로|조건을\s*달|house arrest|conditional release'
NPL = r'(?:부실|연체)\s*(?:채권|대출)|NPL\b|non.performing loans?'
DEBT = r'(?:채권|NPL|대출).{0,22}(?:매입|정리|상각|탕감|매각|인수)|채무\s*조정|(?:buy|purchase|write off|sell).{0,40}non.performing'
INCLUSIVE = r'포용\s*금융|서민\s*금융|취약\s*(?:차주|계층)|금융\s*취약|financial inclusion'
OFFICE = r'책임자|전담\s*(?:조직|부서|본부|팀)|위원회|CIFO|inclusion officer'
APPOINT = r'지정|임명|선임|신설|출범|설치|appoint|designat'
TASK = r'추진|주문|계획|요청|당부|촉구|지시|요구|방침|예정|검토|준비|마련\s*중|노력|지원\s*중|추가하기로|working to|plans? to|urged|preparing'
TAXES = {'종부세':r'종부세|종합\s*부동산세', '양도세':r'양도\s*(?:소득)?세', '소득세':r'근로소득세|종합소득세|(?<!양도)소득세법', '재산세':r'재산세', '상속세':r'상속세', '증여세':r'증여세'}
RELIEF = r'기본\s*공제|공제액|세액\s*공제|(?:세금|세액|세|한시|조세).{0,18}감면|납부\s*유예|비과세'
HOUSE = r'세대|주택|수도권|실거주|근로자|가구|납세자|세입자|신혼부부|고령자|다자녀'
GUARANTEE = r'전세(?:금|자금|보증금)?\s*(?:반환|대출)?\s*보증|주택\s*(?:대출|구입|금융)?\s*보증'
AGENCIES = {
    'hug': r'주택도시보증공사|(?<![A-Z])HUG(?![A-Z])',
    'hf': r'주택금융공사|(?<![A-Z])HF(?![A-Z])',
    'ministry': r'국토교통부|국토부', 'sgi': r'서울보증보험|SGI서울보증',
}
HOUSING_AGENCY = '|'.join(AGENCIES.values())
CONDITIONS = r'기한|만료|가입|신청|대상|요건|보증\s*한도|보증료'
CHANGE = r'조정|바뀌|변경|도입|신설|확대|완화|연장|개편|축소|단축|인상|인하|시행|강화|늘어|늘리|오른다|→|확장|허용'
AGENDA_SOURCE = r'대통령|총리|정부|장관|금융위원장|금융위|경제부|재정경제부|국토부'
POLICY = r'민생|서민금융|주거안정|가계부채|정책금융|취약차주'
PLAN = r'신년사|국정\s*과제|정책\s*발표|대책\s*발표|시정연설|대국민\s*담화|업무보고|민생\s*대책'
MEASURE = r'주거|주택|주거비|일자리|대출|지원금|서민\s*금융|금융지원|채무조정|부동산\s*감독|저금리'
PLATFORMS = {'칼시':r'칼시|\bKalshi\b','폴리마켓':r'폴리\s*마켓|\bPolymarket\b'}
PREFERENCE = r'특혜|불공정\s*거래|차별\s*거래|블랙리스트|preferential|blacklist|unfair advantage'
DENIAL = r'부인|반박|일축|사실무근|denie[sd]|reject(?:ed|s)'
NOISE = re.compile(r'주가|주식시장|유가\s*(?:반등|상승|하락)|수혜주|테마주|목표가|사설|홍보|광고|경품|공모전|재조명|루머|미확인|가짜뉴스|가능성|전망|예상|(?:주식|코인|토큰)\s*매매|급락|급등|폭락|폭등|[?？]|\b(?:rumou?rs?|outlook|stocks?|sponsored|surges?|promo|speculation|opinion|forecast)\b', re.I)
BANK_NAME = re.compile(r'([가-힣A-Z]{2,10}?)(?:은행|금융(?:지주|그룹)?)|농협|수협|신협|새마을금고|저축은행|[A-Za-z]+ Bank\b')
NEGATED = re.compile(r'사실무근|매입하지|매입을\s*(?:부인|취소|철회)|지정하지|석방을\s*거부|확정된\s*바\s*없|(?:지정|매입|개편|추진|확대|인상|연장|감면|석방|지원|변경|완화|선임|출범|도입|집행).{0,8}(?:무산|철회|하지\s*않|사실이\s*없|취소|부인|루머|보류|예상|할\s*수도)|하지\s*않기로|아직\s*아니다|did not|never (?:appointed|released)', re.I)


def _has(text, *patterns):
    return all(re.search(p, text, re.I) for p in patterns)


def _keys(table, text):
    return frozenset(k for k, p in table.items()
                     if (p.search(text) if isinstance(p, re.Pattern) else re.search(p, text, re.I)))


def _banks(text):
    return {m[1] or m[0] for m in BANK_NAME.finditer(text)
            if m[1] not in ('포용', '서민', '공공', '정책', '민생', '국내', '제일선', '시중', '중앙')}


@lru_cache(maxsize=2048)
def scope(title):
    specific = service.scope(title)
    if specific:
        return specific
    if (not title or outside_coin_reason(title) or re.search(
            r'사이버\s*공격|해커|단순\s*시황|루머|낚시|사설|가짜뉴스|협찬|보도자료\s*광고|광고|홍보|sponsored|rumou?r', title, re.I)):
        return ''
    # A direct decision statement can have a market-reaction subtitle.
    lead = re.split(r'…+|\.{3}', title, 1)[0]
    if (_has(lead, OFFICIAL, STRIKE, UNDECIDED) and len(_keys(PARTIES, lead)) >= 2
            and not NOISE.search(lead) and not re.search('주가|수혜주|테마주|종목|코인|암호화폐|토큰', title)):
        return DECISION
    if NOISE.search(title) or NEGATED.search(title):
        return ''
    if _keys(PARTIES, title):
        if _has(title, NATIONALS, RETURNING, CONFLICT + r'|발[이 ]*\s*묶|고립|stranded', OFFICIAL + r'|당국'):
            return RETURN
        if _has(title, CONFLICT, PRISONER, FREED):
            return RELEASE
    if _banks(title):
        if _has(title, NPL, DEBT + r'|감축|정리|줄여야|줄이|매입|대책'):
            return CREDIT
        if _has(title, INCLUSIVE, OFFICE, APPOINT):
            return INCLUSION
    if _keys(TAXES, title) and _has(title, HOUSE, RELIEF, CHANGE + r'|이주|신설|한시|시작'):
        return TAX
    if _has(title, HOUSING_AGENCY, GUARANTEE, CONDITIONS, CHANGE):
        return HOUSING
    if _has(title, AGENDA_SOURCE, POLICY, PLAN) and not re.search('신년사.{0,8}(?:반응|평가)|비판|논란', title):
        return AGENDA
    if _keys(PLATFORMS, title) and _has(title, PREFERENCE, r'거래|마켓메이커|이용자|market maker|trader|customer'):
        return FAIRNESS
    return ''


def _related(kind, title, text):
    if kind in (DECISION, RETURN, RELEASE):
        countries = _keys(PARTIES, title)
        return bool(countries) and countries <= _keys(PARTIES, text)
    if kind in (INCLUSION, CREDIT):
        return bool(_banks(title) & _banks(text))
    if kind == HOUSING:
        return bool(_keys(AGENCIES, title) & _keys(AGENCIES, text))
    if kind == TAX:
        return bool(_keys(TAXES, title) & _keys(TAXES, text))
    if kind == FAIRNESS:
        return bool(_keys(PLATFORMS, title) & _keys(PLATFORMS, text))
    return True


def _supported(kind, title, text):
    if not _related(kind, title, text) or (kind not in (DECISION, FAIRNESS) and NEGATED.search(text)):
        return False
    if kind == DECISION:
        return _has(text, OFFICIAL, STRIKE, UNDECIDED) and not _has(
            text, r'공격\s*결정함|공습\s*확정|승인함|전면\s*철회|결국.{0,12}(?:승인|결정했|명령)')
    if kind == RETURN:
        return _has(text, NATIONALS, RETURNING, OFFICIAL + r'|당국', TASK + r'|지원|명령|권고|보냈|귀국했|완료|sent|ordered|evacuated')
    if kind == RELEASE:
        return _has(text, PRISONER, FREED) and (not _has(title, CONDITION) or _has(text, CONDITION))
    if kind == CREDIT:
        return _has(text, NPL, DEBT)
    if kind == INCLUSION:
        return _has(text, INCLUSIVE, OFFICE, APPOINT)
    if kind == TAX:
        return _has(text, HOUSE, RELIEF, CHANGE + r'|받는|적용|공제하|감면받|감면함|감면$')
    if kind == HOUSING:
        return _has(text, HOUSING_AGENCY, GUARANTEE, CONDITIONS, CHANGE + r'|늘어')
    if kind == AGENDA:
        return (_has(text, AGENDA_SOURCE, r'과제|추진|발표|제시|도입|프로젝트|설치|집중')
                and (len(set(re.findall(MEASURE, text))) >= 2
                     or _has(text, MEASURE, r'지원금|지원액|신설|확대|개편|설치|인하|조정|도입')))
    if kind == FAIRNESS:
        return _has(text, PREFERENCE, DENIAL, r'의혹|보도|주장|alleg|report', r'거래|마켓메이커|이용자|거래업체|trader|market maker|bettor')
    return False


def evidence_reason(kind, title, parts, body=""):
    if kind in service.NOTES:
        return service.evidence_reason(kind, title, parts, body)
    for sentence, context in parts:
        if _supported(kind, title, sentence):
            return ''
        if not _related(kind, title, sentence) or not _supported(kind, title, context):
            continue
        # Do not attach a decision taken by a different bank or country.
        if kind in (CREDIT, INCLUSION) and _banks(context) - _banks(title):
            continue
        if kind in (DECISION, RETURN, RELEASE) and _keys(PARTIES, context) - _keys(PARTIES, title):
            continue
        return ''
    return kind + ' 원문에서 주체와 구체 조치가 함께 확인되지 않음'


def caption_reason(kind, title, body, text):
    if kind in service.NOTES:
        return service.caption_reason(kind, title, body, text)
    if not _supported(kind, title, text):
        return kind + ' 요약에 주체·조치 또는 조건 누락'
    if kind in (RETURN, CREDIT, AGENDA) and _has(title + ' ' + body[:1200], TASK):
        if not _has(text, TASK + r'|과제|하기로|방안|대책') or _has(
                text, r'집행\s*완료|이미\s*시행|전원\s*귀국|매입\s*완료|모두\s*철수|지원금\s*지급함'):
            return kind + ' 추진 단계 변경'
    if kind == RELEASE and _has(body, CONDITION) and not _has(text, CONDITION):
        return '조건부 석방의 제한 누락'
    if kind == INCLUSION and _has(body, r'목표|계획') and _has(text, r'\d+\s*조') and not _has(text, r'목표|계획|예정|추진'):
        return '금융지원 목표와 집행 구분 필요'
    if kind in (TAX, HOUSING, INCLUSION, CREDIT):
        amount = r'\d+(?:\.\d+)?\s*(?:억|조|만|%|개월|세\s*(?:이상|미만))'
        def values(s):
            return {re.sub(r'\s', '', x) for x in re.findall(amount, s.replace(',', ''))}
        if not values(text) <= values(body):
            return '금액 또는 적용 기준 불일치'
    if kind in (TAX, HOUSING):
        if kind == TAX and re.search(r'\d+\s*%', text) and _has(body, r'세\s*이상|세\s*미만') and not _has(text, r'세\s*이상|세\s*미만|나이|연령'):
            return '연령별 감면 조건 누락'
        if kind == HOUSING and _has(body, r'\d+년\s*(?:전세)?계약') and '개월' in text and not _has(text, r'\d+년\s*(?:전세)?계약'):
            return '계약 기간 누락'
        for condition in ('실거주|실제.{0,5}거주','이주','사용승인|특별법','주택자|1주택|한 채'):
            if _has(title, condition) and not _has(text, condition):
                return '적용 조건 누락'
        if _has(text, r'모든\s*(?:주택|세입자|국민)|누구나|일괄\s*감면'):
            return '지원 대상 확대'
    return ''


def announcement(title, summary):
    update = service.announcement(title, summary)
    if update:
        return update
    # Specific, stable matches only. Ambiguous cases go to semantic review.
    text = (title+' '+summary).replace('#','')
    if _has(text, r'정정|추가\s*발표|번복|철회|확정|(?<!사용)승인|최종\s*결정|취소|완료|재개하기로'):
        return None
    countries = _keys(PARTIES, text)
    if len(countries) >= 2 and _has(text, STRIKE, UNDECIDED, OFFICIAL):
        return DECISION, countries, 'pending'
    if len(countries) >= 2 and _has(text, NATIONALS, RETURNING, TASK, OFFICIAL):
        return RETURN, countries, 'planning'
    if _has(text, PRISONER, FREED, CONDITION):
        name = re.search(r'(?:인사|대표|포로|인질)\s*([가-힣]{5,18})(?:,| |$)', text)
        if name and countries:
            return RELEASE, countries, name[1]
    if _has(text, INCLUSIVE, OFFICE, APPOINT):
        names = _banks(title) or _banks(text)
        if len(names) == 1 and _has(text, '최고포용금융책임자|CIFO'):
            return INCLUSION, next(iter(names)), 'CIFO'
    if _has(text, r'실거주|실제 거주', r'1주택', r'기본\s*공제', r'인상|상향|확대|→') and _keys(TAXES, text) == {'종부세'}:
        amounts = tuple(dict.fromkeys(re.findall(r'(\d+)\s*억', text)))
        if len(amounts) == 2:
            return TAX, '종부세', '실거주', amounts
    if (_has(text, GUARANTEE, r'기한', r'연장|확대', r'사용승인|위반건축물|양성화')
            and len(_keys(AGENCIES, text)) == 1):
        terms = tuple(re.findall(r'(\d+)\s*개월', text))
        if terms:
            return HOUSING, _keys(AGENCIES, text), '사용승인', terms[0]
    if (_keys(PLATFORMS, text) and _has(text, DENIAL, PREFERENCE, r'승률|블랙리스트|거래\s*회피|blacklist')
            and not re.search(r'조사|고소|제재|처분|시정|소송', text)):
        return FAIRNESS, _keys(PLATFORMS, text), '반박'
    return None
