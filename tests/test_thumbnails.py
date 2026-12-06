import importlib.util
from pathlib import Path
import tempfile
import unittest

spec = importlib.util.spec_from_file_location('thumbnail_host', Path(__file__).parents[1] / 'host/host.py')
host = importlib.util.module_from_spec(spec)
spec.loader.exec_module(host)

NICONICO_THUMBNAILS = [
    {'id': 'url', 'url': 'https://nicovideo.cdn.nimg.jp/thumbnails/47042727/47042727.8376000', 'preference': 0},
    {'id': 'middleUrl', 'url': 'https://nicovideo.cdn.nimg.jp/thumbnails/47042727/47042727.8376000.M', 'preference': 1},
    {'id': 'largeUrl', 'url': 'https://nicovideo.cdn.nimg.jp/thumbnails/47042727/47042727.8376000.L', 'preference': 2},
    {'id': 'player', 'url': 'https://img.cdn.nimg.jp/s/nicovideo/thumbnails/47042727/47042727.8376000.original/a960x540l.webp?key=abc', 'preference': 3, 'width': 960, 'height': 540},
    {'id': 'ogp', 'url': 'https://goptim.video.nimg.jp/thumbnail/1280x720?b=p&i=47042727.8376000&key=xyz', 'preference': 4, 'width': 1280, 'height': 720},
]


class CleanThumbnailUrlTests(unittest.TestCase):
    def test_niconico_ogp_is_avoided_and_player_is_chosen(self):
        self.assertEqual(host.clean_thumbnail_url(NICONICO_THUMBNAILS), NICONICO_THUMBNAILS[3]['url'])

    def test_without_ogp_no_replacement(self):
        thumbs = [t for t in NICONICO_THUMBNAILS if t['id'] != 'ogp']
        self.assertIsNone(host.clean_thumbnail_url(thumbs))

    def test_youtube_like_thumbnails_are_untouched(self):
        thumbs = [{'id': 'maxres', 'url': 'https://i.ytimg.com/vi/abc/maxresdefault.jpg', 'width': 1280, 'height': 720}]
        self.assertIsNone(host.clean_thumbnail_url(thumbs))

    def test_ogp_only_has_no_clean_candidate(self):
        self.assertIsNone(host.clean_thumbnail_url([NICONICO_THUMBNAILS[-1]]))

    def test_empty_and_invalid_inputs(self):
        self.assertIsNone(host.clean_thumbnail_url(None))
        self.assertIsNone(host.clean_thumbnail_url([]))
        self.assertIsNone(host.clean_thumbnail_url([{'id': 'x'}, 'junk', None]))

    def test_command_requests_thumbnail_metadata(self):
        args = host.command('https://www.nicovideo.jp/watch/sm47042727', options={'media': 'thumbnail'})
        self.assertTrue(any(a.startswith('before_dl:VBTHUMB:') for a in args))


class FetchThumbnailTests(unittest.TestCase):
    def test_fetch_writes_file_with_url_suffix(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / 'source.webp'
            source.write_bytes(b'\xff\xd8\xff\xe0fake-jpeg')
            result = host.fetch_thumbnail(source.as_uri(), tmp)
            # The .webp suffix is kept from the URL; content is stored as-is.
            self.assertEqual(result.name, 'clean-thumb.webp')
            self.assertEqual(result.read_bytes(), b'\xff\xd8\xff\xe0fake-jpeg')

    def test_clean_thumbnail_for_uses_meta_and_falls_back_silently(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / 'thumb.jpg'
            source.write_bytes(b'img')
            thumbs = [
                {'id': 'ogp', 'url': 'https://goptim.video.nimg.jp/thumbnail/1280x720?key=x', 'width': 1280, 'height': 720},
                {'id': 'player', 'url': source.as_uri(), 'width': 960, 'height': 540},
            ]
            result = host.clean_thumbnail_for({'id': 'sm1'}, {'sm1': thumbs}, tmp)
            self.assertIsNotNone(result)
            self.assertEqual(result.read_bytes(), b'img')
            # Unknown id -> no replacement, no exception.
            self.assertIsNone(host.clean_thumbnail_for({'id': 'sm2'}, {'sm1': thumbs}, tmp))
            # Broken clean URL -> silent fallback to None.
            broken = [thumbs[0], {'id': 'player', 'url': 'https://invalid.invalid/x.jpg', 'width': 1, 'height': 1}]
            self.assertIsNone(host.clean_thumbnail_for({'id': 'sm1'}, {'sm1': broken}, tmp))


if __name__ == '__main__':
    unittest.main()
