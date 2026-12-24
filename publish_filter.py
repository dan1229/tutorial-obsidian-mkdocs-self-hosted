#!/usr/bin/env python3
"""Decide which notes may go on your public site, and copy only those.

A note is published when ALL of these are true:

1. It has the publish tag inside its last "## Tags" section. Mentioning the tag
   anywhere else doesn't count, so a note about publishing won't publish itself.
2. It isn't inside a folder listed in NEVER_PUBLISH_FOLDERS, or a shortcut
   (symlink) to somewhere else.
3. Nothing in it looks sensitive (see SENSITIVE_PATTERNS). One hit stops the
   whole build, so nothing goes out until you fix it.

The one exception is index.md at the top of your vault. That's your home page, so
it needs no tag, but it is still scanned.

The sensitive check is a safety net, not a guarantee. Edit the lists below to
suit your vault. For a false positive, add <!-- publish-ok --> to that line.

Usage:
    python .scripts/publish_filter.py --list                   # what would publish
    python .scripts/publish_filter.py --check                  # scan it
    python .scripts/publish_filter.py --copy-to .site_content  # scan, then copy
"""

from __future__ import annotations

import argparse
import re
import shutil
import sys
from pathlib import Path

PUBLISH_TAG = "#publish-me"
TAGS_HEADING = "## Tags"
HOME_PAGE = Path("index.md")
PUBLISH_OK_MARKER = "<!-- publish-ok -->"

# Matched against every folder in a note's path, at any depth. Exact names only:
# "Journal" does not cover "Journal Archive".
NEVER_PUBLISH_FOLDERS = {"Journal", "TODO", "Feelings", "Private", "Templates"}

# Some patterns are only a problem on a line about travel. "12 Main St" may be a
# restaurant you recommend; next to the word "hotel" it's where you are sleeping.
TRAVEL = re.compile(
    r"\b(hotel|airbnb|check-?in|check-?out|booking|reservation|itinerary|"
    r"flight|airline|boarding)\b",
    re.IGNORECASE,
)

# (name, pattern, only on lines matching this)
SENSITIVE_PATTERNS = [
    ("email", re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b"), None),
    (
        "confirmation code",
        re.compile(
            r"\b(?:conf(?:irmation)?|record locator|PNR|booking|reservation)\b"
            r"(?:\W{1,4}(?:code|number|num|no|ref|reference|id|is))*"
            r"\W{1,8}(?=[A-Z0-9]*\d)[A-Z0-9]{5,12}\b",
            re.IGNORECASE,
        ),
        None,
    ),
    ("flight number", re.compile(r"\b[A-Z]{2}\s?\d{2,4}\b"), TRAVEL),
    (
        "street address",
        re.compile(
            r"\b\d{1,6}\s+(?:[A-Z][\w'.-]*\s+){1,4}"
            r"(?:St|Street|Ave|Avenue|Rd|Road|Blvd|Dr|Drive|Ln|Lane|Way)\b"
        ),
        TRAVEL,
    ),
]

# Link targets are skipped, since a maps link is an address by design. Email links
# are not, and neither is code: both end up on the page.
LINK_TARGET = re.compile(r"\]\((?!<?mailto:)[^)]*\)", re.IGNORECASE)

# Not real text as far as the Tags section goes. An unclosed one runs to the end.
CODE_BLOCK = re.compile(
    r"^[ \t]*(`{3,}|~{3,})[^\n]*\n.*?(?:^[ \t]*\1[`~]*[ \t]*$|\Z)",
    re.MULTILINE | re.DOTALL,
)
COMMENT = re.compile(r"<!--.*?(?:-->|\Z)|%%.*?(?:%%|\Z)", re.DOTALL)
HEADING = re.compile(r"#{1,6}\s")


def has_publish_tag(text: str) -> bool:
    """True if the tag is in the last Tags section, before any later heading."""
    lines = COMMENT.sub("", CODE_BLOCK.sub("", text)).splitlines()
    starts = [i for i, line in enumerate(lines) if line.rstrip() == TAGS_HEADING]
    if not starts:
        return False
    for line in lines[starts[-1] + 1 :]:
        if HEADING.match(line):
            return False
        if PUBLISH_TAG in line.split():
            return True
    return False


def is_excluded(rel: Path) -> bool:
    folders = rel.parts[:-1]
    # Dot-folders (.obsidian, .trash, .git) never hold notes to publish.
    return any(f in NEVER_PUBLISH_FOLDERS or f.startswith(".") for f in folders)


def collect(vault: Path) -> list[Path]:
    """Every note that is tagged and allowed out, relative to the vault."""
    published = []
    root = vault.resolve()
    for path in sorted(vault.rglob("*.md")):
        rel = path.relative_to(vault)
        # A path that resolves elsewhere goes through a symlink, which could point
        # into an excluded folder.
        if is_excluded(rel) or path.resolve() != root / rel:
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        if rel == HOME_PAGE or has_publish_tag(text):
            published.append(rel)
        elif PUBLISH_TAG in text:
            print(
                f"Skipping {rel}: {PUBLISH_TAG} is not under '{TAGS_HEADING}'",
                file=sys.stderr,
            )
    return published


def find_sensitive(text: str) -> list[tuple[int, str, str]]:
    """(line number, pattern name, matched text) for everything suspicious."""
    findings = []
    for number, raw in enumerate(text.splitlines(), start=1):
        if PUBLISH_OK_MARKER in raw:
            continue
        line = LINK_TARGET.sub(" ", raw)
        for name, pattern, context in SENSITIVE_PATTERNS:
            if context is None or context.search(line):
                findings += [(number, name, m.group(0)) for m in pattern.finditer(line)]
    return findings


def main() -> int:
    parser = argparse.ArgumentParser(description="Pick the notes for the public site.")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--list", action="store_true", help="print what would publish")
    mode.add_argument("--check", action="store_true", help="scan for sensitive content")
    mode.add_argument("--copy-to", metavar="DIR", type=Path, help="scan, then copy")
    parser.add_argument("--vault", type=Path, default=Path("."), help="vault folder")
    args = parser.parse_args()

    notes = collect(args.vault)
    if args.list:
        print("\n".join(map(str, notes)))
        return 0

    # Scan everything before copying anything, so a failed check leaves no
    # half-published folder behind.
    blocked = False
    for rel in notes:
        text = (args.vault / rel).read_text(encoding="utf-8", errors="ignore")
        for number, name, matched in find_sensitive(text):
            print(f"{rel}:{number}: {name}: {matched}", file=sys.stderr)
            blocked = True
    if blocked:
        print(
            f"\nNothing was published. Fix the lines above, or add "
            f"{PUBLISH_OK_MARKER} to a line that is fine.",
            file=sys.stderr,
        )
        return 2

    if args.copy_to:
        for rel in notes:
            target = args.copy_to / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(args.vault / rel, target)
    print(f"{len(notes)} note(s) {'copied' if args.copy_to else 'checked, all clear'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
