"""Offline regression checks for untrusted public-table inputs."""
import sys
from pathlib import Path
import unittest
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import parse_sample, make_loader, new_run, validate_candidate
from safe_fetch import FetchError, fetch_public, public_target


class SampleBoundaries(unittest.TestCase):
    def test_json_preserves_zero_false_and_null(self):
        _, rows = parse_sample(b'[{"n":0,"enabled":false,"missing":null}]', 'json')
        self.assertEqual(rows[0]['n'], '0')
        self.assertIn(rows[0]['enabled'].lower(), ['false'])
        self.assertEqual(rows[0]['missing'], '')

    def test_blank_and_duplicate_headers_are_rejected(self):
        for body in [b',b\n1,2\n', b'a,a\n1,2\n']:
            with self.subTest(body=body), self.assertRaises(FetchError):
                parse_sample(body, 'csv')

    def test_long_headers_cannot_silently_collide(self):
        body = (('a' * 120 + 'X') + ',' + ('a' * 120 + 'Y') + '\n1,2\n').encode()
        try:
            columns, rows = parse_sample(body, 'csv')
        except FetchError:
            return
        self.assertEqual(len(set(columns)), 2)
        self.assertEqual(len(rows[0]), 2)

    def test_long_distinct_values_are_not_reported_as_duplicate_rows(self):
        body = ('label\n' + 'a' * 240 + 'X\n' + 'a' * 240 + 'Y\n').encode()
        request = {'mode': 'demo', 'question': 'Inspect labels', 'required_columns': ['label'], 'region': ''}
        candidate = validate_candidate({'name': 'Long labels', 'format': 'csv'}, request,
                                       {'body': body, 'truncated': False})
        duplicate = next(check for check in candidate['checks'] if check['name'] == 'Duplicate rows')
        self.assertEqual(duplicate['status'], 'pass')
        self.assertTrue(duplicate['detail'].startswith('0 identical'))

    def test_json_column_cap_is_not_silent_truncation(self):
        body = ('[{' + ','.join('"c%d":%d' % (i, i) for i in range(61)) + '}]').encode()
        with self.assertRaises(FetchError):
            parse_sample(body, 'json')

    def test_truncated_quoted_csv_does_not_invent_completed_row(self):
        body = b'a,b\n0,valid\n1,"hello\nworld'
        try:
            _, rows = parse_sample(body, 'csv', truncated=True)
        except FetchError:
            return
        self.assertEqual(rows, [{'a': '0', 'b': 'valid'}])

    def test_html_nested_and_truncated_json_rejected(self):
        cases = [(b'<html>not data</html>', 'csv', False),
                 (b'[{"nested":{"x":1}}]', 'json', False),
                 (b'[{"x":1}]', 'json', True)]
        for body, kind, truncated in cases:
            with self.subTest(kind=kind, body=body), self.assertRaises(FetchError):
                parse_sample(body, kind, truncated)

    def test_no_loader_for_rejected_candidate(self):
        request = {'mode': 'demo', 'question': 'Need field b', 'required_columns': ['b'], 'region': ''}
        run = new_run(request)
        run['candidates'] = [validate_candidate({'name': 'Incomplete', 'format': 'csv'}, request,
                                               {'body': b'a\n1\n', 'truncated': False})]
        with self.assertRaises(ValueError):
            make_loader(run)


class FetchBoundaries(unittest.TestCase):
    def test_https_remaining_deadline_and_byte_cap(self):
        response = MagicMock()
        response.status = 200
        response.getheader.side_effect = lambda name, default=None: default
        response.read.return_value = b'abcd'
        connection = MagicMock()
        connection.getresponse.return_value = response
        sock = MagicMock()
        context = MagicMock()
        context.wrap_socket.return_value = sock
        with patch('safe_fetch.public_target', return_value=('https', 'dataset.example', 443, '93.184.216.34')), patch('safe_fetch.time.monotonic', side_effect=[100, 100, 100, 118, 118, 118, 118]), patch('safe_fetch.socket.create_connection', return_value=sock) as connect, patch('safe_fetch.ssl.create_default_context', return_value=context), patch('safe_fetch.http.client.HTTPConnection', return_value=connection), patch('safe_fetch.threading.Timer') as timer:
            result = fetch_public('https://dataset.example/sample.csv', max_bytes=3)
        connect.assert_called_once_with(('93.184.216.34', 443), timeout=4)
        sock.settimeout.assert_called_once_with(2)
        self.assertEqual(timer.call_args.args[0], 2)
        response.read.assert_called_once_with(4)
        self.assertEqual(result['body'], b'abc')
        self.assertTrue(result['truncated'])

    def test_malformed_urls_are_controlled_failures(self):
        for url in ['http://[invalid', 'http://\ud800.example/a', 'http://user:password@example.com/x', 'file:///etc/passwd']:
            with self.subTest(url=repr(url)), self.assertRaises(FetchError):
                public_target(url)

    def test_private_and_mixed_dns_are_rejected(self):
        def address(ip):
            return (2, 1, 6, '', (ip, 80))
        for addresses in [[address('127.0.0.1')], [address('93.184.216.34'), address('10.0.0.1')]]:
            with self.subTest(addresses=addresses), patch('safe_fetch.socket.getaddrinfo', return_value=addresses), self.assertRaises(FetchError):
                public_target('http://dataset.example/sample.csv')

    def test_redirect_to_private_host_is_revalidated(self):
        response = MagicMock()
        response.status = 302
        response.getheader.side_effect = lambda key, default=None: 'http://127.0.0.1/private' if key == 'Location' else default
        connection = MagicMock()
        connection.getresponse.return_value = response
        def dns(host, port, **kwargs):
            ip = '127.0.0.1' if host == '127.0.0.1' else '93.184.216.34'
            return [(2, 1, 6, '', (ip, port))]
        with patch('safe_fetch.socket.getaddrinfo', side_effect=dns), patch('safe_fetch.socket.create_connection') as connect, patch('safe_fetch.http.client.HTTPConnection', return_value=connection), self.assertRaises(FetchError):
            fetch_public('http://dataset.example/sample.csv')
        self.assertEqual(connect.call_count, 1)


if __name__ == '__main__':
    unittest.main()
