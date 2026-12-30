"""Check the original remark, not the upload date of a circulating clip."""
from datetime import date, timedelta
import re

from news_bank_events import RAIL, RAILS, SPEECH, BANKS, scope
from news_financial_disclosures import names
from news_resume import publication_time


ARCHIVE = re.compile(
    r'(?:과거|예전)\s*(?:의\s*)?(?:영상|인터뷰|발언|행사|강연)|지난해\s*(?:발언|영상|인터뷰)|'
    r'(?:영상|인터뷰|발언|강연|연설).{0,20}(?:재조명|재공유|재확산|재인용|다시\s*(?:공개|확산|화제))|'
    r'\b(?:old|archived?|previous|resurfaced|rediscovered|months.old|last year.s)\s+'
    r'(?:personal |video |conference )?(?:interview|remarks?|speech|footage|clip|video|panel|comments?)\b|'
    r'\b(?:video|clip|interview|remarks?)\b.{0,40}\b(?:resurfaced|recirculat\w*|reshared|reposted)\b', re.I)
RESHARE = re.compile(
    r'재게시|재공유|재조명|확산|보도된|다시\s*(?:공개|게시)|게시된|업로드|갈무리|'
    r'\b(?:shared|posted|reposted|uploaded|recirculated|circulated|resurfaced|replayed|retweeted|reshared|republished)\b', re.I)
DATED_VENUE = re.compile(
    r'행사|강연|연설|(?<!국)회의(?!원)|포럼|컨퍼런스|콘퍼런스|인터뷰|기조발언|'
    r'\b(?:conference|summit|forum|panel (?:discussion|session|appearance)|speech|interview|keynote)\b|'
    r'\b(?:at|during|on)\s+(?:(?:the|a|an)\s+)?(?:\w+[ -]){0,3}(?:panel|event)\b|'
    r'\b(?:panel|event)\s+(?:held\s+)?on\b', re.I)
DATED_PAST = re.compile(r'지난해|지난달|작년|수개월\s*전|지난\s*\d{1,2}월|last (?:year|month)|months? ago|in 20\d\d\b', re.I)
MONTH = (r'Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|'
         r'Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?')
# A month attached to the event, not a forecast, payment date or release date.
MONTH_VENUE = re.compile(
    r'(?<!\d)(?:1[0-2]|0?[1-9])월(?!\s*\d)(?:에|의)?\s*(?:열린|있었던|진행한|개최된|진행된|촬영한)?'
    r'[^.!?\n]{0,28}?(?:행사|회의|강연|연설|포럼|컨퍼런스|콘퍼런스|인터뷰|촬영|발언)|'
    r'\b(?!(?-i:may)\b)(?:' + MONTH + r")\b(?:['’]s)?(?:\s+20\d\d)?\s+(?:[A-Za-z-]+\s+){0,3}"
    r'(?:conference|event|forum|summit|interview|remarks?|panel|speech|keynote|clip|footage|video)\b|'
    r'\b(?:conference|event|forum|summit|interview|panel|speech|filmed|recorded|remarks?|keynote|clip|footage|video|said|spoke|told|explained|discussed)\b\s+'
    r'(?:(?:held|recorded|given|from)\s+)?(?:in|last|from|during)\s+(?:' + MONTH + r')\b(?!\.?\s+\d{1,2}\b)|'
    r'지난\s*(?:1[0-2]|0?[1-9])월(?!\s*\d|부터|까지)[^.!?\n]{0,42}(?:설명했|말했|밝혔|언급했|발언했|강조했)', re.I)
ACTION = re.compile(r'출시|개시|승인|체결|시행|공포|발효|의결|인수\s*완료|'
                    r'\b(?:launch(?:ed|es)?|goes? live|went live|approv(?:es?|ed)|signed|enacted)\b', re.I)
REMARK = re.compile(SPEECH + r'|인터뷰|연설|패널\s*토론|말했|발표했|전했|\b(?:spoke|told|praised|interview|panel discussion|speech|addressed)\b', re.I)
DAY = re.compile(
    r'(?<!\d)(?:(?P<iso>20\d\d)[./-](?P<im>1[0-2]|0?[1-9])[./-](?P<id>\d{1,2})(?!\d)|'
    r'(?:(?P<ky>20\d\d)년\s*)?(?P<km>1[0-2]|0?[1-9])월\s*(?P<kd>\d{1,2})일|'
    r'\b(?P<em>' + MONTH + r')\.?\s+(?P<ed>\d{1,2})(?:st|nd|rd|th)?\b(?:,?\s+(?P<ey>20\d{2}))?|'
    r'\b(?P<bd>\d{1,2})(?:st|nd|rd|th)?\s+(?P<bm>' + MONTH + r')\b\.?(?:,?\s+(?P<by>20\d{2}))?)', re.I)
