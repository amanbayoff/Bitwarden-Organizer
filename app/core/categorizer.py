"""Rule-based smart categorisation.

Signals used (in order of strength): website domain, item name, folder name,
username e-mail domain. Password values, TOTP secrets, notes and custom field
values are never inspected.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from app.core.domains import registrable_domain
from app.i18n import tr
from app.models.vault import ItemType, VaultItem

OTHER = "Other"


@dataclass
class Category:
    name: str
    domains: list[str] = field(default_factory=list)
    keywords: list[str] = field(default_factory=list)
    color: str = "#9299A3"
    builtin: bool = True

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "domains": list(self.domains),
            "keywords": list(self.keywords),
            "color": self.color,
            "builtin": self.builtin,
        }

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> Category:
        return cls(
            name=str(d.get("name", "")).strip() or "Unnamed",
            domains=[str(x).strip().lower() for x in d.get("domains", []) if str(x).strip()],
            keywords=[str(x).strip().lower() for x in d.get("keywords", []) if str(x).strip()],
            color=str(d.get("color", "#9299A3")),
            builtin=bool(d.get("builtin", False)),
        )


@dataclass
class CategoryResult:
    category: str
    confidence: float  # 0.0 - 1.0
    reason: str

    @property
    def is_uncategorized(self) -> bool:
        return self.confidence <= 0.0


def default_categories() -> list[Category]:
    c = Category
    return [
        c(
            "Social Media",
            [
                "facebook.com",
                "instagram.com",
                "twitter.com",
                "x.com",
                "tiktok.com",
                "linkedin.com",
                "reddit.com",
                "pinterest.com",
                "snapchat.com",
                "tumblr.com",
                "vk.com",
                "threads.net",
                "mastodon.social",
                "quora.com",
            ],
            [
                "facebook",
                "instagram",
                "twitter",
                "tiktok",
                "linkedin",
                "reddit",
                "pinterest",
                "snapchat",
                "social",
                "fb",
                "insta",
            ],
            "#4F8CFF",
        ),
        c(
            "Email",
            [
                "gmail.com",
                "outlook.com",
                "hotmail.com",
                "live.com",
                "yahoo.com",
                "proton.me",
                "protonmail.com",
                "mail.ru",
                "yandex.ru",
                "icloud.com",
                "zoho.com",
                "fastmail.com",
                "tutanota.com",
                "aol.com",
                "gmx.com",
                "mail.google.com",
                "mail.yahoo.com",
                "outlook.live.com",
            ],
            ["email", "e-mail", "mail", "gmail", "outlook", "inbox", "webmail"],
            "#E45D5D",
        ),
        c(
            "Finance",
            [
                "paypal.com",
                "chase.com",
                "bankofamerica.com",
                "wellsfargo.com",
                "revolut.com",
                "wise.com",
                "stripe.com",
                "coinbase.com",
                "binance.com",
                "kraken.com",
                "americanexpress.com",
                "capitalone.com",
                "citi.com",
                "kaspi.kz",
                "robinhood.com",
                "fidelity.com",
                "schwab.com",
                "venmo.com",
            ],
            [
                "bank",
                "banking",
                "finance",
                "credit",
                "card",
                "invest",
                "broker",
                "crypto",
                "wallet",
                "tax",
                "loan",
                "insurance",
                "paypal",
                "pay",
            ],
            "#48C78E",
        ),
        c(
            "Shopping",
            [
                "amazon.com",
                "ebay.com",
                "aliexpress.com",
                "etsy.com",
                "walmart.com",
                "target.com",
                "bestbuy.com",
                "ikea.com",
                "wildberries.ru",
                "ozon.ru",
                "temu.com",
                "shein.com",
                "zalando.com",
                "costco.com",
            ],
            ["shop", "store", "market", "amazon", "ebay", "order", "buy"],
            "#F5B942",
        ),
        c(
            "Work & Business",
            [
                "slack.com",
                "atlassian.com",
                "atlassian.net",
                "salesforce.com",
                "notion.so",
                "asana.com",
                "trello.com",
                "monday.com",
                "hubspot.com",
                "zoom.us",
                "workday.com",
                "bamboohr.com",
            ],
            ["work", "business", "company", "corp", "office", "hr", "payroll", "crm", "jira"],
            "#FF914D",
        ),
        c(
            "Cloud Storage",
            [
                "dropbox.com",
                "box.com",
                "onedrive.com",
                "drive.google.com",
                "mega.nz",
                "pcloud.com",
                "sync.com",
                "backblaze.com",
                "idrive.com",
            ],
            ["cloud", "drive", "storage", "backup", "dropbox", "onedrive", "nas"],
            "#3FC1C9",
        ),
        c(
            "Software & Services",
            [
                "microsoft.com",
                "apple.com",
                "adobe.com",
                "google.com",
                "autodesk.com",
                "jetbrains.com",
                "mozilla.org",
                "office.com",
                "1password.com",
                "bitwarden.com",
                "nordvpn.com",
                "expressvpn.com",
                "canva.com",
                "login.live.com",
                "account.microsoft.com",
                "login.microsoftonline.com",
            ],
            [
                "software",
                "license",
                "subscription",
                "vpn",
                "microsoft",
                "adobe",
                "apple",
                "windows",
                "icloud",
            ],
            "#9B7BFF",
        ),
        c(
            "Entertainment",
            [
                "netflix.com",
                "spotify.com",
                "youtube.com",
                "twitch.tv",
                "hulu.com",
                "disneyplus.com",
                "steampowered.com",
                "epicgames.com",
                "playstation.com",
                "xbox.com",
                "nintendo.com",
                "primevideo.com",
                "hbomax.com",
                "max.com",
                "soundcloud.com",
                "deezer.com",
            ],
            ["netflix", "spotify", "music", "video", "movie", "game", "gaming", "steam", "stream", "tv"],
            "#E86FB8",
        ),
        c(
            "Education",
            [
                "coursera.org",
                "udemy.com",
                "edx.org",
                "khanacademy.org",
                "duolingo.com",
                "brilliant.org",
                "codecademy.com",
                "skillshare.com",
                "quizlet.com",
                "chegg.com",
                "bilimclass.kz",
            ],
            [
                "school",
                "university",
                "college",
                "course",
                "learn",
                "edu",
                "study",
                "student",
                "academy",
                "class",
            ],
            "#6FCF97",
        ),
        c(
            "Communication",
            [
                "whatsapp.com",
                "telegram.org",
                "discord.com",
                "skype.com",
                "signal.org",
                "viber.com",
                "messenger.com",
                "teams.microsoft.com",
                "wechat.com",
                "line.me",
            ],
            [
                "chat",
                "messenger",
                "whatsapp",
                "telegram",
                "discord",
                "skype",
                "signal",
                "phone",
                "sms",
                "voip",
            ],
            "#56CCF2",
        ),
        c(
            "Developer Tools",
            [
                "github.com",
                "gitlab.com",
                "bitbucket.org",
                "stackoverflow.com",
                "npmjs.com",
                "pypi.org",
                "docker.com",
                "aws.amazon.com",
                "heroku.com",
                "vercel.com",
                "netlify.com",
                "digitalocean.com",
                "cloudflare.com",
                "azure.com",
                "jetbrains.space",
                "sentry.io",
                "postman.com",
                "railway.app",
                "render.com",
            ],
            [
                "github",
                "gitlab",
                "git",
                "dev",
                "api",
                "ssh",
                "server",
                "docker",
                "aws",
                "azure",
                "database",
                "db",
                "admin",
                "console",
                "hosting",
                "deploy",
            ],
            "#F2994A",
        ),
        c(
            "Government",
            [
                "gov.uk",
                "irs.gov",
                "usa.gov",
                "ssa.gov",
                "egov.kz",
                "my.gov.uz",
                "gosuslugi.ru",
                "service.gov.uk",
                "gov.kz",
                "gov.uz",
            ],
            [
                "government",
                "gov",
                "tax office",
                "passport",
                "visa",
                "embassy",
                "ministry",
                "municipal",
                "egov",
                "social security",
            ],
            "#BDBDBD",
        ),
        c(OTHER, [], [], "#7A818C"),
    ]


_WORD_RE = re.compile(r"[a-z0-9]+")


def _tokens(text: str) -> set[str]:
    return set(_WORD_RE.findall((text or "").lower()))


def _contains_keyword(text: str, tokens: set[str], keyword: str) -> bool:
    if " " in keyword or "-" in keyword:
        return keyword in (text or "").lower()
    return keyword in tokens


class Categorizer:
    """Assigns a category with a confidence score to vault items."""

    def __init__(self, categories: list[Category] | None = None) -> None:
        self.categories = categories if categories is not None else default_categories()
        if not any(c.name == OTHER for c in self.categories):
            self.categories.append(Category(OTHER))

    @property
    def names(self) -> list[str]:
        return [c.name for c in self.categories]

    def color_of(self, name: str) -> str:
        for c in self.categories:
            if c.name == name:
                return c.color
        return "#7A818C"

    def categorize(self, item: VaultItem) -> CategoryResult:
        best = CategoryResult(OTHER, 0.0, "No matching rule")
        hosts = item.hosts
        name_tokens = _tokens(item.name)
        folder_tokens = _tokens(item.folder_name)
        email_domain = ""
        if "@" in item.username:
            email_domain = registrable_domain(item.username.rsplit("@", 1)[1].lower())

        for cat in self.categories:
            if cat.name == OTHER:
                continue
            score, reason = 0.0, ""
            for d in cat.domains:
                # More specific rules (drive.google.com) beat broad ones (google.com).
                specific = registrable_domain(d) != d
                for h in hosts:
                    if h == d or h.endswith("." + d):
                        s = 0.97 if specific else 0.95
                        if s > score:
                            score, reason = s, tr("Website matches {d}").format(d=d)
            if score < 0.75:
                for kw in cat.keywords:
                    if _contains_keyword(item.name, name_tokens, kw):
                        score, reason = max((score, reason), (0.75, tr("Name contains '{kw}'").format(kw=kw)))
                        break
            if score < 0.6 and item.folder_name:
                for kw in cat.keywords + [cat.name.lower()]:
                    if _contains_keyword(item.folder_name, folder_tokens, kw):
                        score, reason = 0.6, tr("Folder '{f}' suggests it").format(f=item.folder_name)
                        break
            if score < 0.45 and email_domain:
                for d in cat.domains:
                    if registrable_domain(d) == email_domain and cat.name == "Email":
                        score, reason = 0.45, tr("Username e-mail domain")
                        break
            if score > best.confidence:
                best = CategoryResult(cat.name, round(score, 2), reason)

        if item.type is ItemType.CARD and best.confidence < 0.95:
            # Payment cards are finance items; card brand names (e.g. "Visa") must not
            # be mistaken for keywords of other categories.
            return CategoryResult("Finance", 0.8, tr("Payment card item"))
        return best

    def categorize_all(self, items: list[VaultItem]) -> dict[str, CategoryResult]:
        return {it.key: self.categorize(it) for it in items}
