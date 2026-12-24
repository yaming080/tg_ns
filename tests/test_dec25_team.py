"""No network, model calls or deliveries."""
from contextlib import redirect_stdout
from datetime import datetime, timezone
from io import StringIO
import json
from unittest import TestCase
from unittest.mock import Mock, patch

import doorinews_editor as editor
import news_dec25_scope as policy
from news_event_review import review_event
from news_publication import prepare_publication
from news_quality import source_promotion_reason
from news_source_cleanup import publisher_promotion

BANK = "JPMorgan Increases Bet on World's Largest Bitcoin Treasury Firm by 50%"
DENIAL = '‘Engagement Bait,’ Anthony Scaramucci Debunks Two Bitcoin Sell-Off Rumors in 48 Hours'
MEDIA = 'XRP Takes Center Stage at The Wall Street Journal Amid Brutal Crypto Winter'
PHONE = 'Simply Reading News Can Get Your Crypto Wallet Drained on iPhone'
CASES = (
    (BANK, 'JPMorgan raised its reported stake in Strategy and held put options.',
     'The 13F filing shows more Strategy shares and put options in the Bitcoin treasury company.',
     'JP모건이 공시한 스트래티지 지분과 풋옵션 보유량이 증가함', ('#JP모건', '#스트래티지')),
    (DENIAL, 'Scaramucci debunks viral claims about BlackRock.',
     'Anthony Scaramucci called the BlackRock Bitcoin sale rumor false.',
     '앤서니 스카라무치가 블랙록의 비트코인 매도설을 반박함', ('#앤서니스카라무치', '#블랙록')),
    (MEDIA, 'XRP advertising reached The Wall Street Journal, says Nate Geraci.',
     'Nate Geraci shared an XRP ad that appeared on the Wall Street Journal website.',
     'XRP 광고가 월스트리트저널에 게재됐다고 네이트 제라시가 밝힘', ('#XRP', '#월스트리트저널', '#네이트제라시')),
    (PHONE, 'A warning for users of vulnerable iPhones.',
     'A security firm warned of risks to crypto wallets on vulnerable iPhones.',
     '보안 업체가 일부 아이폰에서 암호화폐 지갑 탈취 위험을 경고함', ('#아이폰', '#암호화폐', '#지갑')),
)


def article(title, **extra):
    return dict(dict(title=title, url='https://example.org/story', pub=datetime.now(timezone.utc).isoformat()), **extra)


class OvernightCoverage(TestCase):
    def test_intake_full_article_and_no_backlog(self):
        for title, desc, body, _, _ in CASES:
            with self.subTest(title=title), redirect_stdout(StringIO()):
                item = article(title, desc=desc)
                self.assertTrue(editor.matches_keywords(item, [], [], []))
                self.assertTrue(editor.matches_keywords(dict(item, article_text=body), [], [], []))
                self.assertIn(policy.scope(title), editor._scope_guidance(title))
                for fields in ({'pub': ''}, {'pub': policy.ENABLED_AT.isoformat()},
                               {'page_published_at': '2026-12-23T01:00:00Z'},
                               {'article_text': body, '_source_kind': 'rss_description'},
                               {'article_text': body + ' Sponsored content.'},
                               {'url': 'https://blockmedia.co.kr/example'}):
                    self.assertTrue(editor._is_hard_blocked(dict(item, **fields))[0], fields)

    def test_no_blanket_exceptions(self):
        for title in ('JPMorgan raises Bitcoin put options bet',
                      'Anonymous trader debunks Bitcoin sell-off rumors',
                      'Scaramucci shares Bitcoin sell-off rumors',
                      'XRP price prediction after Wall Street Journal ad',
                      'iPhone security update is released', 'iPhone crypto wallet app launch',
                      'Sui mobile wallet launched on iPhone', 'XRP Ledger vulnerability disclosed'):
            self.assertFalse(policy.scope(title), title)
        for title, text in ((BANK, 'Share prices are higher'),
                            (BANK, 'Bitcoin stake in a 13F filing and put options market'),
                            (DENIAL, 'A rumor circulated about liquidation of assets'),
                            (MEDIA, 'The Wall Street Journal covers digital currencies'),
                            (PHONE, 'A new wallet is available for iPhones')):
            self.assertTrue(editor._is_hard_blocked(article(title, article_text=text))[0], title)
        self.assertEqual(policy.scope('XRP Ad Appears in The Wall Street Journal Amid Crypto Market Downturn'), policy.PLACEMENT)
        self.assertEqual(policy.scope('스카라무치, 비트코인 매도설 일축'), policy.DENIAL)
        self.assertEqual(policy.scope('아이폰 암호화폐 지갑 탈취 주의'), policy.MOBILE)
        self.assertEqual(policy.scope('JP모건, 스트래티지 지분 확대'), policy.STAKE)

    def test_tags_and_duplicate_gate(self):
        for title, desc, body, summary, tags in CASES:
            item = article(title, desc=desc, article_text=body)
            prior = {'channel/1': dict(title=title, url=item['url']+'?utm_source=feed')}
            with self.subTest(title=title), patch.object(editor, '_rewrite_summary', return_value=summary):
                caption = editor.build_message(item)
                for tag in tags:
                    self.assertIn(tag, caption.split('🌐')[0])
                self.assertTrue(caption.endswith(' '.join(editor.FIXED_FOOTER_TAGS)))
                for tag in ('#BTC', '#비트코인'):
                    self.assertEqual(caption.count(tag), 1)
                api = Mock()
                self.assertEqual(review_event(item, summary, prior, api)['status'], 'duplicate')
                api.assert_not_called()
        with patch.object(editor, '_rewrite_summary', return_value=summary):
            choose = Mock(return_value=(None, []))
            result = prepare_publication(item, editor.build_message, api, 'mock', choose, Mock(return_value=dict(status='new')))
            self.assertEqual(result['status'], 'held')
            choose.assert_called_once()

    def test_own_section_only(self):
        url = 'https://cryptopotato.com/report/'
        node = {'@id': url+'#article', '@type': 'NewsArticle', 'articleSection': ['Press Release']}
        html = '<script type="application/ld+json">'+json.dumps({'@graph': [node]})+'</script>'
        self.assertTrue(publisher_promotion(html, url+'?utm_source=feed'))
        self.assertFalse(publisher_promotion(html, url+'other-story'))
        self.assertFalse(publisher_promotion('<nav>Press Release</nav>', url))
        self.assertTrue(source_promotion_reason(article(MEDIA, _publisher_promotion=True)))
