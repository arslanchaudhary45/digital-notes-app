#!/usr/bin/env python3
"""Digital Notes App — create, edit, search, categorize, and save
personal notes. Data is stored in ``notes.json`` next to this file.
Standard library only.

Architecture
------------
This module is the **service layer**: pure functions that own the data
and the rules (``load_notes`` / ``save_notes`` plus ``add_note``,
``list_notes``, ``get_note``, ``update_note``, ``delete_note`` and
``search_notes``). They raise :class:`NoteError` on bad input or a
missing note instead of printing or exiting, so the command-line app
and the Flask web app (``app.py``) can both use them.

The ``cmd_*`` functions at the bottom are the thin command-line
wrappers: they turn parsed arguments into service calls and print the
results. ``app.py`` does the same for HTTP requests.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

DATA_FILE = Path(__file__).resolve().parent / "notes.json"


class NoteError(ValueError):
    """Raised when a note operation is invalid (bad input, missing note)."""


# ---------------------------------------------------------------------------
# Persistence
# ---------------------------------------------------------------------------

def empty_data() -> dict:
    """Return a fresh, empty notes store."""
    return {"notes": [], "next_id": 1}


def load_notes() -> dict:
    """Load the notes store from :data:`DATA_FILE`.

    Returns an empty store when the file does not exist yet, and also
    when it is corrupted (a warning is printed to stderr in that case).
    Older files missing keys are backfilled with defaults.
    """
    if not DATA_FILE.exists():
        return empty_data()
    try:
        with open(DATA_FILE, encoding="utf-8") as f:
            data = json.load(f)
    except (json.JSONDecodeError, OSError) as exc:
        print(f"Warning: could not read {DATA_FILE}: {exc}; starting "
              "with an empty store.", file=sys.stderr)
        return empty_data()
    if not isinstance(data, dict):
        return empty_data()
    data.setdefault("notes", [])
    data.setdefault("next_id", 1)
    return data


def save_notes(data: dict) -> None:
    """Persist ``data`` to :data:`DATA_FILE` as indented JSON."""
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        f.write("\n")


# ---------------------------------------------------------------------------
# Pure helpers (no I/O)
# ---------------------------------------------------------------------------

def now_iso() -> str:
    """Return the current local time as an ISO-8601 string (seconds)."""
    return datetime.now().isoformat(timespec="seconds")


def find_note(data: dict, note_id: int) -> dict | None:
    """Return the note with ``note_id``, or ``None`` when it is missing."""
    for note in data["notes"]:
        if note["id"] == note_id:
            return note
    return None


def note_categories() -> list[str]:
    """Return the sorted unique categories of all stored notes."""
    return sorted({n["category"] for n in load_notes()["notes"]})


def note_stats(shown: int) -> dict[str, int]:
    """Return ``{"total", "categories", "shown"}`` counts for the
    dashboard, given how many notes the current view shows."""
    data = load_notes()
    return {"total": len(data["notes"]),
            "categories": len({n["category"] for n in data["notes"]}),
            "shown": shown}


# ---------------------------------------------------------------------------
# Service operations (load, validate, mutate, save, return the result)
# ---------------------------------------------------------------------------

def add_note(title: str, body: str, category: str = "general") -> dict:
    """Create a note, persist it and return it.

    Raises :class:`NoteError` when the title or body is blank.
    ``category`` defaults to ``"general"`` when blank.
    """
    title = (title or "").strip()
    body = (body or "").strip()
    if not title:
        raise NoteError("Title is required.")
    if not body:
        raise NoteError("Body is required.")
    category = (category or "").strip() or "general"
    data = load_notes()
    note = {"id": data["next_id"], "title": title, "body": body,
            "category": category,
            "created_at": now_iso(), "updated_at": now_iso()}
    data["notes"].append(note)
    data["next_id"] += 1
    save_notes(data)
    return note


def list_notes(category: str | None = None, query: str | None = None,
               reverse: bool = False) -> list[dict]:
    """Return notes sorted by id (newest first when ``reverse``).

    ``category`` filters by category (case-insensitive); ``query``
    filters to notes whose title or body contains the keyword
    (case-insensitive).
    """
    notes = sorted(load_notes()["notes"], key=lambda n: n["id"],
                   reverse=reverse)
    if category:
        notes = [n for n in notes
                 if n["category"].lower() == category.lower()]
    if query:
        notes = search_notes(query, notes)
    return notes


def get_note(note_id: int) -> dict:
    """Return the note with ``note_id``.

    Raises :class:`NoteError` when the note is missing.
    """
    note = find_note(load_notes(), note_id)
    if note is None:
        raise NoteError(f"No note with id {note_id}.")
    return note


def update_note(note_id: int, title: str | None = None,
                body: str | None = None,
                category: str | None = None) -> tuple[dict, list[str]]:
    """Update a note's fields and return ``(note, changed)``.

    Only the arguments that are not ``None`` change anything;
    ``changed`` lists what was updated. Raises :class:`NoteError`
    when the note is missing, nothing changes, or a new title/body
    is blank.
    """
    data = load_notes()
    note = find_note(data, note_id)
    if note is None:
        raise NoteError(f"No note with id {note_id}.")
    changed: list[str] = []
    if title is not None:
        title = title.strip()
        if not title:
            raise NoteError("Title is required.")
        note["title"] = title
        changed.append("title")
    if body is not None:
        body = body.strip()
        if not body:
            raise NoteError("Body is required.")
        note["body"] = body
        changed.append("body")
    if category is not None:
        note["category"] = (category or "").strip() or "general"
        changed.append("category")
    if not changed:
        raise NoteError("nothing to change — give --title, --body and/or "
                        "--category.")
    note["updated_at"] = now_iso()
    save_notes(data)
    return note, changed


def delete_note(note_id: int) -> dict:
    """Delete a note and return it.

    Raises :class:`NoteError` when the note is missing.
    """
    data = load_notes()
    note = find_note(data, note_id)
    if note is None:
        raise NoteError(f"No note with id {note_id}.")
    data["notes"] = [n for n in data["notes"] if n["id"] != note_id]
    save_notes(data)
    return note


def search_notes(keyword: str, notes: list[dict] | None = None) -> list[dict]:
    """Return notes whose title or body contains ``keyword``
    (case-insensitive), sorted by id. With no ``notes`` given, all
    stored notes are searched. An empty keyword matches everything."""
    keyword = (keyword or "").lower()
    if notes is None:
        notes = sorted(load_notes()["notes"], key=lambda n: n["id"])
    return [n for n in notes
            if keyword in n["title"].lower()
            or keyword in n["body"].lower()]


# ---------------------------------------------------------------------------
# Command-line wrappers (thin: arguments -> service -> printed output)
# ---------------------------------------------------------------------------

def print_note_list(notes: list[dict]) -> None:
    """Print a table of notes for the command line."""
    print(f"{'ID':<4} {'Category':<15} {'Title':<35} Updated")
    print("-" * 80)
    for n in notes:
        print(f"{n['id']:<4} {n['category']:<15} {n['title']:<35} "
              f"{n['updated_at']}")


def cmd_add(args: argparse.Namespace) -> int:
    """Add a note from parsed CLI arguments."""
    try:
        note = add_note(args.title, args.body, args.category)
    except NoteError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    print(f"Added note #{note['id']}: {note['title']} "
          f"[{note['category']}]")
    return 0


def cmd_list(args: argparse.Namespace) -> int:
    """List notes from parsed CLI arguments."""
    notes = list_notes(category=args.category)
    if args.category and not notes:
        print(f"No notes in category {args.category!r}.")
        return 0
    if not notes:
        print("No notes yet. Add one with: add \"Title\" \"Body\"")
        return 0
    print_note_list(notes)
    return 0


def cmd_view(args: argparse.Namespace) -> int:
    """View one note from parsed CLI arguments."""
    try:
        note = get_note(args.note_id)
    except NoteError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    print(f"Note #{note['id']}: {note['title']}")
    print(f"Category: {note['category']}")
    print(f"Created:  {note['created_at']}")
    print(f"Updated:  {note['updated_at']}")
    print("-" * 40)
    print(note["body"])
    return 0


def cmd_edit(args: argparse.Namespace) -> int:
    """Edit a note from parsed CLI arguments."""
    try:
        note, _changed = update_note(args.note_id, title=args.title,
                                     body=args.body,
                                     category=args.category)
    except NoteError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    print(f"Updated note #{note['id']}: {note['title']} "
          f"[{note['category']}]")
    return 0


def cmd_delete(args: argparse.Namespace) -> int:
    """Delete a note from parsed CLI arguments."""
    try:
        note = delete_note(args.note_id)
    except NoteError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    print(f"Deleted note #{note['id']}: {note['title']}")
    return 0


def cmd_search(args: argparse.Namespace) -> int:
    """Search notes from parsed CLI arguments."""
    matches = search_notes(args.keyword)
    if not matches:
        print(f"No notes matching {args.keyword!r}.")
        return 0
    print(f"Found {len(matches)} note(s) matching {args.keyword!r}:")
    print_note_list(matches)
    return 0


def build_parser() -> argparse.ArgumentParser:
    """Build the command-line argument parser."""
    p = argparse.ArgumentParser(
        prog="notes",
        description="Digital Notes App: create, edit, search, categorize "
                    "and save personal notes.")
    sub = p.add_subparsers(dest="command", required=True)

    sp = sub.add_parser("add", help="Add a note")
    sp.add_argument("title", help="Note title")
    sp.add_argument("body", help="Note body text")
    sp.add_argument("--category", default="general",
                    help="Category (default: general)")
    sp.set_defaults(func=cmd_add)

    sp = sub.add_parser("list", help="List notes, optionally by category")
    sp.add_argument("--category", default=None,
                    help="Only show notes in this category")
    sp.set_defaults(func=cmd_list)

    sp = sub.add_parser("view", help="View one note")
    sp.add_argument("note_id", type=int, help="Note id")
    sp.set_defaults(func=cmd_view)

    sp = sub.add_parser("edit", help="Edit a note")
    sp.add_argument("note_id", type=int, help="Note id")
    sp.add_argument("--title", default=None, help="New title")
    sp.add_argument("--body", default=None, help="New body text")
    sp.add_argument("--category", default=None, help="New category")
    sp.set_defaults(func=cmd_edit)

    sp = sub.add_parser("delete", help="Delete a note")
    sp.add_argument("note_id", type=int, help="Note id")
    sp.set_defaults(func=cmd_delete)

    sp = sub.add_parser("search", help="Search notes by keyword")
    sp.add_argument("keyword", help="Keyword to search in title and body")
    sp.set_defaults(func=cmd_search)

    return p


def main(argv: list[str] | None = None) -> int:
    """Entry point for the command-line app."""
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
