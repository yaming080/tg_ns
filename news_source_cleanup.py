"""Remove explicit page furniture, preserving article facts and paragraph order."""
from html.parser import HTMLParser
import json
import re
import time
import urllib.error


def _article_retry_delay(exc):
    # Retry only transient failures, never access denials or a publisher's
    # request to back off longer than this short run can accommodate.
    if isinstance(exc, urllib.error.HTTPError):
        if exc.code not in (408, 502, 503, 504):
            return None
        after = (exc.headers or {}).get('Retry-After', '1').strip()
        return max(1, int(after)) if after in ('0', '1', '2') else None
    cause = getattr(exc, 'reason', exc)
    return 1 if isinstance(cause, (TimeoutError, ConnectionResetError, ConnectionAbortedError)) else None


def fetch_source_page(url, metadata, fetch, sleep=time.sleep):
    for attempt in range(2):
        try:
            return fetch(url, timeout=10)
        except Exception as exc:
            from news_verified_coverage import scope
            delay = _article_retry_delay(exc)
            if not attempt and delay and scope((metadata or {}).get('title') or ''):
                sleep(delay)
                continue
            if metadata is not None:
                code = f' {exc.code}' if isinstance(exc, urllib.error.HTTPError) else ''
                metadata['_source_fetch_error'] = type(exc).__name__ + code
            return ""


def publisher_promotion(source, url):
    """Match only a disclosure on the article itself, never a menu or related item."""
    from urllib.parse import urlsplit

    def identity(value):
        parsed = urlsplit(value)
        return parsed.hostname, parsed.path.rstrip('/')

    host, path = identity(url)
    if host not in ('cryptopotato.com', 'www.cryptopotato.com') or not path:
        return False
    for block in re.findall(r'<script\b[^>]*type=["\']application/ld\+json["\'][^>]*>(.*?)</script>', source, re.I | re.S):
        try:
            obj = json.loads(block)
        except ValueError:
            continue
        nodes = obj.get('@graph', [obj]) if isinstance(obj, dict) else obj
        for node in nodes if isinstance(nodes, list) else ():
            if not isinstance(node, dict) or node.get('@type') not in ('Article', 'NewsArticle'):
                continue
            section = node.get('articleSection')
            sections = section if isinstance(section, list) else [section]
            if not any(str(s).strip().casefold() in ('press release', 'sponsored', 'advertorial') for s in sections):
                continue
            link = node.get('url') or node.get('@id')
            if isinstance(link, str) and identity(link) == (host, path):
                return True
    return False


def page_publication_date(source):
    """Only explicit publisher metadata, never dates in tweets/body text."""
    class Metadata(HTMLParser):
        def __init__(self):
            super().__init__()
            self.value = ''
        def handle_starttag(self, tag, attrs):
            attrs = dict(attrs)
            if tag == 'meta' and (attrs.get('property') or attrs.get('name')) in (
                    'article:published_time', 'datePublished'):
                self.value = attrs.get('content', '')
    parser = Metadata()
    parser.feed(source)
    if parser.value:
        return parser.value
    def find(node):
        if isinstance(node, list):
            return next((date for item in node if (date := find(item))), '')
        if isinstance(node, dict):
            kind = node.get('@type', '')
            if any(t in (kind if isinstance(kind, list) else [kind]) for t in ('Article', 'NewsArticle', 'BlogPosting')):
                return str(node.get('datePublished', ''))
            return find(node.get('@graph', []))
        return ''
    for block in re.findall(r'<script\b[^>]*type=[\"\']application/ld\+json[\"\'][^>]*>(.*?)</script>', source, re.I | re.S):
        try:
            date = find(json.loads(block))
            if date:
                return date
        except (ValueError, TypeError):
            continue
    return ''


class _PageText(HTMLParser):
    DROP = {'nav', 'footer', 'form', 'script', 'style', 'noscript'}
    VOID = {'area','base','br','col','embed','hr','img','input','link','meta','param','source','track','wbr'}

    def __init__(self):
        super().__init__(convert_charrefs=False)
        self.blocked = []
        self.parts = []

    def handle_starttag(self, tag, attrs):
        if self.blocked or tag in self.DROP:
            if tag not in self.VOID:
                self.blocked.append(tag)
        else:
            self.parts.append(self.get_starttag_text())

    def handle_endtag(self, tag):
        if self.blocked:
            if tag in self.blocked:
                index = len(self.blocked)-1-self.blocked[::-1].index(tag)
                del self.blocked[index:]
        elif tag not in self.DROP:
            self.parts.append('</'+tag+'>')

    def handle_startendtag(self, tag, attrs):
        if not self.blocked and tag not in self.DROP:
            self.parts.append(self.get_starttag_text())

    def handle_data(self, data):
        if not self.blocked:
            self.parts.append(data)

    def handle_entityref(self, name):
        self.handle_data('&'+name+';')

    def handle_charref(self, name):
        self.handle_data('&#'+name+';')


