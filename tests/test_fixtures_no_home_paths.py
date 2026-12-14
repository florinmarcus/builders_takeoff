"""Rule 6 (no personal data): no fixture holds a drive or home path, which names the person whose machine recorded it
(P162). Recorded fixtures write job folders as a placeholder, e.g. `T-L3/job`."""
import re
from pathlib import Path

FIXTURES = Path(__file__).parent / "fixtures"
TEXT = {".json", ".md", ".csv", ".txt", ".sha256", ".yaml", ".yml", ".py"}
# A Windows user folder (C:\Users\x, also JSON-escaped), a macOS /Users/x, a Linux /home/x. Placeholder names pass.
HOME = re.compile(r"[A-Za-z]:(?:\\\\|\\|/)Users(?:\\\\|\\|/)(?P<w>[^\\/\"'\s]+)"
                  r"|/Users/(?P<m>[^/\"'\s]+)|/home/(?P<l>[^/\"'\s]+)")
PLACEHOLDERS = {"user", "username", "name", "me", "x", "example", "<user>", "<name>", "..."}


def hits(text):
    return [m.group(0) for m in HOME.finditer(text)
            if (m.group("w") or m.group("m") or m.group("l")).lower() not in PLACEHOLDERS]


def test_the_pattern_catches_home_paths_and_passes_placeholders():
    assert hits(r'"C:\\Users\\someone\\AppData\\x"') and hits(r"C:\Users\someone\x")
    assert hits("/Users/someone/x") and hits("/home/someone/x")
    assert not hits("/home/user/x") and not hits("T-L3/job") and not hits(r"C:\Users\<user>\x")


def test_no_fixture_holds_a_home_path():
    bad = []
    for f in sorted(FIXTURES.rglob("*")):
        if f.is_file() and f.suffix.lower() in TEXT and hits(f.read_text(encoding="utf-8", errors="replace")):
            bad.append(str(f.relative_to(FIXTURES)))    # the file only: never print the path, it holds a name
    assert not bad, f"home paths in fixtures (scrub to a placeholder such as T-L3/job): {bad}"
