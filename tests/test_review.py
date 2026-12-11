import pytest

from app.core.renamer import suggest_name, suggest_renames
from app.core.review_manager import ChangeAction, ChangeStatus, ReviewError, ReviewManager


@pytest.mark.parametrize(
    "name,expected",
    [
        ("google.com login", "Google"),
        ("INSTAGRAM ACCOUNT", "Instagram"),
        ("fb personal", "Facebook Personal"),
        ("Microsoft acc 2", "Microsoft Account 2"),
        ("github work", "GitHub Work"),
        ("aws console", "AWS Console"),
        ("Slack - Acme", "Slack - Acme"),
        ("https://accounts.google.com", "Google"),
        ("my bank", "My Bank"),
        ("iCloud", "iCloud"),
    ],
)
def test_rename_examples(name, expected):
    assert suggest_name(name)[0] == expected


def test_rename_from_domain_when_name_is_filler():
    assert suggest_name("Login", "netflix.com")[0] == "Netflix"
    assert suggest_name("", "unknownbrand.io")[0] == "Unknownbrand"


def test_rename_confidence_levels():
    assert suggest_name("fb personal")[1] == 0.95
    assert suggest_name("my bank")[1] == 0.6
    assert suggest_name("", "")[1] == 0.0


def test_suggest_renames_skips_unchanged(vault):
    sug = suggest_renames(vault.items)
    assert all(s.suggested != s.original for s in sug)
    assert any(s.original == "fb personal" and s.suggested == "Facebook Personal" for s in sug)


# ---------------------------------------------------------------- review
def _rm():
    rm = ReviewManager()
    a = rm.propose("k1", "fb", ChangeAction.RENAME, "fb", "Facebook")
    b = rm.propose("k2", "x", ChangeAction.MOVE_FOLDER, "", "Work")
    c = rm.propose("k3", "y", ChangeAction.DELETE, "y", "Delete")
    return rm, a, b, c


def test_propose_defaults_pending():
    rm, a, b, c = _rm()
    assert rm.pending_count() == 3
    assert all(ch.status is ChangeStatus.PENDING for ch in rm.changes)


def test_approve_reject():
    rm, a, b, c = _rm()
    assert rm.approve([a.change_id, b.change_id]) == 2
    assert rm.reject([c.change_id]) == 1
    assert [x.change_id for x in rm.approved()] == [a.change_id, b.change_id]
    assert rm.approve([a.change_id]) == 0  # no-op


def test_approve_all_pending():
    rm, *_ = _rm()
    assert rm.approve_all_pending() == 3
    assert rm.pending_count() == 0


def test_edit_resets_to_pending():
    rm, a, *_ = _rm()
    rm.approve([a.change_id])
    rm.edit(a.change_id, "Facebook Personal")
    assert a.proposed == "Facebook Personal" and a.status is ChangeStatus.PENDING


def test_edit_validation():
    rm, a, b, c = _rm()
    with pytest.raises(ReviewError):
        rm.edit(c.change_id, "x")
    with pytest.raises(ReviewError):
        rm.edit(a.change_id, "  ")
    with pytest.raises(ReviewError):
        rm.edit(a.change_id, "fb")
    with pytest.raises(ReviewError):
        rm.get(999)


def test_propose_validation():
    rm = ReviewManager()
    with pytest.raises(ReviewError):
        rm.propose("k", "n", ChangeAction.RENAME, "same", "same")
    with pytest.raises(ReviewError):
        rm.propose("k", "n", ChangeAction.RENAME, "a", " ")


def test_propose_replaces_existing_same_action():
    rm, a, *_ = _rm()
    rm.approve([a.change_id])
    again = rm.propose("k1", "fb", ChangeAction.RENAME, "fb", "FB")
    assert again.change_id == a.change_id
    assert again.status is ChangeStatus.PENDING and again.proposed == "FB"
    assert len(rm.changes) == 3


def test_undo_sequence():
    rm, a, b, c = _rm()
    rm.approve([a.change_id])
    rm.edit(b.change_id, "Personal")
    rm.remove([c.change_id])
    assert len(rm.changes) == 2
    assert rm.undo()  # remove
    assert len(rm.changes) == 3
    assert rm.undo()  # edit
    assert rm.get(b.change_id).proposed == "Work"
    assert rm.undo()  # approve
    assert rm.get(a.change_id).status is ChangeStatus.PENDING
    assert rm.undo() and rm.undo() and rm.undo()  # three proposals
    assert rm.changes == []
    assert not rm.undo()
    assert not rm.can_undo


def test_keys_with_pending_and_clear():
    rm, a, b, c = _rm()
    rm.reject([c.change_id])
    assert rm.keys_with_pending() == {"k1", "k2"}
    rm.clear()
    assert rm.changes == [] and not rm.can_undo


def test_find_and_by_status():
    rm, a, b, c = _rm()
    assert rm.find("k2", ChangeAction.MOVE_FOLDER) is b
    assert rm.find("k2", ChangeAction.RENAME) is None
    assert rm.by_status(ChangeStatus.REJECTED) == []
    assert rm.reset_to_pending([a.change_id]) == 0
