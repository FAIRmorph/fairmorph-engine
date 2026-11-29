"""Write or check the hashed dependency locks in ``requirements/``.

The locks pin every package the Engine installs, with the SHA-256 of every
published file, for every Python version ``pyproject.toml`` allows (``requires-python``) on Linux,
Windows and macOS:

- ``requirements/runtime.txt``: the dependencies in ``pyproject.toml``; used by
  the Engine release, the Workbench and the Validations;
- ``requirements/dev.txt``: the same plus the ``dev`` extra; used by Engine CI.

Usage (from the repository root, with the ``dev`` extra installed)::

    python scripts/lock.py            # add what pyproject.toml needs, keep other pins
    python scripts/lock.py --upgrade  # move every package to its latest release
    python scripts/lock.py --check    # fail if the locks do not match pyproject.toml

Install from a lock with
``pip install --require-hashes --only-binary=:all: -r requirements/runtime.txt``
and then the Engine itself with ``pip install --no-deps .``.
"""

import argparse
import filecmp
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOCKS = {"runtime.txt": [], "dev.txt": ["--extra", "dev"]}


def compile_lock(target: Path, extra: list[str], upgrade: bool) -> None:
    command = [
        sys.executable, "-m", "uv", "pip", "compile", "pyproject.toml", *extra,
        "--universal", "--generate-hashes", "--quiet",
        "--custom-compile-command", "python scripts/lock.py",
        "--output-file", str(target),
    ]  # fmt: skip
    if upgrade:
        command.append("--upgrade")
    subprocess.run(command, cwd=ROOT, check=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="Compare without writing")
    mode.add_argument("--upgrade", action="store_true", help="Upgrade every package")
    args = parser.parse_args()
    folder = ROOT / "requirements"
    if not args.check:
        folder.mkdir(exist_ok=True)
        for name, extra in LOCKS.items():
            compile_lock(folder / name, extra, args.upgrade)
        return 0
    stale = []
    with tempfile.TemporaryDirectory() as temporary:
        for name, extra in LOCKS.items():
            copy = Path(temporary) / name
            shutil.copyfile(folder / name, copy)
            compile_lock(copy, extra, upgrade=False)
            if not filecmp.cmp(folder / name, copy, shallow=False):
                stale.append(name)
    if stale:
        print(f"Out of date: {', '.join(stale)}. Run python scripts/lock.py", file=sys.stderr)
        return 1
    print("Dependency locks match pyproject.toml")
    return 0


if __name__ == "__main__":
    sys.exit(main())
