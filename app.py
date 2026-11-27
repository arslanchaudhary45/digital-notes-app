#!/usr/bin/env python3
"""Digital Notes App — web UI (Flask).

Thin routes only: each handler parses and validates its HTTP input,
calls one service function from :mod:`main`, then renders a page or
redirects. All rules (validation, ids, search, categories) live in
``main.py``; nothing about notes is decided here.

Run it with:

    pip install -r requirements.txt
    python app.py

Then open http://127.0.0.1:5000 in your browser.
Set the PORT environment variable to use a different port.
The command-line app still works exactly as before: python3 main.py --help
"""

from __future__ import annotations

import os
import sys

from flask import (
    Flask,
    flash,
    redirect,
    render_template,
    request,
    url_for,
)

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import main as notes

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "dev-only-key")

APP_NAME = "Digital Notes App"
APP_TAGLINE = "Create, edit, search, categorize and save personal notes"


@app.context_processor
def inject_globals() -> dict:
    """Make the app name and tagline available to every template."""
    return {"app_name": APP_NAME, "app_tagline": APP_TAGLINE}


@app.route("/")
def index() -> str:
    """Dashboard: stat cards, add-note form and the note list with
    category filter and keyword search."""
    category_filter = request.args.get("category", "").strip()
    query = request.args.get("q", "").strip()
    note_list = notes.list_notes(category=category_filter or None,
                                 query=query or None, reverse=True)
    stats = notes.note_stats(len(note_list))
    return render_template("index.html", notes=note_list,
                           categories=notes.note_categories(), stats=stats,
                           category_filter=category_filter, query=query)


@app.route("/add", methods=["POST"])
def add() -> str:
    """Add a note from the dashboard form, then go back to the list."""
    try:
        note = notes.add_note(request.form.get("title", ""),
                              request.form.get("body", ""),
                              request.form.get("category", ""))
    except notes.NoteError as exc:
        flash(str(exc), "error")
        return redirect(url_for("index"))
    flash(f"Added note #{note['id']}: {note['title']!r} "
          f"[{note['category']}]", "success")
    return redirect(url_for("index"))


@app.route("/note/<int:note_id>")
def view(note_id: int) -> str:
    """Show one note."""
    try:
        note = notes.get_note(note_id)
    except notes.NoteError as exc:
        flash(str(exc), "error")
        return redirect(url_for("index"))
    return render_template("view.html", note=note)


@app.route("/edit/<int:note_id>")
def edit_form(note_id: int) -> str:
    """Show the edit form for one note."""
    try:
        note = notes.get_note(note_id)
    except notes.NoteError as exc:
        flash(str(exc), "error")
        return redirect(url_for("index"))
    return render_template("edit.html", note=note)


@app.route("/edit/<int:note_id>", methods=["POST"])
def edit(note_id: int) -> str:
    """Save an edited note, then show it."""
    title = request.form.get("title", "").strip()
    body = request.form.get("body", "").strip()
    category = request.form.get("category", "").strip()
    if not title or not body or not category:
        flash("Title, body and category are all required.", "error")
        return redirect(url_for("edit_form", note_id=note_id))
    try:
        note, _changed = notes.update_note(
            note_id, title=title, body=body, category=category)
    except notes.NoteError as exc:
        flash(str(exc), "error")
        return redirect(url_for("edit_form", note_id=note_id))
    flash(f"Updated note #{note['id']}: {note['title']!r} "
          f"[{note['category']}]", "success")
    return redirect(url_for("view", note_id=note_id))


@app.route("/delete/<int:note_id>", methods=["POST"])
def delete(note_id: int) -> str:
    """Delete a note, then go back to the list."""
    try:
        note = notes.delete_note(note_id)
    except notes.NoteError as exc:
        flash(str(exc), "error")
        return redirect(url_for("index"))
    flash(f"Deleted note #{note_id}: {note['title']!r}.", "success")
    return redirect(url_for("index"))


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="127.0.0.1", port=port)
