"""SSRF-safe HTTP/HTTPS URL validation and bounded text fetching."""

from dataclasses import dataclass
import ipaddress
import socket
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup
import httpx

BLOCKED_HOSTNAMES = {
    "localhost",
    "localhost.localdomain",
    "metadata.google.internal",
    "metadata",
}
BLOCKED_SUFFIXES = (".localhost", ".local", ".internal", ".arpa")
MAX_REDIRECTS = 3
MAX_RESPONSE_BYTES = 512 * 1024  # 512 KB
REQUEST_TIMEOUT_SECONDS = 5.0


@dataclass(frozen=True)
class UrlFetchResult:
    """Outcome of SSRF-validated URL inspection."""

    requested_url: str
    final_url: str | None
    domain: str | None
    is_https: bool
    fetched: bool
    status_code: int | None
    page_title: str | None
    extracted_text: str
    blocked_reason: str | None = None


def _is_forbidden_ip(ip_obj: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    """Return True if IP is private, loopback, link-local (incl. 169.254.169.254), reserved, or multicast."""
    return (
        ip_obj.is_private
        or ip_obj.is_loopback
        or ip_obj.is_link_local
        or ip_obj.is_multicast
        or ip_obj.is_reserved
        or ip_obj.is_unspecified
    )


def validate_public_http_url(raw_url: str) -> tuple[str, str]:
    """Validate URL scheme, hostname, and DNS resolution against SSRF targets.

    Returns (normalized_url, lowercase_domain) or raises ValueError with a safe reason.
    """
    trimmed = raw_url.strip()
    parsed = urlparse(trimmed)
    scheme = parsed.scheme.lower()
    if scheme not in ("http", "https"):
        raise ValueError("Only http:// and https:// URLs are permitted.")

    hostname = (parsed.hostname or "").strip().lower().rstrip(".")
    if not hostname:
        raise ValueError("URL must include a valid hostname.")

    if hostname in BLOCKED_HOSTNAMES or any(hostname.endswith(sfx) for sfx in BLOCKED_SUFFIXES):
        raise ValueError(f"Blocked internal or reserved hostname '{hostname}'.")

    # Reject raw IP literals in forbidden ranges immediately
    try:
        ip_literal = ipaddress.ip_address(hostname)
    except ValueError:
        ip_literal = None

    if ip_literal is not None:
        if _is_forbidden_ip(ip_literal):
            raise ValueError("Blocked non-public IP address.")
        return trimmed, hostname

    # Resolve DNS and verify every returned address is public
    port = parsed.port or (443 if scheme == "https" else 80)
    try:
        addr_info = socket.getaddrinfo(hostname, port, type=socket.SOCK_STREAM)
    except socket.gaierror as exc:
        raise ValueError(f"DNS resolution failed for '{hostname}'.") from exc

    if not addr_info:
        raise ValueError(f"No DNS records found for '{hostname}'.")

    for entry in addr_info:
        sockaddr = entry[4]
        ip_str = sockaddr[0].split("%", 1)[0]
        ip_obj = ipaddress.ip_address(ip_str)
        if _is_forbidden_ip(ip_obj):
            raise ValueError(
                f"Hostname '{hostname}' resolves to a private, loopback, or metadata IP address."
            )

    return trimmed, hostname


async def safe_fetch_url_text(raw_url: str) -> UrlFetchResult:
    """Validate and fetch visible text from a public URL without following unsafe redirects."""
    try:
        current_url, domain = validate_public_http_url(raw_url)
    except ValueError as exc:
        parsed = urlparse(raw_url.strip())
        return UrlFetchResult(
            requested_url=raw_url,
            final_url=None,
            domain=(parsed.hostname or "").lower() or None,
            is_https=parsed.scheme.lower() == "https",
            fetched=False,
            status_code=None,
            page_title=None,
            extracted_text="",
            blocked_reason=str(exc),
        )

    headers = {"User-Agent": "TrustLoop-SecurityScanner/1.0 (+https://trustloop.local)"}
    try:
        async with httpx.AsyncClient(
            timeout=REQUEST_TIMEOUT_SECONDS,
            follow_redirects=False,
        ) as client:
            hops = 0
            response = None
            while hops <= MAX_REDIRECTS:
                # Revalidate target before every request hop
                current_url, domain = validate_public_http_url(current_url)
                response = await client.get(current_url, headers=headers)
                if response.status_code in (301, 302, 303, 307, 308):
                    location = response.headers.get("location")
                    if not location:
                        break
                    current_url = urljoin(current_url, location)
                    hops += 1
                    continue
                break
            else:
                return UrlFetchResult(
                    requested_url=raw_url,
                    final_url=current_url,
                    domain=domain,
                    is_https=current_url.lower().startswith("https://"),
                    fetched=False,
                    status_code=None,
                    page_title=None,
                    extracted_text="",
                    blocked_reason="Too many redirects.",
                )
    except ValueError as exc:
        return UrlFetchResult(
            requested_url=raw_url,
            final_url=current_url,
            domain=domain,
            is_https=current_url.lower().startswith("https://"),
            fetched=False,
            status_code=None,
            page_title=None,
            extracted_text="",
            blocked_reason=f"Unsafe redirect blocked: {exc}",
        )
    except Exception as exc:
        return UrlFetchResult(
            requested_url=raw_url,
            final_url=current_url,
            domain=domain,
            is_https=current_url.lower().startswith("https://"),
            fetched=False,
            status_code=None,
            page_title=None,
            extracted_text="",
            blocked_reason=f"URL unreachable ({exc.__class__.__name__}).",
        )

    if response is None:
        return UrlFetchResult(
            requested_url=raw_url,
            final_url=current_url,
            domain=domain,
            is_https=current_url.lower().startswith("https://"),
            fetched=False,
            status_code=None,
            page_title=None,
            extracted_text="",
            blocked_reason="No HTTP response received.",
        )

    raw_body = response.content[:MAX_RESPONSE_BYTES]
    content_type = response.headers.get("content-type", "").lower()
    if "html" in content_type or b"<html" in raw_body[:500].lower():
        soup = BeautifulSoup(raw_body.decode("utf-8", errors="replace"), "html.parser")
        for tag in soup(["script", "style", "noscript"]):
            tag.decompose()
        title = soup.title.string.strip() if soup.title and soup.title.string else None
        text = " ".join(soup.get_text(separator=" ").split())[:12_000]
    elif "text/plain" in content_type:
        title = None
        text = raw_body.decode("utf-8", errors="replace")[:12_000]
    else:
        title = None
        text = ""

    return UrlFetchResult(
        requested_url=raw_url,
        final_url=current_url,
        domain=domain,
        is_https=current_url.lower().startswith("https://"),
        fetched=200 <= response.status_code < 400,
        status_code=response.status_code,
        page_title=title,
        extracted_text=text,
        blocked_reason=None if response.status_code < 400 else f"HTTP {response.status_code}",
    )
