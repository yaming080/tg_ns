"""Excluded publishers, shared by RSS, X quotes and media redirects."""
import re
from html import unescape
from urllib.parse import unquote


# Match host labels and citations, including subdomains and encoded links.
# The Block (theblock.co) is distinct from Korea's The Block Post.
_HOST = re.compile(
    r'(?<![a-z0-9_-])(?:dstreet\.io|coindeskkorea\.com|decenter\.kr|'
    r'decenter\.sedaily\.com|joind\.io|blockmedia\.co\.kr|(?:the)?blockpost\.com)'
    r'(?![a-z0-9_-]|\.[a-z0-9])', re.I)
_NAME = re.compile(
    r'디스트리트|코인데스크\s*코리아|디센터(?!럴)|조인디|블록\s*미디어|블록\s*포스트|'
    r'(?<![a-z0-9_])(?:d\.street|dstreet|coin\s*desk\s*korea|decenter(?:kr)?|'
    r'join(?:\s*:\s*)?d|block\s*media(?:kr)?|the\s*block\s*post)(?![a-z0-9_])', re.I)


def excluded_publisher(value):
    text = unquote(unescape(str(value or '')))
    return bool(_HOST.search(text) or _NAME.search(text))


def excluded_story(story):
    return any(excluded_publisher(story.get(key)) for key in (
        'url', 'source', 'publisher', 'source_name', 'feed', 'source_url',
        'final_url', 'title', 'desc', 'article_text'))
