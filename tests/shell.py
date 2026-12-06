"""The bash that tests run scripts with (P117). On Windows a bare "bash", or the first bash on PATH, can be
System32's WSL launcher, which runs nothing here: the push gate's hook gets the Windows PATH, where System32
comes before Git's usr/bin. So take Git for Windows' own bash."""
import os
import shutil
from pathlib import Path


def bash() -> str:
    if os.name != "nt":
        return shutil.which("bash") or "bash"
    for d in os.environ.get("PATH", "").split(os.pathsep):
        p = Path(d) / "bash.exe"
        low = str(p).lower()
        if p.is_file() and "system32" not in low and "windowsapps" not in low:
            return str(p)
    git = shutil.which("git")
    if git:
        for up in Path(git).resolve().parents:
            for p in (up / "usr" / "bin" / "bash.exe", up / "bin" / "bash.exe"):
                if p.is_file():
                    return str(p)
    return shutil.which("bash") or "bash"