def strip_page_furniture(source):
    # Remove only publisher follow-us embeds. Actual quoted reporting is evidence.
    source = re.sub(r'<blockquote\b[^>]*>.*?</blockquote>',
                    lambda m: '' if re.search(r'we are on X,?\s*follow us|follow us to connect', m[0], re.I)
                    else m[0], source, flags=re.I | re.S)
    parser = _PageText()
    try:
        parser.feed(source)
        parser.close()
        # Malformed navigation must not silently swallow the entire story.
        return source if parser.blocked else ''.join(parser.parts)
    except Exception:
        return source


def extract_article_text(source, url='', title=''):
    """Prefer this article's structured body; don't select a related-news card.

    Reads only content already delivered by the publisher. No paywall bypass,
    external fetch, or inferred facts. Empty/short results remain reviewable.
    """
    from html import unescape
    from urllib.parse import urlsplit
    import news_domestic_press as press
    if urlsplit(url).hostname in press.HOSTS:
        return press.confirmed_body(strip_page_furniture(source), url, title)
    def key(value):
        if isinstance(value, dict):
            value = value.get('@id', '') or value.get('url', '')
        p = urlsplit(str(value or ''))
        return p.netloc.lower().removeprefix('www.') + p.path.rstrip('/')
    def plain(value):
        value = re.sub(r'<[^>]+>', ' ', str(value or ''))
        return re.sub(r'\s+', ' ', unescape(value)).strip()
    candidates = []
    def visit(node):
        if isinstance(node, list):
            for child in node: visit(child)
        elif isinstance(node, dict):
            kind = node.get('@type', [])
            kind = [kind] if isinstance(kind, str) else kind
            if any(t in kind for t in ('Article', 'NewsArticle', 'BlogPosting')):
                identity = node.get('url') or node.get('mainEntityOfPage')
                body = node.get('articleBody')
                headline = plain(node.get('headline'))
                same_article = key(identity) == key(url) if identity else (not title or headline == plain(title))
                if isinstance(body, str) and same_article:
                    candidates.append((plain(node.get('headline')), plain(body)))
            visit(node.get('@graph', []))
    for block in re.findall(r'<script\b[^>]*type=["\']application/ld\+json["\'][^>]*>(.*?)</script>', source, re.I | re.S):
        try: visit(json.loads(block))
        except (ValueError, TypeError): continue
    matching = [body for heading, body in candidates if title and plain(title) == heading]
    bodies = matching or ([candidates[0][1]] if len(candidates) == 1 else [])
    if bodies and len(max(bodies, key=len)) >= 180:
        return max(bodies, key=len)[:12000]

    if urlsplit(url).hostname in ('www.newsis.com', 'newsis.com'):
        from news_newsis import article_body
        return article_body(source, url, title)

    class Paragraphs(HTMLParser):
        def __init__(self):
            super().__init__()
            self.stack = []; self.groups = []; self.paragraph = None; self.heading = None
            self.all_paragraphs = []
        def handle_starttag(self, tag, attrs):
            attrs = dict(attrs)
            if tag == 'article':
                group = {'paragraphs': [], 'headings': []}
                self.groups.append(group); self.stack.append(group)
            if tag == 'p': self.paragraph = []
            if tag == 'h1': self.heading = []
        def handle_data(self, data):
            if self.paragraph is not None: self.paragraph.append(data)
            if self.heading is not None: self.heading.append(data)
        def handle_endtag(self, tag):
            if tag == 'p' and self.paragraph is not None:
                text = plain(' '.join(self.paragraph)); self.paragraph = None
                if len(text) >= 20:
                    self.all_paragraphs.append(text)
                    for group in self.stack: group['paragraphs'].append(text)
            if tag == 'h1' and self.heading is not None:
                text = plain(' '.join(self.heading)); self.heading = None
                for group in self.stack: group['headings'].append(text)
            if tag == 'article' and self.stack: self.stack.pop()
    # Cointelegraph's current template puts the actual body in a div while
    # unrelated recommendation cards use <article>. Never select those cards.
    # Require both the canonical URL and the actual page headline to match.
    host = urlsplit(url).hostname
    decrypt = host in ('decrypt.co', 'www.decrypt.co')
    bitcoinist = host in ('bitcoinist.com', 'www.bitcoinist.com')
    hankyung = host in ('www.hankyung.com', 'hankyung.com')
    cointelegraph = host in ('cointelegraph.com', 'www.cointelegraph.com')
    if decrypt or bitcoinist or hankyung or cointelegraph:
        class PublisherBody(HTMLParser):
            def __init__(self):
                super().__init__()
                self.canonical = ''; self.headline = []; self.in_heading = False
                self.stack = []; self.parts = []; self.bodies = []
                self.entry_depth = 0
                self.excluded_depth = 0
            def handle_starttag(self, tag, attrs):
                a = dict(attrs)
                classes = set((a.get('class') or '').split())
                if bitcoinist and tag == 'div':
                    if self.entry_depth:
                        self.entry_depth += 1
                    elif 'entry-content' in classes:
                        self.entry_depth = 1
                if tag == 'link' and a.get('rel') == 'canonical':
                    self.canonical = a.get('href', '')
                if tag == 'h1' and (decrypt or (bitcoinist and 'jeg_post_title' in classes)
                                    or (hankyung and 'headline' in classes)
                                    or (cointelegraph and a.get('data-testid') == 'post__title')):
                    self.in_heading = True
                if self.stack:
                    if ((bitcoinist and (tag in ('article', 'aside') or classes & {
                            'jeg_ad', 'ads-wrapper', 'jeg_post_tags', 'trusted-editorial-content',
                            'jnews_related_post', 'newsletter-sign-up', 'wp-caption'}))
                            or (hankyung and (tag in ('article', 'aside', 'figure', 'iframe') or classes & {
                                'related-news', 'article-related', 'article-ad', 'ad-wrap', 'ad-area'}))):
                        if not self.excluded_depth and tag not in _PageText.VOID:
                            self.excluded_depth = len(self.stack) + 1
                    if not self.excluded_depth:
                        self.parts.append(self.get_starttag_text())
                    if tag not in _PageText.VOID: self.stack.append(tag)
                elif tag == 'div' and ((decrypt and 'post-content' in classes)
                                       or (bitcoinist and self.entry_depth == 2 and 'content-inner' in classes)
                                       or (hankyung and a.get('id') == 'articletxt' and 'article-body' in classes)
                                       or (cointelegraph and a.get('data-testid') == 'post__body')):
                    self.stack = [tag]; self.parts = []
            def handle_endtag(self, tag):
                if bitcoinist and tag == 'div' and self.entry_depth:
                    self.entry_depth -= 1
                if tag == 'h1': self.in_heading = False
                if tag in self.stack:
                    index = len(self.stack) - 1 - self.stack[::-1].index(tag)
                    del self.stack[index:]
                    if self.excluded_depth:
                        if len(self.stack) < self.excluded_depth:
                            self.excluded_depth = 0
                    elif self.stack: self.parts.append('</' + tag + '>')
                    else: self.bodies.append(''.join(self.parts)); self.parts = []
            def handle_data(self, data):
                if self.in_heading: self.headline.append(data)
                if self.stack and not self.excluded_depth:
                    from html import escape
                    self.parts.append(escape(data))
        body = PublisherBody(); body.feed(source); body.close()
        if (key(body.canonical) == key(url) and title
                and plain(''.join(body.headline)) == plain(title)
                and len(body.bodies) == 1 and not body.stack):
            parser = Paragraphs()
            section = body.bodies[0]
            if decrypt:
                # Embedded odds widgets and related headlines are separate articles.
                section = re.sub(r'<article\b[^>]*>.*?</article>', '', section, flags=re.I | re.S)
            section = strip_page_furniture(section)
            if hankyung:
                # The story uses plain text separated by <br>. The <p> tags
                # below this container belong to other stories.
                blocks = re.split(r'<(?:br\b[^>]*|/p|/div)>', section, flags=re.I)
                text = '\n'.join(dict.fromkeys(part for part in map(plain, blocks) if part))
            else:
                parser.feed(section); parser.close()
                text = '\n'.join(dict.fromkeys(parser.all_paragraphs))
            if len(text) >= 180:
                return text[:12000]
        if decrypt or hankyung or (bitcoinist and (body.bodies or body.stack or body.headline)):
            return ''

    parser = Paragraphs()
    parser.feed(strip_page_furniture(source)); parser.close()
    exact = [g for g in parser.groups if title and plain(title) in g['headings']]
    groups = exact or ([g for g in parser.groups if g['headings']] if not title else [])
    if not groups and len(parser.groups) == 1 and not parser.groups[0]['headings']:
        groups = parser.groups
    if groups:
        paragraphs = max(groups, key=lambda g: sum(map(len, g['paragraphs'])))['paragraphs']
    elif parser.groups:
        return ''  # Multiple unrelated cards are not evidence for this story.
    else:
        paragraphs = parser.all_paragraphs
    return '\n'.join(dict.fromkeys(paragraphs))[:12000]
