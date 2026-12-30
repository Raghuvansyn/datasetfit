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
