"""Fails when a release tag does not match the version inside the package.

The tag comes in the TAG environment variable, for example v0.3.0. pyproject.toml and
chat_recall.__version__ must both say that version without the "v".
Run from anywhere: python .github/scripts/check_version.py
"""
import os
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def main() -> int:
    tag = os.environ.get("TAG", "")
    if not tag.startswith("v") or len(tag) < 2:
        print(f"TAG must look like v1.2.3, not {tag!r}.")
        return 1
    want = tag[1:]
    with open(ROOT / "pyproject.toml", "rb") as f:
        project = tomllib.load(f)["project"]["version"]
    sys.path.insert(0, str(ROOT))
    import chat_recall

    package = chat_recall.__version__
    print(f"tag {tag}, pyproject.toml {project}, chat_recall.__version__ {package}")
    wrong = [name for name, value in (("pyproject.toml", project), ("chat_recall.__version__", package))
             if value != want]
    if wrong:
        print(f"Does not match the tag: {', '.join(wrong)}. Set them to {want} before tagging.")
        return 1
    print("The tag matches the version.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
