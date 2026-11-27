"""Unit tests for the Digital Notes App service layer (main.py).

Run from the project folder with:

    pip install -r requirements-dev.txt
    pytest

Tests use a temporary data file (``main.DATA_FILE`` is pointed at
``tmp_path``), so they never touch the real ``notes.json``.
"""

from __future__ import annotations

from pathlib import Path

import pytest

import main as notes


@pytest.fixture(autouse=True)
def isolated_data_file(tmp_path, monkeypatch):
    """Point the service at a fresh temporary data file per test."""
    monkeypatch.setattr(notes, "DATA_FILE", tmp_path / "notes.json")


def test_add_note_defaults_category_general():
    """A new note gets an id, timestamps and the general category."""
    note = notes.add_note("Shopping list", "Milk, eggs, bread")
    assert note["id"] == 1
    assert note["title"] == "Shopping list"
    assert note["body"] == "Milk, eggs, bread"
    assert note["category"] == "general"
    assert note["created_at"]
    assert note["updated_at"] == note["created_at"]


def test_add_note_strips_fields_and_keeps_category():
    """Titles, bodies and categories are stripped before storing."""
    note = notes.add_note("  Meeting notes  ", "  Discuss roadmap  ",
                          "  work  ")
    assert note["title"] == "Meeting notes"
    assert note["body"] == "Discuss roadmap"
    assert note["category"] == "work"


def test_add_note_blank_category_becomes_general():
    """A blank category falls back to general."""
    assert notes.add_note("T", "B", "   ")["category"] == "general"


def test_add_note_rejects_blank_title_or_body():
    """Blank titles and bodies are refused."""
    with pytest.raises(notes.NoteError, match="Title is required"):
        notes.add_note("   ", "Body")
    with pytest.raises(notes.NoteError, match="Body is required"):
        notes.add_note("Title", "   ")


def test_ids_increment():
    """Ids keep increasing across adds."""
    first = notes.add_note("One", "Body one")
    second = notes.add_note("Two", "Body two")
    assert (first["id"], second["id"]) == (1, 2)


def test_list_notes_sorted_and_filtered():
    """Listing sorts by id and filters by category (case-insensitive)."""
    notes.add_note("A", "Body A", "personal")
    notes.add_note("B", "Body B", "work")
    notes.add_note("C", "Body C", "Personal")
    assert [n["id"] for n in notes.list_notes()] == [1, 2, 3]
    assert [n["id"] for n in notes.list_notes(category="PERSONAL")] == [1, 3]
    assert [n["id"] for n in notes.list_notes(reverse=True)] == [3, 2, 1]
    assert notes.list_notes(category="missing") == []


def test_list_notes_empty_store():
    """An empty store lists nothing."""
    assert notes.list_notes() == []


def test_get_note_returns_and_missing_raises():
    """Getting a note works; a missing id is an error."""
    notes.add_note("Hello", "World")
    assert notes.get_note(1)["title"] == "Hello"
    with pytest.raises(notes.NoteError, match="No note with id 9"):
        notes.get_note(9)


def test_update_note_changes_only_given_fields():
    """Updating changes the given fields and reports what changed."""
    notes.add_note("Old", "Old body", "general")
    note, changed = notes.update_note(1, title="New", body="New body")
    assert note["title"] == "New"
    assert note["body"] == "New body"
    assert note["category"] == "general"
    assert changed == ["title", "body"]
    assert note["updated_at"] >= note["created_at"]


def test_update_note_changes_category():
    """Updating only the category works and reports it."""
    notes.add_note("T", "B", "general")
    note, changed = notes.update_note(1, category="work")
    assert note["category"] == "work"
    assert changed == ["category"]


def test_update_note_nothing_to_change_raises():
    """Updating with no fields is an error, not a silent no-op."""
    notes.add_note("T", "B")
    with pytest.raises(notes.NoteError, match="nothing to change"):
        notes.update_note(1)


