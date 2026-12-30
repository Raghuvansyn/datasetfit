"""Bounded public HTTP GETs with DNS validation and pinned socket addresses."""
from __future__ import annotations

import http.client
import ipaddress
import queue
import socket
import ssl
import threading
import time
from urllib.parse import urljoin, urlsplit

MAX_BYTES = 262_144


class FetchError(Exception):
    pass


def public_target(url: str, deadline: float | None = None) -> tuple[str, str, int, str]:
    deadline = deadline or time.monotonic() + 20
    try:
        parsed = urlsplit(url)
    except ValueError:
        raise FetchError("Malformed data URL.") from None
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise FetchError("Only public HTTP(S) data links are supported.")
    if parsed.username or parsed.password:
        raise FetchError("URLs with embedded credentials are not supported.")
    try:
        port = parsed.port or (443 if parsed.scheme == "https" else 80)
    except ValueError:
        raise FetchError("Invalid port.") from None
    if port not in {80, 443}:
        raise FetchError("Only standard web ports are supported.")
    try:
        hostname = parsed.hostname.encode("idna").decode("ascii")
    except UnicodeError:
        raise FetchError("Malformed data hostname.") from None
    answers = queue.Queue(maxsize=1)
    def resolve():
        try:
            answers.put(socket.getaddrinfo(hostname, port, type=socket.SOCK_STREAM))
        except OSError:
            answers.put(None)
    threading.Thread(target=resolve, daemon=True).start()
    try:
        addresses = answers.get(timeout=max(0.001, min(4, deadline - time.monotonic())))
    except queue.Empty:
        raise FetchError("The data host lookup timed out.") from None
    if not addresses:
        raise FetchError("The data host could not be resolved.")
    ips = list(dict.fromkeys(address[4][0] for address in addresses))
    if not ips or any(not ipaddress.ip_address(ip).is_global for ip in ips):
        raise FetchError("Private, local, reserved, and mixed-address hosts are blocked.")
    return parsed.scheme, hostname, port, ips[0]


def fetch_public(url: str, max_bytes: int = MAX_BYTES) -> dict:
    current = url
    deadline = time.monotonic() + 20
    for hop in range(4):
        if time.monotonic() >= deadline:
            raise FetchError("The sample exceeded its total download deadline.")
        scheme, host, port, address = public_target(current, deadline)
        parsed = urlsplit(current)
        target = (parsed.path or "/") + ("?" + parsed.query if parsed.query else "")
        connection = http.client.HTTPConnection(host, port, timeout=12)
        timer = None
        try:
            # Connect to the already-validated IP, not a second DNS resolution.
            remaining = max(0.001, deadline - time.monotonic())
            raw_socket = socket.create_connection((address, port), timeout=min(4, remaining))
            if time.monotonic() >= deadline:
                raw_socket.close()
                raise FetchError("The sample exceeded its total download deadline.")
            raw_socket.settimeout(min(4, max(0.001, deadline - time.monotonic())))
            if scheme == "https":
                try:
                    raw_socket = ssl.create_default_context().wrap_socket(raw_socket, server_hostname=host)
                except Exception:
                    raw_socket.close()
                    raise
            connection.sock = raw_socket
            def expire(sock=raw_socket):
                try:
                    sock.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass
                sock.close()
            timer = threading.Timer(max(0.001, deadline - time.monotonic()), expire)
            timer.daemon = True
            timer.start()
            connection.request("GET", target, headers={
                "Host": host if port in {80, 443} else f"{host}:{port}",
                "Accept": "text/csv,application/json,text/plain;q=0.8",
                "Accept-Encoding": "identity",
                "User-Agent": "DatasetFit/0.1 (public dataset sample inspection)",
            })
            response = connection.getresponse()
            if response.status in {301, 302, 303, 307, 308}:
                location = response.getheader("Location")
                if not location or hop == 3:
                    raise FetchError("The data link has too many or invalid redirects.")
                current = urljoin(current, location)
                continue
            if response.status != 200:
                raise FetchError(f"The data server returned HTTP {response.status}.")
            if response.getheader("Content-Encoding", "identity").lower() not in {"", "identity"}:
                raise FetchError("Compressed samples are not supported by this bounded inspector.")
            payload = response.read(max_bytes + 1)
            if time.monotonic() >= deadline:
                raise FetchError("The sample exceeded its total download deadline.")
            return {"url": current, "body": payload[:max_bytes],
                    "truncated": len(payload) > max_bytes,
                    "content_type": response.getheader("Content-Type", "")}
        except FetchError:
            raise
        except (OSError, ssl.SSLError, http.client.HTTPException):
            raise FetchError("The sample download failed or timed out.") from None
        finally:
            if timer is not None:
                timer.cancel()
            connection.close()
    raise FetchError("The data link could not be resolved.")

