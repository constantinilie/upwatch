"""Does the actual network request for one check. No database access, no business rules."""
import ssl
import time
import urllib.error
import urllib.request
from dataclasses import dataclass

import certifi

USER_AGENT = "UpWatch/1.0 (+uptime monitor)"
MAX_BODY_BYTES = 1_000_000  # a keyword is searched only in the first MB of the page
# Mozilla's root certificates (certifi), like a browser. The OS store is not enough: Windows downloads
# missing roots only when a browser asks, so Python alone reported valid HTTPS sites as down.
SSL_CONTEXT = ssl.create_default_context(cafile=certifi.where())


@dataclass
class CheckOutcome:
    is_up: bool
    status_code: int | None = None
    response_time_ms: int | None = None
    error_message: str = ""


class HttpChecker:
    """HTTP / Keyword / SSL check with the standard library.

    SSL: urllib verifies the certificate on every HTTPS request, so an expired or invalid
    certificate fails the request and the monitor is reported down.
    """

    def check(self, monitor):
        headers = {"User-Agent": USER_AGENT, **(monitor.request_headers or {})}
        request = urllib.request.Request(monitor.url, method=monitor.http_method, headers=headers)
        started = time.monotonic()
        try:
            with urllib.request.urlopen(request, timeout=monitor.timeout_sec, context=SSL_CONTEXT) as response:
                status_code = response.status
                body = response.read(MAX_BODY_BYTES) if monitor.monitor_type == "keyword" else b""
        except urllib.error.HTTPError as error:  # 4xx / 5xx: the server answered, so we know the code
            status_code, body = error.code, b""
        except Exception as error:  # any failure (network, bad header, malformed reply) means down, never a crash
            reason = getattr(error, "reason", error)
            return CheckOutcome(is_up=False, error_message=str(reason)[:500] or "Conexiune eșuată")
        elapsed_ms = int((time.monotonic() - started) * 1000)

        if status_code != monitor.expected_status_code:
            return CheckOutcome(False, status_code, elapsed_ms, f"HTTP {status_code} (așteptat {monitor.expected_status_code})")
        if monitor.monitor_type == "keyword" and monitor.keyword not in body.decode("utf-8", errors="ignore"):
            return CheckOutcome(False, status_code, elapsed_ms, f"Keyword negăsit: „{monitor.keyword}”")
        return CheckOutcome(True, status_code, elapsed_ms)