MONTHS = 'jan feb mar apr may jun jul aug sep oct nov dec'.split()


def _date(match, reference):
    part = match.groupdict()
    year = part['iso'] or part['ky'] or part['ey'] or part['by']
    english = part['em'] or part['bm']
    month = MONTHS.index(english[:3].lower()) + 1 if english else int(part['im'] or part['km'])
    day = int(part['id'] or part['kd'] or part['ed'] or part['bd'])
    try:
        if not year and month > reference.month:
            return date(reference.year - 1, month, day)
        return date(int(year or reference.year), month, day)
    except ValueError:
        return None


SENTENCE = re.compile(r'(?<!\b[A-Z][a-z]{2}\.)(?<!\b[A-Z]\.)(?<=[.!?])\s+|\n+')


def _speech_dates(title, body, when, rail):
    lines = SENTENCE.split(body)
    banks, rails = names(BANKS, title), names(RAILS, title)
    for i, line in enumerate(lines):
        if not rail and i > 1:
            break
        if not REMARK.search(line) or RESHARE.search(line) or ARCHIVE.search(line) or MONTH_VENUE.search(DAY.sub(" ", line)):
            continue
        if rail:
            context = ' '.join(lines[max(0, i-1):i+2])
            if not (banks & names(BANKS, context) and rails & names(RAILS, context)):
                continue
        for match in DAY.finditer(line):
            # Do not use a future launch, article timestamp or social-media
            # timestamp embedded in a quotation as the date of the statement.
            left = line[:match.start()].rstrip()
            right = line[match.end():].lstrip()
            if re.search(r'시행|개시|출시|기준|까지|부터|발효|예정|reported|published|effective|deadline|launch|as of|starting',
                         left[-25:] + right[:10], re.I):
                continue
            if not (REMARK.search(right[:145]) or re.search(
                    r'\b(?:said|spoke|discussed|explained|remarks?|interview|panel|speech)\b.{0,110}\bon$|(?:발언일|인터뷰일)\s*[:：]?$', left, re.I)):
                continue
            value = _date(match, when.date())
            if value:
                yield value


def remark_reason(story, now, max_age_hours=72):
    title = story.get('title') or ''
    body = story.get('article_text') or ''
    if not body:
        return ''  # Feed titles have no authoritative statement time.
    rail = scope(title) == RAIL
    # Historical background paragraphs in a new decision do not date the decision.
    lead = SENTENCE.split(body.strip()[:360], maxsplit=1)[0]
    opening = title + '\n' + lead
    month_only = MONTH_VENUE.search(DAY.sub(lambda m: ' ' * len(m[0]), opening))
    if month_only and (rail or REMARK.search(opening)):
        # A dated action in the headline and lead can cite an earlier remark
        # as context. Only use dates explicitly tied to the new action.
        prefix = opening[len(title) + 1:month_only.start()]
        if not rail and ACTION.search(title) and ACTION.search(prefix) and not RESHARE.search(prefix):
            for match in DAY.finditer(prefix):
                day = _date(match, now.date())
                if day and timedelta(days=-1) <= now.date() - day <= timedelta(hours=max_age_hours):
                    return ''
        return '과거 영상·발언의 월만 확인돼 원발언 날짜 확인 필요'
    # A finance panel is a committee, not evidence of a spoken remark.
    if not rail and not (ARCHIVE.search(opening) or (
            DATED_VENUE.search(opening) and REMARK.search(opening)
            and (DAY.search(opening) or DATED_PAST.search(opening)))):
        return ''
    published = publication_time({'pub': story.get('page_published_at')}) or publication_time(story)
    if not published:
        return '발언 원문 게시일 확인 필요'
    evidence = set(_speech_dates(title, body[:6000], published, rail))
    if not evidence:
        return '원발언 시점 미확인, 영상 재공유일로 대체 불가'
    if len(evidence) != 1:
        return '같은 발언의 원래 시점 확인 필요'
    day = next(iter(evidence))
    if day > published.date() + timedelta(days=1) or now.date() - day > timedelta(hours=max_age_hours):
        return '원발언이 최근 보도 기간 밖에 있음'
    return ''
