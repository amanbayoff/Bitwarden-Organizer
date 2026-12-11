"""Smart rename suggestions.

Examples::

    google.com login   -> Google
    INSTAGRAM ACCOUNT  -> Instagram
    fb personal        -> Facebook Personal
    Microsoft acc 2    -> Microsoft Account 2

Suggestions are never applied automatically; they become review changes.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from app.core.domains import domain_label, extract_host
from app.i18n import tr
from app.models.vault import VaultItem

BRANDS: dict[str, str] = {
    "google": "Google",
    "gmail": "Gmail",
    "youtube": "YouTube",
    "yt": "YouTube",
    "facebook": "Facebook",
    "fb": "Facebook",
    "instagram": "Instagram",
    "insta": "Instagram",
    "twitter": "Twitter",
    "linkedin": "LinkedIn",
    "github": "GitHub",
    "gh": "GitHub",
    "gitlab": "GitLab",
    "bitbucket": "Bitbucket",
    "microsoft": "Microsoft",
    "outlook": "Outlook",
    "hotmail": "Hotmail",
    "live": "Microsoft",
    "office": "Office",
    "onedrive": "OneDrive",
    "amazon": "Amazon",
    "amzn": "Amazon",
    "aws": "AWS",
    "ebay": "eBay",
    "paypal": "PayPal",
    "netflix": "Netflix",
    "spotify": "Spotify",
    "apple": "Apple",
    "icloud": "iCloud",
    "dropbox": "Dropbox",
    "tiktok": "TikTok",
    "whatsapp": "WhatsApp",
    "telegram": "Telegram",
    "discord": "Discord",
    "slack": "Slack",
    "zoom": "Zoom",
    "reddit": "Reddit",
    "pinterest": "Pinterest",
    "snapchat": "Snapchat",
    "yahoo": "Yahoo",
    "proton": "Proton",
    "protonmail": "Proton Mail",
    "steam": "Steam",
    "steampowered": "Steam",
    "epicgames": "Epic Games",
    "playstation": "PlayStation",
    "xbox": "Xbox",
    "nintendo": "Nintendo",
    "adobe": "Adobe",
    "twitch": "Twitch",
    "coinbase": "Coinbase",
    "binance": "Binance",
    "revolut": "Revolut",
    "stripe": "Stripe",
    "notion": "Notion",
    "trello": "Trello",
    "atlassian": "Atlassian",
    "jira": "Jira",
    "airbnb": "Airbnb",
    "uber": "Uber",
    "stackoverflow": "Stack Overflow",
    "digitalocean": "DigitalOcean",
    "cloudflare": "Cloudflare",
    "docker": "Docker",
    "npmjs": "npm",
    "pypi": "PyPI",
    "bitwarden": "Bitwarden",
    "duolingo": "Duolingo",
    "coursera": "Coursera",
    "udemy": "Udemy",
    "kaspi": "Kaspi",
    "yandex": "Yandex",
    "vk": "VK",
    "wildberries": "Wildberries",
    "ozon": "Ozon",
    "aliexpress": "AliExpress",
    "skype": "Skype",
    "viber": "Viber",
    "signal": "Signal",
    "messenger": "Messenger",
    "wise": "Wise",
    "chase": "Chase",
    "etsy": "Etsy",
    "walmart": "Walmart",
    "ikea": "IKEA",
    "hulu": "Hulu",
    "disneyplus": "Disney+",
    "heroku": "Heroku",
    "vercel": "Vercel",
    "netlify": "Netlify",
    "figma": "Figma",
    "canva": "Canva",
    "openai": "OpenAI",
    "nordvpn": "NordVPN",
    "mega": "MEGA",
    "zoho": "Zoho",
    "salesforce": "Salesforce",
    "hubspot": "HubSpot",
    "asana": "Asana",
    "mailru": "Mail.ru",
    "booking": "Booking.com",
    "khanacademy": "Khan Academy",
}

ABBREVIATIONS: dict[str, str] = {
    "acc": "Account",
    "acct": "Account",
    "pers": "Personal",
    "biz": "Business",
    "wrk": "Work",
    "dev": "Dev",
    "admin": "Admin",
    "pwd": "Password",
    "pw": "Password",
}

FILLER = {
    "login",
    "log",
    "logon",
    "signin",
    "sign",
    "in",
    "account",
    "acc",
    "acct",
    "site",
    "website",
    "web",
    "www",
    "page",
    "password",
    "pw",
    "pwd",
    "credentials",
    "creds",
}

_SPLIT_RE = re.compile(r"[\s_|]+")
_DOMAIN_TOKEN_RE = re.compile(r"^(https?://)?([a-z0-9-]+\.)+[a-z]{2,}(/.*)?$", re.I)


@dataclass
class RenameSuggestion:
    item_key: str
    original: str
    suggested: str
    confidence: float
    reason: str


def _clean(tok: str) -> str:
    return tok.strip(" .,;:!?()[]{}\"'-")


def _case_word(tok: str) -> str:
    if not tok:
        return tok
    if "@" in tok or any(c.isdigit() for c in tok):
        return tok
    if tok.isupper() and len(tok) <= 4 and tok.isalpha():
        return tok  # acronym such as AWS, HSBC
    if not tok.islower() and not tok.isupper():
        return tok  # deliberate mixed case such as iCloud, GitHub
    return tok[0].upper() + tok[1:].lower()


def _brand_for_domain(domain: str) -> tuple[str, bool]:
    label = domain_label(domain)
    key = label.replace("-", "")
    if key in BRANDS:
        return BRANDS[key], True
    return (label[:1].upper() + label[1:]) if label else "", False


def suggest_name(name: str, website_domain: str = "") -> tuple[str, float, str]:
    """Return (suggested_name, confidence, reason) for a raw item name."""
    raw = (name or "").strip()
    tokens = [t if t in {"-", "–", "—", "/", "·"} else _clean(t) for t in _SPLIT_RE.split(raw)]
    tokens = [t for t in tokens if t]
    out: list[tuple[str, str]] = []  # (text, kind) kind in brand|filler|word
    known_brand = False
    domain_brand = False
    for tok in tokens:
        low = tok.lower()
        if tok in {"-", "–", "—", "/", "·"}:
            out.append((tok, "sep"))
            continue
        if _DOMAIN_TOKEN_RE.match(tok) and "@" not in tok:
            brand, known = _brand_for_domain(extract_host(tok))
            if brand:
                out.append((brand, "brand"))
                known_brand |= known
                domain_brand = True
                continue
        key = low.replace("-", "").replace(".", "")
        if key in BRANDS:
            out.append((BRANDS[key], "brand"))
            known_brand = True
        elif low in FILLER:
            out.append((tok, "filler"))
        else:
            out.append((tok, "word"))

    has_brand = any(k == "brand" for _, k in out)
    if not has_brand and website_domain and all(k in ("filler", "sep") for _, k in out):
        brand, known = _brand_for_domain(website_domain)
        if brand:
            out = [(brand, "brand")] + out
            has_brand, known_brand, domain_brand = True, known, True

    if not out:
        return raw, 0.0, "Nothing to suggest"

    words_present = any(k == "word" for _, k in out)
    result: list[str] = []
    seen_brands: set[str] = set()
    for text, kind in out:
        if kind == "brand":
            if text.lower() in seen_brands:
                continue
            seen_brands.add(text.lower())
            result.append(text)
        elif kind == "sep":
            result.append(text)
        elif kind == "filler":
            if has_brand and not words_present:
                continue  # "Instagram Account" -> "Instagram"
            low = text.lower()
            result.append(ABBREVIATIONS.get(low, _case_word(text)))
        else:
            low = text.lower()
            result.append(ABBREVIATIONS.get(low, _case_word(text)))

    while result and result[-1] in {"-", "–", "—", "/", "·"}:
        result.pop()
    while result and result[0] in {"-", "–", "—", "/", "·"}:
        result.pop(0)
    suggested = " ".join(result).strip() or raw
    if known_brand:
        conf, reason = 0.95, tr("Recognised brand name")
    elif domain_brand:
        conf, reason = 0.85, tr("Derived from website domain")
    else:
        conf, reason = 0.6, tr("Standardised capitalisation")
    return suggested, conf, reason


def suggest_renames(items: list[VaultItem]) -> list[RenameSuggestion]:
    out: list[RenameSuggestion] = []
    for it in items:
        suggested, conf, reason = suggest_name(it.name, it.primary_domain)
        if suggested and suggested != it.name and conf > 0:
            out.append(RenameSuggestion(it.key, it.name, suggested, conf, reason))
    return out