# Parser and limits are shared with DatasetFit's inspected sample checks.
import csv, io, json
MAX_ROWS = 200
MAX_COLUMNS = 60

def text(value: object, limit: int | None = 800) -> str:
    return ("" if value is None else str(value))[:limit]

def parse_sample(body: bytes, kind: str, truncated: bool = False) -> tuple[list[str], list[dict]]:
    try:
        decoded = body.decode("utf-8-sig")
        if kind == "json" or decoded.lstrip().startswith(("[", "{")):
            if truncated:
                raise FetchError("The JSON exceeds the sample limit; a complete bounded JSON sample is required.")
            data = json.loads(decoded)
            if isinstance(data, dict):
                data = next((data[key] for key in ("data", "results", "records")
                             if isinstance(data.get(key), list)), None)
            if not isinstance(data, list) or not data or not all(isinstance(row, dict) for row in data[:MAX_ROWS]):
                raise FetchError("JSON must contain a nonempty array of flat records.")
            rows = data[:MAX_ROWS]
            columns = list(dict.fromkeys(str(key) for row in rows for key in row))
        else:
            if decoded.lstrip().lower().startswith(("<!doctype", "<html")):
                raise FetchError("The link returned an HTML page instead of CSV or JSON data.")
            if truncated:
                decoded = decoded.rsplit("\n", 1)[0]
            reader = csv.DictReader(io.StringIO(decoded), strict=True)
            columns = list(reader.fieldnames or [])
            if not columns or len(columns) > MAX_COLUMNS or len(set(columns)) != len(columns):
                raise FetchError("CSV headers are empty, duplicated, or exceed the column limit.")
            rows = []
            for index, row in enumerate(reader):
                if index >= MAX_ROWS:
                    break
                if None in row:
                    raise FetchError("A CSV row has more cells than its header.")
                rows.append(row)
        if not rows:
            raise FetchError("The sample has no data rows.")
        if not columns or len(columns) > MAX_COLUMNS or any(not column.strip() or len(column) > 120 for column in columns):
            raise FetchError("Headers must be nonempty, at most 120 characters, and at most 60 columns.")
        if any(isinstance(value, (dict, list)) for row in rows for value in row.values()):
            raise FetchError("Nested JSON records are outside this flat-table MVP.")
        return columns, [
            {key: text(value, None) for key, value in row.items() if key in columns}
            for row in rows]
    except (UnicodeError, json.JSONDecodeError, csv.Error):
        raise FetchError("The sample could not be parsed as UTF-8 CSV or JSON.") from None

# Selected source is data, never executable code.
SOURCE_URL = 'https://raw.githubusercontent.com/danwild/bike-share-prediction/master/Bike-Sharing-Dataset/day.csv'
# Refuse silent schema drift from the previously inspected sample.
EXPECTED_COLUMNS = ['instant', 'dteday', 'season', 'yr', 'mnth', 'holiday', 'weekday', 'workingday', 'weathersit', 'temp', 'atemp', 'hum', 'windspeed', 'casual', 'registered', 'cnt']
# This loader returns at most 200 rows, not the full dataset.
ORIGINAL_BRIEF = {'question': 'Can I build a daily bike-rental demand model from the UCI Bike Sharing day.csv dataset? Find a direct public CSV and corroborating dataset documentation through multiple relevant services. I need dteday, cnt, temp, hum, and windspeed. Explain documented units or scaling and target-leakage limitations; do not claim those are independently verified from a bounded sample.', 'region': '', 'start_date': '2011-01-01', 'end_date': '2012-12-31', 'required_columns': ['dteday', 'cnt', 'temp', 'hum', 'windspeed'], 'time_grain': 'day', 'mode': 'live'}

def load_sample():
    sample = fetch_public(SOURCE_URL)
    columns, rows = parse_sample(sample['body'], '', sample.get('truncated', False))
    missing = [name for name in EXPECTED_COLUMNS if name not in columns]
    if missing:
        raise FetchError('Source schema changed; previously observed columns are missing: ' + ', '.join(missing))
    return columns, rows

if __name__ == '__main__':
    columns, rows = load_sample()
    print(json.dumps(rows, indent=2))
