import pytest

from app.core.categorizer import OTHER, Categorizer, Category, default_categories
from app.core.domains import domain_label, extract_host, normalize_uri, registrable_domain
from app.core.importer import parse_document
from app.models.vault import ItemType


def _item(name="", uri=None, user="", folder=None, type_=1):
    doc = {
        "folders": [{"id": "f", "name": folder}] if folder else [],
        "items": [
            {
                "type": type_,
                "name": name,
                "folderId": "f" if folder else None,
                "login": {
                    "username": user,
                    "password": "synthetic-SECRETgithub.com",
                    "uris": [{"uri": uri}] if uri else [],
                },
            }
        ],
    }
    return parse_document(doc).items[0]


def test_default_categories_complete():
    names = [c.name for c in default_categories()]
    assert names == [
        "Social Media",
        "Email",
        "Finance",
        "Shopping",
        "Work & Business",
        "Cloud Storage",
        "Software & Services",
        "Entertainment",
        "Education",
        "Communication",
        "Developer Tools",
        "Government",
        "Other",
    ]


@pytest.mark.parametrize(
    "uri,cat",
    [
        ("https://www.facebook.com", "Social Media"),
        ("https://mail.google.com", "Email"),
        ("https://www.paypal.com/signin", "Finance"),
        ("https://amazon.com", "Shopping"),
        ("https://acme.slack.com", "Work & Business"),
        ("https://www.dropbox.com", "Cloud Storage"),
        ("https://drive.google.com", "Cloud Storage"),
        ("https://accounts.google.com", "Software & Services"),
        ("https://netflix.com", "Entertainment"),
        ("https://coursera.org", "Education"),
        ("https://discord.com", "Communication"),
        ("https://github.com", "Developer Tools"),
        ("https://aws.amazon.com", "Developer Tools"),
        ("https://www.gov.uk/x", "Government"),
    ],
)
def test_domain_rules(uri, cat):
    r = Categorizer().categorize(_item("x", uri))
    assert r.category == cat
    assert r.confidence >= 0.95


def test_name_keyword():
    r = Categorizer().categorize(_item("My Bank login"))
    assert r.category == "Finance" and r.confidence == 0.75


def test_folder_signal():
    r = Categorizer().categorize(_item("zzz", folder="Gaming"))
    assert r.category == "Entertainment" and r.confidence == 0.6


def test_email_username_signal():
    r = Categorizer().categorize(_item("zzz", user="someone@gmail.com"))
    assert r.category == "Email" and r.confidence == 0.45


def test_card_defaults_to_finance():
    doc = {"items": [{"type": 3, "name": "Visa"}]}
    r = Categorizer().categorize(parse_document(doc).items[0])
    assert r.category == "Finance"


def test_uncategorized():
    r = Categorizer().categorize(_item("qwerty"))
    assert r.category == OTHER and r.is_uncategorized


def test_password_never_used():
    # The password contains "github.com" and "bank" text; it must not influence results.
    r = Categorizer().categorize(_item("qwerty"))
    assert r.is_uncategorized


def test_custom_category_rules():
    cats = default_categories()
    cats.insert(0, Category("Homelab", ["home.example.net"], ["router", "nas"], builtin=False))
    c = Categorizer(cats)
    assert c.categorize(_item("x", "https://home.example.net")).category == "Homelab"
    assert c.categorize(_item("my router")).category == "Homelab"


def test_other_always_present():
    c = Categorizer([Category("Only")])
    assert OTHER in c.names
    assert c.color_of("missing") == "#7A818C"


def test_category_roundtrip():
    c = Category("A", ["x.com"], ["k"], "#fff", False)
    assert Category.from_dict(c.to_dict()) == c


def test_domain_helpers():
    assert extract_host("https://WWW.Example.co.uk:8443/a") == "example.co.uk"
    assert extract_host("example.com/path") == "example.com"
    assert extract_host("androidapp://com.instagram.android") == "instagram.com"
    assert extract_host("") == ""
    assert extract_host(None) == ""
    assert extract_host("http://[bad") == ""
    assert registrable_domain("a.b.google.co.uk") == "google.co.uk"
    assert registrable_domain("192.168.1.1") == "192.168.1.1"
    assert registrable_domain("localhost") == "localhost"
    assert domain_label("accounts.google.com") == "google"
    assert domain_label("bbc.co.uk") == "bbc"
    assert normalize_uri("https://www.Netflix.com/") == "netflix.com"
    assert normalize_uri("") == ""


def test_categorize_all(vault):
    res = Categorizer().categorize_all(vault.items)
    assert len(res) == len(vault.items)
    assert ItemType.LOGIN in {i.type for i in vault.items}
