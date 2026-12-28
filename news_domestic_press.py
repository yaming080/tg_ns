"""Domestic policy sources. Do not offer unrelated general news to the editor."""
from datetime import timedelta, timezone
from html import unescape
from html.parser import HTMLParser
import re
from urllib.parse import parse_qs, urlsplit
from xml.etree import ElementTree as ET

KST = timezone(timedelta(hours=9))
KBS = 'https://news.kbs.co.kr/sitemap/dailyNewsList/'
TV = 'https://news.tvchosun.com/site/data/rss/rss.xml'
EPOCH = 'https://www.epochtimes.kr/category/economics/feed'
FEEDS = (('KBS 뉴스', KBS), ('TV조선', TV), ('에포크타임스 경제', EPOCH))
HOSTS = frozenset(urlsplit(u).hostname for _, u in FEEDS)


def article_url(url):
    """Keep article IDs, not the RSS tracking parameters or a different article."""
    p = urlsplit(url)
    if p.scheme != 'https' or p.netloc not in HOSTS:
        return ''
    if p.netloc == 'news.kbs.co.kr' and p.path in ('/news/view.do', '/news/pc/view/view.do', '/news/mobile/view/view.do'):
        ids = parse_qs(p.query).get('ncd', [])
        if len(ids) == 1 and re.fullmatch(r'\d+', ids[0]):
            return f'https://news.kbs.co.kr/news/view.do?ncd={ids[0]}'
    elif p.netloc == 'news.tvchosun.com' and re.fullmatch(r'/site/data/html_dir/\d{4}/\d\d/\d\d/\d+\.html', p.path):
        return f'https://{p.netloc}{p.path}'
    elif p.netloc == 'www.epochtimes.kr' and re.fullmatch(r'/\d{4}/\d\d/\d+\.html', p.path):
        return f'https://{p.netloc}{p.path}'
    return ''


def kbs_articles(fetch, now):
    """The index is per Korean calendar day. lastmod is an edit, not a new item."""
    local = now.astimezone(KST)
    days = [local.date()]
    if local.hour < 2:
        days.append(local.date() - timedelta(days=1))
    rows = []
    failures = []
    for day in days:
        try:
            root = ET.fromstring(fetch(KBS + day.strftime('%Y%m%d') + '.xml'))
            for entry in root.findall('{*}url'):
                news = entry.find('{*}news')
                if news is None:
                    continue
                title = unescape(news.findtext('{*}title') or '').strip()
                url = article_url(entry.findtext('{*}loc') or '')
                pub = news.findtext('{*}publication_date')
                if title and url and pub:
                    rows.append(dict(title=title, url=url, pub=pub, desc='', image_url=''))
        except Exception as exc:
            failures.append(exc)
    if not rows and failures:
        raise failures[0]
    return rows


def trusted_rows(rows, host, timestamp):
    result = []
    for row in rows:
        url = article_url(row['url'])
        if url and urlsplit(url).hostname == host and timestamp(row.get('pub')):
            result.append(dict(row, url=url))
    return result


def _plain(text):
    return re.sub(r'\s+', ' ', unescape(text or '')).strip()


class Article(HTMLParser):
    """Pair one article container with both its canonical ID and its headline."""
    def __init__(self, host):
        super().__init__()
        self.host = host
        self.meta = {}
        self.sections = []
        self.depth = 0

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == 'meta':
            self.meta[a.get('property')] = a.get('content', '')
        if tag == 'div':
            if self.depth:
                self.depth += 1
            elif ((self.host == 'news.kbs.co.kr' and a.get('id') == 'cont_newstext') or
                  (self.host == 'news.tvchosun.com' and 'text-box' in (a.get('class') or '').split()) or
                  (self.host == 'www.epochtimes.kr' and a.get('class') == 'content')):
                self.sections.append([])
                self.depth = 1
        if self.depth and tag in ('br', 'p'):
            self.sections[-1].append('\n')

    def handle_endtag(self, tag):
        if self.depth and tag == 'div':
            self.depth -= 1

    def handle_data(self, data):
        if self.depth:
            self.sections[-1].append(data)


def confirmed_body(cleaned_source, url, title):
    """Reject mixed, unconfirmed, or empty article containers."""
    canonical = article_url(url)
    host = urlsplit(url).hostname
    parser = Article(host)
    parser.feed(cleaned_source)
    parser.close()
    if (not canonical or not title or article_url(parser.meta.get('og:url') or '') != canonical
            or _plain(parser.meta.get('og:title')) != _plain(title)):
        return ''
    if parser.depth:
        return ''
    sections = [''.join(parts).strip() for parts in parser.sections]
    # A TV Chosun broadcast can split one transcript into anchor and report.
    # Two unmarked containers (or extra related reports) remain ambiguous.
    if len(sections) != 1 and not (
            host == 'news.tvchosun.com' and len(sections) == 2
            and re.match(r'^\[앵커\]\s+\S', sections[0])
            and re.match(r'^\[리포트\]\s+\S', sections[1])):
        return ''
    body = '\n'.join(_plain(line) for part in sections for line in part.splitlines() if _plain(line))
    return body[:12000] if len(body) >= 180 else ''


def local_date(value, source):
    """KBS shows a Seoul time without an offset. Only use the first input date."""
    if re.fullmatch(r'\d{4}-\d\d-\d\d[ T]\d\d:\d\d:\d\d', value):
        return value.replace(' ', 'T') + '+09:00'
    if value:
        return value
    match = re.search(r'<em class="input-date">\s*입력\s+(\d{4}\.\d\d\.\d\d)\s+\((\d\d:\d\d)\)', source)
    if match:
        return match[1].replace('.', '-') + 'T' + match[2] + ':00+09:00'
    return ''