def test_update_note_missing_raises():
    """Updating a missing note is an error."""
    with pytest.raises(notes.NoteError, match="No note with id 7"):
        notes.update_note(7, title="Nope")


def test_update_note_rejects_blank_new_title_or_body():
    """Blank replacement titles/bodies are refused."""
    notes.add_note("T", "B")
    with pytest.raises(notes.NoteError, match="Title is required"):
        notes.update_note(1, title="  ")
    with pytest.raises(notes.NoteError, match="Body is required"):
        notes.update_note(1, body="  ")


def test_delete_note_removes_and_missing_raises():
    """Deleting removes the note; a missing id is an error."""
    notes.add_note("Gone", "Body")
    deleted = notes.delete_note(1)
    assert deleted["title"] == "Gone"
    assert notes.list_notes() == []
    with pytest.raises(notes.NoteError, match="No note with id 1"):
        notes.delete_note(1)


def test_search_notes_title_body_and_case():
    """Search matches title and body, case-insensitively."""
    notes.add_note("Shopping list", "Milk and eggs", "personal")
    notes.add_note("Meeting notes", "Discuss Q1 roadmap", "work")
    notes.add_note("Roadmap draft", "Q2 plans", "work")
    assert [n["id"] for n in notes.search_notes("roadmap")] == [2, 3]
    assert [n["id"] for n in notes.search_notes("MILK")] == [1]
    assert [n["id"] for n in notes.search_notes("nothing here")] == []


def test_search_notes_empty_keyword_matches_all():
    """An empty keyword matches every note (substring semantics)."""
    notes.add_note("A", "Body A")
    notes.add_note("B", "Body B")
    assert len(notes.search_notes("")) == 2


def test_list_notes_with_query():
    """Listing with a query returns only matching notes."""
    notes.add_note("Shopping", "Milk", "personal")
    notes.add_note("Work", "Milk the meeting", "work")
    notes.add_note("Other", "Nothing", "work")
    assert [n["id"] for n in notes.list_notes(query="milk")] == [1, 2]


def test_note_categories_sorted_unique():
    """Categories are the sorted unique categories in the store."""
    assert notes.note_categories() == []
    notes.add_note("A", "Body", "work")
    notes.add_note("B", "Body", "personal")
    notes.add_note("C", "Body", "work")
    assert notes.note_categories() == ["personal", "work"]


def test_note_stats_counts():
    """Stats count total notes, categories and shown notes."""
    notes.add_note("A", "Body", "work")
    notes.add_note("B", "Body", "personal")
    stats = notes.note_stats(1)
    assert stats == {"total": 2, "categories": 2, "shown": 1}


def test_load_notes_survives_corrupted_file(tmp_path, monkeypatch):
    """A corrupted notes.json starts empty instead of crashing."""
    bad_file = tmp_path / "notes.json"
    bad_file.write_text("{not json", encoding="utf-8")
    monkeypatch.setattr(notes, "DATA_FILE", bad_file)
    assert notes.load_notes() == {"notes": [], "next_id": 1}


def test_load_notes_backfills_missing_keys(tmp_path, monkeypatch):
    """An older file missing keys still loads with defaults."""
    old_file = tmp_path / "notes.json"
    old_file.write_text('{"notes": []}', encoding="utf-8")
    monkeypatch.setattr(notes, "DATA_FILE", old_file)
    assert notes.load_notes() == {"notes": [], "next_id": 1}


def test_save_and_load_round_trip():
    """Saved notes load back exactly."""
    notes.add_note("Round trip", "Body text", "personal")
    stored = notes.load_notes()
    assert stored["notes"][0]["title"] == "Round trip"
    assert stored["next_id"] == 2


def test_data_file_is_a_path(tmp_path, monkeypatch):
    """The service works when DATA_FILE is a pathlib Path (as shipped)."""
    monkeypatch.setattr(notes, "DATA_FILE", tmp_path / "notes.json")
    assert isinstance(notes.DATA_FILE, Path)
    notes.add_note("T", "B")
    assert notes.get_note(1)["title"] == "T"
