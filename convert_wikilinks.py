#!/usr/bin/env python3
"""Convert Obsidian wiki-links to markdown links for the published site.

Handles, non-greedily and any number of times per line:

    [[Note]]              -> [Note](path/to/Note.md)
    [[Note|Alias]]        -> [Alias](path/to/Note.md)
    [[Note#Heading]]      -> [Note](path/to/Note.md#heading)
    [[Note#Head|Alias]]   -> [Alias](path/to/Note.md#head)
    [[#Heading]]          -> [Heading](#heading)
    [[Unpublished]]       -> Unpublished

Code blocks and inline code are left alone, so bash's `[[ ... ]]` survives.

A wiki-link names a note, not a location, so the name is looked up across the
published tree and written as a path relative to the linking note. A note that
isn't published has no page to link to, so its link becomes plain text.

Anchors are slugified the way Python-Markdown's toc extension does at its
default settings (lowercase, spaces to hyphens) so they land on mkdocs'
generated heading ids. Link targets are percent-encoded so names with
spaces/emoji survive CommonMark parsing.

Usage: convert_wikilinks.py [DIR]   (default: .site_content)
"""

from __future__ import annotations

import posixpath
import re
import sys
import unicodedata
from pathlib import Path
from typing import Iterable
from urllib.parse import quote

WIKILINK_RE = re.compile(
    r"""
    (?<!\!)              # not a transclusion (![[...]]) — leave those alone
    \[\[
    (?P<target>[^\]\|\#]*?)          # note name, empty for [[#Heading]]
    (?:\#(?P<anchor>[^\]\|]+?))?     # optional #heading
    (?:\|(?P<alias>[^\]]+?))?        # optional |alias
    \]\]
    """,
    re.VERBOSE,
)

# A fenced block runs to a matching fence, or to the end of the note.
CODE_RE = re.compile(
    r"^[ \t]*(?P<fence>`{3,}|~{3,})[^\n]*\n.*?(?:^[ \t]*(?P=fence)[`~]*[ \t]*$|\Z)"
    r"|(?P<ticks>`+)[^\n]+?(?P=ticks)",
    re.MULTILINE | re.DOTALL,
)


def _slug(anchor: str) -> str:
    # The same steps as Python-Markdown's toc slugify, which makes the heading ids.
    ascii_text = unicodedata.normalize("NFKD", anchor).encode("ascii", "ignore")
    slug = re.sub(r"[^\w\s-]", "", ascii_text.decode("ascii")).strip().lower()
    return re.sub(r"[-\s]+", "-", slug)


def _key(name: str) -> str:
    # Obsidian ignores case; NFC because macOS and Linux can store the same
    # accented filename as different bytes.
    return unicodedata.normalize("NFC", name).casefold()


def build_index(paths: Iterable[str]) -> dict[str, list[str]]:
    """Map each way a note can be named (`C`, `B/C`, `A/B/C`) to where it lives."""
    index: dict[str, list[str]] = {}
    # Shallowest first, so a duplicated name falls back to the least nested note.
    for path in sorted(paths, key=lambda p: (p.count("/"), p)):
        parts = path.removesuffix(".md").split("/")
        for start in range(len(parts)):
            index.setdefault(_key("/".join(parts[start:])), []).append(path)
    return index


def _resolve(target: str, source: str, index: dict[str, list[str]]) -> str | None:
    """Path to `target` relative to the note at `source`, or None if unpublished."""
    matches = index.get(_key(target.removesuffix(".md")))
    if not matches:
        return None
    folder = posixpath.dirname(source)
    same_folder = [m for m in matches if posixpath.dirname(m) == folder]
    return posixpath.relpath((same_folder or matches)[0], folder or ".")


def convert_text(text: str, source: str, index: dict[str, list[str]]) -> str:
    """Rewrite every wiki-link in `text`, the body of the note at `source`."""

    def replace(match: re.Match[str]) -> str:
        # Inside a table the alias pipe is escaped: [[Note\\|Alias]].
        target = match.group("target").strip().removesuffix("\\")
        anchor = match.group("anchor")
        label = (match.group("alias") or target or anchor or "").strip()
        if not target:
            return f"[{label}](#{_slug(anchor)})" if anchor else match.group(0)
        path = _resolve(target, source, index)
        if path is None:
            return label
        href = quote(path, safe="/")
        if anchor:
            href += f"#{_slug(anchor)}"
        return f"[{label}]({href})"

    out, end = [], 0
    for code in CODE_RE.finditer(text):
        out += [WIKILINK_RE.sub(replace, text[end : code.start()]), code.group(0)]
        end = code.end()
    return "".join([*out, WIKILINK_RE.sub(replace, text[end:])])


def convert_tree(root: Path) -> int:
    notes = {p.relative_to(root).as_posix(): p for p in sorted(root.rglob("*.md"))}
    index = build_index(notes)
    changed = 0
    for rel, path in notes.items():
        original = path.read_text(encoding="utf-8")
        converted = convert_text(original, rel, index)
        if converted != original:
            path.write_text(converted, encoding="utf-8")
            changed += 1
    return changed


def main(argv: list[str]) -> int:
    root = Path(argv[1]) if len(argv) > 1 else Path(".site_content")
    if not root.is_dir():
        print(f"convert_wikilinks: no such directory: {root}", file=sys.stderr)
        return 2
    changed = convert_tree(root)
    print(f"convert_wikilinks: rewrote links in {changed} file(s) under {root}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
