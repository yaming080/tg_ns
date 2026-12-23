import unittest
from unittest.mock import patch

import doorinews_editor as editor
from news_images import public_url
from news_publisher_policy import excluded_story


class PublisherPolicy(unittest.TestCase):
    def test_six_exclusions_apply_before_paid_review(self):
        for host, name, english in (
            ('dstreet.io', '디스트리트', 'D.STREET'),
            ('coindeskkorea.com', '코인데스크코리아', 'CoinDesk Korea'),
            ('decenter.kr', '디센터', 'Decenter'),
            ('joind.io', '조인디', 'JOIN:D'),
            ('blockmedia.co.kr', '블록미디어', 'Block Media'),
            ('blockpost.com', '더블록포스트', 'The Block Post'),
        ):
            with self.subTest(host=host), patch.object(editor, '_rewrite_summary') as review:
                url = 'https://www.' + host + '/article/123'
                self.assertTrue(excluded_story({'url':url}))
                self.assertTrue(excluded_story({'publisher':english}))
                self.assertTrue(excluded_story({'article_text':name + '에 따르면'}))
                self.assertFalse(editor.matches_keywords({'url':url}, [], [], []))
                self.assertEqual(editor.build_message({'url':url}), '')
                review.assert_not_called()
                with self.assertRaisesRegex(ValueError, '금지 매체'):
                    public_url(url)

    def test_separate_outlets_and_unrelated_words(self):
        self.assertFalse(excluded_story({'url':'https://www.theblock.co/news/markets/',
            'source':'더블록', 'title':'The Block posts news on decentralized payments',
            'article_text':'디센터럴랜드 소식'}))
        self.assertTrue(excluded_story({'desc':'출처 https%3A%2F%2Fdecenter.sedaily.com%2Fnews'}))
