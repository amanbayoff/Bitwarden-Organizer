"""Offline URI / domain helpers (no network, no external suffix lists)."""

from __future__ import annotations

import re
from urllib.parse import urlsplit

# Common multi-label public suffixes. Good enough for grouping and naming;
# this module never performs network lookups.
_MULTI_SUFFIXES = {
    "co.uk",
    "org.uk",
    "ac.uk",
    "gov.uk",
    "me.uk",
    "ltd.uk",
    "plc.uk",
    "com.au",
    "net.au",
    "org.au",
    "edu.au",
    "gov.au",
    "co.nz",
    "org.nz",
    "govt.nz",
    "co.jp",
    "ne.jp",
    "or.jp",
    "ac.jp",
    "go.jp",
    "co.kr",
    "or.kr",
    "go.kr",
    "com.br",
    "net.br",
    "gov.br",
    "org.br",
    "com.cn",
    "net.cn",
    "org.cn",
    "gov.cn",
    "com.tr",
    "gov.tr",
    "edu.tr",
    "com.mx",
    "gob.mx",
    "com.ar",
    "gob.ar",
    "co.in",
    "gov.in",
    "net.in",
    "org.in",
    "co.za",
    "gov.za",
    "org.za",
    "com.sg",
    "gov.sg",
    "com.hk",
    "gov.hk",
    "com.tw",
    "gov.tw",
    "co.il",
    "gov.il",
    "com.ua",
    "gov.ua",
    "com.ru",
    "gov.ru",
    "gov.kz",
    "com.kz",
    "gov.uz",
    "co.uz",
    "com.uz",
    "github.io",
    "gitlab.io",
    "herokuapp.com",
    "azurewebsites.net",
    "blogspot.com",
    "cloudfront.net",
    "appspot.com",
    "pages.dev",
    "vercel.app",
    "netlify.app",
}

_ANDROID_RE = re.compile(r"^androidapp://(?P<pkg>[\w.]+)", re.IGNORECASE)
_IP_RE = re.compile(r"^\d{1,3}(\.\d{1,3}){3}$")


def extract_host(uri: str | None) -> str:
    """Return the lower-case host of a URI-ish string ('' if none)."""
    if not uri or not isinstance(uri, str):
        return ""
    text = uri.strip()
    if not text:
        return ""
    m = _ANDROID_RE.match(text)
    if m:
        # androidapp://com.instagram.android -> instagram.com
        parts = m.group("pkg").lower().split(".")
        if len(parts) >= 2:
            return f"{parts[1]}.{parts[0]}"
        return parts[0]
    if "://" not in text:
        text = "http://" + text
    try:
        host = urlsplit(text).hostname or ""
    except ValueError:
        return ""
    host = host.strip(".").lower()
    if host.startswith("www."):
        host = host[4:]
    return host


def registrable_domain(host: str) -> str:
    """Approximate eTLD+1 of a host (e.g. accounts.google.co.uk -> google.co.uk)."""
    host = (host or "").strip(".").lower()
    if not host or _IP_RE.match(host) or "." not in host:
        return host
    labels = host.split(".")
    if len(labels) >= 3 and ".".join(labels[-2:]) in _MULTI_SUFFIXES:
        return ".".join(labels[-3:])
    return ".".join(labels[-2:])


def domain_label(domain: str) -> str:
    """Return the brand-ish label of a domain: 'google.co.uk' -> 'google'."""
    domain = registrable_domain(domain)
    if not domain:
        return ""
    labels = domain.split(".")
    if len(labels) >= 3 and ".".join(labels[-2:]) in _MULTI_SUFFIXES:
        return labels[-3]
    return labels[0]


def normalize_uri(uri: str | None) -> str:
    """Normalise a URI for equality checks: host + path without trailing slash."""
    if not uri or not isinstance(uri, str):
        return ""
    text = uri.strip()
    if "://" not in text:
        text = "http://" + text
    try:
        parts = urlsplit(text)
        host = (parts.hostname or "").lower()
    except ValueError:
        return text.lower()
    if host.startswith("www."):
        host = host[4:]
    path = (parts.path or "").rstrip("/").lower()
    return host + path
