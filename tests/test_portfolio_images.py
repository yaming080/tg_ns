"""Photo and video review must reject individual and mixed non-portfolio symbols."""
import hashlib
import io
import json
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch

from PIL import Image
import news_images as images
from news_asset_scope import PORTFOLIO_COINS


def photo(color):
    output = io.BytesIO()
    Image.new('RGB', (640, 360), color).save(output, format='PNG')
    return output.getvalue()


def result(coins, **update):
    answer = dict(approved=True, reason='대상 확인', checks=dict.fromkeys(images.IMAGE_CHECKS, True))
    if coins is not None:
        answer['visible_asset_tickers'] = coins
    answer['checks'].update(update)
    return SimpleNamespace(output_text=json.dumps(answer))


class ImageAssetTests(TestCase):
    def test_required_list_and_independent_allowlist(self):
        data = photo('aqua')
        for coins, expected in [([], True), (['btc', 'ETH'], True), (list(PORTFOLIO_COINS), True),
                                (['XRP', 'SOL'], False), (['Unknown'], False), (['SUI'], False),
                                (['LDO'], False), (['unlisted'], False), (['USDc', ' '], False),
                                (None, False), ('BTC', False), ([1], False)]:
            with self.subTest(coins=coins):
                client = Mock()
                client.responses.create.return_value = result(coins)
                ok, _ = images.review_image(client, 'existing-model', {'title':'Solana stablecoin volume'},
                                            '스테이블코인 송금 통계', data, 'image/png')
                self.assertEqual(ok, expected)

    def test_flag_and_list_must_agree(self):
        client = Mock()
        client.responses.create.return_value = result([], portfolio_assets_only=False)
        self.assertFalse(images.review_image(client, 'existing-model', {}, '', photo('red'), 'image/png')[0])

    def test_known_art_and_multiple_marks_not_sent_for_paid_review(self):
        pic = photo('purple')
        with patch.object(images, '_BLOCKED_COVERS', {hashlib.sha256(pic).hexdigest()}):
            review = Mock()
            s = {'url':'https://news.example/article', '_article_images':(
                 'https://news.example/article', [('https://img.example/27.png', 'BTC와 솔라나 로고')]),
                 'image_url':'https://img.example/opaque.png'}
            image, attempts = images.select_image(s, '', None, None, fetch=lambda u:pic, review=review)
            self.assertIsNone(image)
            self.assertEqual(len(attempts), 2)
            review.assert_not_called()

    def test_x_media_uses_next_photo_and_frames_have_the_same_review(self):
        urls = ['https://img.example/abc.png', 'https://img.example/def.png']
        client = Mock()
        client.responses.create.side_effect = [result(['ETH', 'SOL']), result([])]
        s = {'_source_kind':'doori_x', 'url':'https://x.com/account/status/234', '_x_images':urls}
        image, attempts = images.select_image(s, '회사 사진', client, 'existing-model',
                                               fetch=lambda u:photo('red' if u == urls[0] else 'green'))
        self.assertEqual(image.source_url, urls[1])
        self.assertEqual([x['accepted'] for x in attempts], [False, True])
        client.responses.create.side_effect = [result(['SUI'])]
        s.update(_x_images=[], _x_video='https://video.example/example')
        with patch.object(images, 'video_stills', return_value=[photo('green')]):
            self.assertIsNone(images.select_image(s, '회사 사진', client, 'existing-model')[0])

    def test_no_coin_in_caption_or_url_query_can_authorize_a_logo(self):
        self.assertFalse(images.outside_coin_art('https://example.com/Solana-coin/office.jpg?name=solana-logo'))
        self.assertTrue(images.outside_coin_art('https://img.example/solana%2Dlogo.png'))
        self.assertTrue(images.outside_coin_art('https://img.example/31.png', 'Sui coin'))
        self.assertFalse(images.outside_coin_art('https://img.example/solarium.jpg'))
        self.assertFalse(images.outside_coin_art('https://img.example/office.jpg', '은행이 솔라나를 지원'))

    def test_fresh_page_descriptions_checked_before_fetching_the_photo(self):
        url = 'https://news.example/report'
        page = ('<article><img src="/1.jpg" alt="ETH / SOL logos">'
                '<img src="/2.jpg" alt="라이도 로고">'
                '<img src="/3.jpg" alt="Solana stablecoin payment report"></article>')
        downloaded = []
        def fetch(address, *_):
            if address == url:
                return page.encode()
            downloaded.append(address)
            return photo('white')
        review = Mock(return_value=(True, '달러 자료사진'))
        pic, rejected = images.select_image({'url':url}, '', None, None, fetch=fetch, review=review)
        self.assertEqual(pic.source_url, 'https://news.example/3.jpg')
        self.assertEqual(downloaded, [pic.source_url])
        self.assertEqual([r['accepted'] for r in rejected], [False, False, True])
        review.assert_called_once()

    def test_only_network_context_does_not_label_a_neutral_photo(self):
        self.assertFalse(images.outside_coin_art('https://img.example/solana-stablecoins.jpg'))
        self.assertFalse(images.outside_coin_art('https://img.example/office.jpg', '솔라나 스테이블코인 송금액'))
        self.assertTrue(images.outside_coin_art('https://img.example/office.jpg', 'SOL'))
        self.assertTrue(images.outside_coin_art('https://img.example/solana-token.jpg'))
        self.assertTrue(images.outside_coin_art('https://img.example/a.jpg', '라이도 코인'))
