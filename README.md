# Digital Notes App

A small command-line app to create, edit, search, categorize, and save
personal notes. Python 3.12, standard library only — no third-party
packages for the CLI; the web app adds Flask.

All notes are stored in `notes.json` next to `main.py`.

## Setup

```bash
cd digital-notes-app
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Web app

```bash
cd digital-notes-app
pip install -r requirements.txt
python app.py
```

Then open http://127.0.0.1:5000 in your browser. The web app covers the
same features as the command line: add notes with a category, list them
with a category filter and keyword search, view one note, edit and delete
notes. Set the `PORT` environment variable to run on a different port.

## Tests

```bash
pip install -r requirements-dev.txt
pytest
```

The tests in `tests/` cover the service layer in `main.py`: adding,
listing, viewing, editing, deleting and searching notes, validation
errors, and corrupted data files.

## Architecture

- `main.py` — the service layer: note rules, validation and storage
  (typed functions, `NoteError` on bad input). The `cmd_*` functions
  at the bottom are thin command-line wrappers around it.
- `app.py` — the Flask web UI: thin routes that validate HTTP input
  and call the service. No note rules live in the routes.
- `templates/` + `static/` — the web pages and the shared design
  system (same layout, colors and components as the other projects).
- `notes.json` — the data file (created on first use).

## Run

```bash
cd digital-notes-app
python3 main.py --help
```

## Commands

```bash
# Add a note (category defaults to "general")
python3 main.py add "Shopping list" "Milk, eggs, bread" --category personal
python3 main.py add "Meeting notes" "Discuss Q1 roadmap with team"

# List notes
python3 main.py list
python3 main.py list --category personal

# View, edit, delete one note
python3 main.py view 1
python3 main.py edit 1 --title "New title" --body "Updated text" --category work
python3 main.py delete 1

# Search title and body for a keyword
python3 main.py search roadmap
```

Notes get an auto-incrementing id, plus created/updated timestamps.
`edit` changes only the fields you pass.
