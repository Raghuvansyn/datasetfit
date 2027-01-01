"""Same-file GitHub download regression; transports are mocked, not live evidence."""
import asyncio
import copy
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import github_raw_sample_url, inspect_live_candidates, make_loader, new_run, report_markdown
from safe_fetch import FetchError

PREVIEW = 'https://github.com/allisonhorst/palmerpenguins/blob/main/inst/extdata/penguins.csv'
RAW = 'https://github.com/allisonhorst/palmerpenguins/raw/main/inst/extdata/penguins.csv'
BRIEF = {'question': 'Compare penguin bill length and check missing values.',
         'mode': 'live', 'required_columns': ['species', 'bill_length_mm'], 'region': ''}
SAMPLE = b'species,bill_length_mm\nAdelie,39.1\nAdelie,NA\n'


class GitHubDownloads(unittest.TestCase):
    def test_oversized_url_is_not_truncated_into_a_different_download(self):
        run = new_run(copy.deepcopy(BRIEF))
        url = PREVIEW + '?token=' + 'x' * 2100
        with patch('engine.fetch_public') as fetch:
            asyncio.run(inspect_live_candidates(run, BRIEF, [{'url': url}]))
        fetch.assert_not_called()
        self.assertEqual(run['usage']['sample_fetches'], 0)
        self.assertEqual(run['candidates'][0]['url'], '')
        self.assertNotIn('download_resolution', run['candidates'][0])

    def test_same_file_suffix_is_preserved_without_guessing_branch_boundaries(self):
        cases = [
            (PREVIEW, RAW),
            (PREVIEW + '#L10-L20', RAW),
            (PREVIEW + '?raw=true', RAW),
            ('https://github.com/owner/repo/blob/feature/data/records.json',
             'https://github.com/owner/repo/raw/feature/data/records.json'),
            ('https://github.com/owner/repo/blob/' + 'a' * 40 + '/a%20b.CSV',
             'https://github.com/owner/repo/raw/' + 'a' * 40 + '/a%20b.CSV'),
        ]
        for original, expected in cases:
            with self.subTest(original=original):
                self.assertEqual(github_raw_sample_url(original), expected)

    def test_non_file_and_ambiguous_urls_are_never_rewritten(self):
        urls = [RAW, 'https://raw.githubusercontent.com/o/r/main/data.csv',
            PREVIEW.replace('github.com', 'github.com.attacker.test'),
            PREVIEW.replace('github.com', 'user:secret@github.com'),
            PREVIEW.replace('github.com', 'github.com:8443'),
            PREVIEW.replace('https:', 'http:'), PREVIEW + '?token=secret',
            PREVIEW + '?raw=1', '\x00' + PREVIEW, '\x1f' + PREVIEW, PREVIEW + '#\x7f',
            PREVIEW.replace('/blob/', '/tree/'), PREVIEW.replace('.csv', '.md'),
            PREVIEW.replace('/main/', '/feature%2fdata/'),
            PREVIEW.replace('/main/', '/..%2fmain/'),
            PREVIEW.replace('/main/', '/%2e%2e/'),
            PREVIEW.replace('/main/', '/%252e%252e/'),
            PREVIEW.replace('/main/', '/%5cmain/'),
            PREVIEW.replace('/main/', '/%00main/'),
            PREVIEW.replace('/main/', '//main/'),
            PREVIEW.replace('/main/', '/main%QQ/'),
            'https://github.com/owner/repo/blob/main/', 'http://[invalid', '']
        for url in urls:
            with self.subTest(url=url):
                self.assertEqual(github_raw_sample_url(url), url)

    def inspect(self, url=PREVIEW, sample=None, error=None):
        raw = {'name': 'Penguins test fixture', 'url': url,
               'source_url': 'https://allisonhorst.github.io/palmerpenguins/', 'format': 'csv',
               'evidence': [{'label': 'Source', 'url': 'https://example.org/source'}]}
        saved = copy.deepcopy(raw)
        request = copy.deepcopy(BRIEF)
        run = new_run(request)
        with patch('engine.fetch_public', return_value=sample or {'body': SAMPLE, 'truncated': False}, side_effect=error) as fetch:
            asyncio.run(inspect_live_candidates(run, request, [raw]))
        self.assertEqual(raw, saved)
        self.assertEqual(request, BRIEF)
        self.assertEqual(run['usage']['sample_fetches'], 1)
        return run, fetch

    def test_preview_download_inspection_report_and_loader_use_same_file(self):
        run, fetch = self.inspect(sample={'body': SAMPLE, 'url': 'https://raw.githubusercontent.com/allisonhorst/palmerpenguins/refs/heads/main/inst/extdata/penguins.csv'})
        fetch.assert_called_once_with(RAW)
        candidate = run['candidates'][0]
        self.assertEqual(candidate['sample_row_count'], 2)
        self.assertEqual(candidate['url'], RAW)
        self.assertEqual(candidate['download_resolution']['original_url'], PREVIEW)
        self.assertEqual(candidate['evidence'][0]['url'], PREVIEW)
        self.assertEqual(candidate['sample_rows'][1]['bill_length_mm'], 'NA')
        self.assertIn(PREVIEW, report_markdown(run))
        self.assertIn(RAW, report_markdown(run))
        namespace = {'__name__': 'loader_test'}
        exec(compile(make_loader(run), 'loader.py', 'exec'), namespace)
        self.assertEqual(namespace['ORIGINAL_BRIEF'], run['request'])
        namespace['fetch_public'] = Mock(return_value={'body': SAMPLE})
        self.assertEqual(len(namespace['load_sample']()[1]), 2)
        namespace['fetch_public'].assert_called_once_with(RAW)

    def test_raw_download_failure_does_not_probe_other_sources_or_invent_loader(self):
        run, fetch = self.inspect(error=FetchError('The data server returned HTTP 404.'))
        fetch.assert_called_once_with(RAW)
        candidate = run['candidates'][0]
        self.assertEqual(candidate['sample_rows'], [])
        self.assertIn('404', candidate['reason'])
        self.assertEqual(candidate['download_resolution']['original_url'], PREVIEW)
        with self.assertRaises(ValueError):
            make_loader(run)

    def test_html_is_still_rejected_after_resolution_and_on_other_hosts(self):
        for url in [PREVIEW, 'https://example.org/data.csv']:
            with self.subTest(url=url):
                run, fetch = self.inspect(url=url, sample={'body': b'<html>Preview only</html>'})
                self.assertEqual(run['candidates'][0]['fit'], 'reject')
                self.assertIn('HTML page', run['candidates'][0]['reason'])
                fetch.assert_called_once_with(RAW if url == PREVIEW else url)
                with self.assertRaises(ValueError):
                    make_loader(run)

    def test_normalized_destination_still_passes_through_private_address_guard(self):
        private = [(2, 1, 6, '', ('127.0.0.1', 443))]
        run = new_run(copy.deepcopy(BRIEF))
        with patch('safe_fetch.socket.getaddrinfo', return_value=private), patch('safe_fetch.socket.create_connection') as connect:
            asyncio.run(inspect_live_candidates(run, BRIEF, [{'url': PREVIEW}]))
        connect.assert_not_called()
        self.assertIn('Private', run['candidates'][0]['reason'])
        self.assertEqual(run['candidates'][0]['sample_rows'], [])


if __name__ == '__main__':
    unittest.main()
