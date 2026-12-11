from app.core.duplicate_detector import DuplicateDetector, DuplicateKind
from app.core.importer import parse_document


def _v(items):
    return parse_document({"items": items})


def _login(name, user="", uri=None, id_=None, pw="synthetic-a", type_=1):
    d = {
        "type": type_,
        "name": name,
        "login": {"username": user, "password": pw, "uris": [{"uri": uri}] if uri else []},
    }
    if id_:
        d["id"] = id_
    return d


def test_exact_duplicate():
    v = _v(
        [
            _login("Netflix", "a@example.com", "https://netflix.com", "1"),
            _login("netflix", "A@example.com", "https://www.netflix.com/", "2"),
        ]
    )
    groups = DuplicateDetector().detect(v.items)
    assert len(groups) == 1
    assert groups[0].kind is DuplicateKind.EXACT and groups[0].confidence == 1.0


def test_likely_duplicate_same_user_domain():
    v = _v(
        [
            _login("Google", "a@example.com", "https://accounts.google.com", "1"),
            _login("Gmail", "a@example.com", "https://mail.google.com", "2"),
        ]
    )
    g = DuplicateDetector().detect(v.items)
    assert g[0].kind is DuplicateKind.LIKELY and "google.com" in g[0].reason


def test_similar_names():
    v = _v([_login("Company Portal", id_="1"), _login("Company Portall", id_="2")])
    g = DuplicateDetector().detect(v.items)
    assert g and g[0].kind is DuplicateKind.SIMILAR


def test_different_users_not_duplicates():
    v = _v(
        [
            _login("GitHub", "a@example.com", "https://github.com", "1"),
            _login("GitHub", "b@example.com", "https://github.com", "2"),
        ]
    )
    assert DuplicateDetector().detect(v.items) == []


def test_different_types_not_similar():
    v = _v([_login("Wallet", id_="1"), {"id": "2", "type": 2, "name": "Wallet"}])
    assert DuplicateDetector().detect(v.items) == []


def test_passwords_ignored():
    # identical passwords but otherwise unrelated -> no duplicate
    v = _v(
        [
            _login("Alpha", "x@example.com", "https://a.example", "1", pw="synthetic-same"),
            _login("Zulu", "y@example.com", "https://z.example", "2", pw="synthetic-same"),
        ]
    )
    assert DuplicateDetector().detect(v.items) == []


def test_same_id_detected():
    v = _v([_login("A", id_="same"), _login("Totally different", id_="same")])
    g = DuplicateDetector().detect(v.items)
    assert g[0].kind is DuplicateKind.EXACT and g[0].reason == "Same item id"


def test_groups_merge_and_sort(vault):
    groups = DuplicateDetector().detect(vault.items)
    assert groups[0].kind is DuplicateKind.EXACT
    assert [g.group_id for g in groups] == list(range(1, len(groups) + 1))
    names = {vault.item_by_key(k).name for g in groups for k in g.item_keys}
    assert {"Netflix", "fb personal", "Facebook personal"} <= names


def test_deleted_items_ignored():
    a = _login("X", "a@example.com", "https://x.example", "1")
    b = _login("X", "a@example.com", "https://x.example", "2")
    b["deletedDate"] = "2025-01-01"
    assert DuplicateDetector().detect(_v([a, b]).items) == []


def test_empty_items_not_exact():
    v = _v([{"id": "1", "type": 2}, {"id": "2", "type": 2}])
    assert DuplicateDetector().detect(v.items) == []
