"""Free candidate ordering only; visual/byte checks still decide acceptance."""
import re
from urllib.parse import unquote

BRANDS = (
    (r'UniCredit|유니크레디?트|유니크레딧', r'unicredit|유니크레딧|유니크레디트'),
    (r'Ethena|에테나', r'ethena|\bena\b|에테나'),
    (r'\bUBS\b|유비에스', r'\bubs\b|유비에스'),
    (r'\bH100\b', r'\bh100\b'),
    (r'Two\s*Prime|투프라임', r'two[\W_]*prime|twoprime|투프라임'),
    (r'Binance|바이낸스', r'binance|바이낸스'),
    (r'\bMEXC\b|멕스씨', r'mexc|멕스씨'),
    (r'\bCrypto\.com\b|크립토닷컴', r'crypto[\W_]*com|크립토닷컴'),
    (r'\bGate(?:\.io)?\b|게이트', r'(?<![a-z])gate(?![a-z])|게이트'),
    (r'우리은행|Woori Bank', r'woori|우리은행|우리WON'),
    (r'신한은행|Shinhan Bank', r'shinhan|신한은행'),
    (r'주택금융공사|주금공', r'주택금융공사|주금공|housing[\W_]*finance'),
    (r'스카라무치|Scaramucci', r'스카라무치|scaramucci|skybridge'),
    (r'상품선물거래위원회|CFTC', r'cftc|상품선물거래위원회'),
    (r'법원행정처|법원.{0,20}재산조회|courts?.{0,28}debtor', r'법원|court(?:house)?'),
)


def prioritize(urls, title, descriptions):
    """Use the earliest named subject, not an incidental partner/underlying."""
    matches = [(m.start(), asset) for pattern, asset in BRANDS
               if (m := re.search(pattern, title, re.I))]
    # An identified wallet app or device is a better lead than a generic
    # coin image. Do not fetch new URLs or treat the filename as approval.
    wallet = re.search(r'\bwallet\s+([A-Z][A-Za-z0-9]{2,30})\s+(?:to\s+)?(?:shut|clos|end|discontinu|wind)', title)
    if wallet:
        matches.append((wallet.start(), re.escape(wallet[1])))
    if not matches:
        return urls
    subject = min(matches, key=lambda pair: pair[0])[1]
    def rank(url):
        evidence = unquote(url) + ' ' + descriptions.get(url, '')
        # Metadata is a ranking hint, never approval or a license to add images.
        return 0 if re.search(subject, evidence, re.I) else 1
    return sorted(urls, key=rank)
