"""tools/next_id.py (W1.1, W1.156): an item ID used in a commit subject is taken, even if the plan never named it."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import next_id  # noqa: E402


def test_an_id_used_only_in_a_commit_subject_is_taken(monkeypatch):
    monkeypatch.setattr(next_id, "_subjects", lambda: "W1.900: a commit the plan never named\nMerge pull request\n")
    assert next_id.next_w("1") == "W1.901"


def test_an_id_that_only_the_epics_name_is_taken(monkeypatch, tmp_path):
    (tmp_path / "requirements").mkdir()
    (tmp_path / "requirements" / "epics.md").write_text("| W1.950 | a ticket |\n")
    (tmp_path / "requirements" / "workplan.md").write_text("| W1.940 | an old row |\n")
    monkeypatch.setattr(next_id, "ROOT", tmp_path)
    monkeypatch.setattr(next_id, "_subjects", lambda: "")
    assert next_id.next_w("1") == "W1.951"
