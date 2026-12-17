# Library Management System

A multi-page Library Management System built with **Python, Flask, HTML, CSS and JSON**. It demonstrates data structures and algorithms in a working web application. It intentionally does not use JavaScript or SQLite.

## Features
- Dashboard, recent activity and library statistics
- Add, view, edit and delete books
- Register and list members
- Issue and return books with loan history
- FIFO reservation queue
- Partial Linear Search and exact-title Binary Search
- Merge Sort by title, author or year
- JSON persistence between restarts
- Input validation, custom HTTP error pages and rotating logs
- GitHub issue and pull-request templates

## Run locally
Python 3.10+ recommended.

```powershell
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

On macOS/Linux: `source venv/bin/activate`. Then visit http://127.0.0.1:5000.

## Project structure
- `app.py` — Flask routes, data models, persistence and algorithms
- `templates/` — Jinja pages
- `static/style.css` — responsive styles
- `data/` — JSON records, created automatically
- `logs/` — rotating application logs, created automatically
- `docs/wiki/` — Wiki source pages
- `.github/ISSUE_TEMPLATE/` — GitHub issue forms
- `tests/` — algorithm unit tests

## Data structures
| Structure/algorithm | Purpose | Complexity |
|---|---|---|
| Dictionary | Books and members indexed by ID | Average O(1) lookup |
| List | Loans, activity, collections | O(n) scan |
| deque | FIFO reservation queue | O(1) append/pop at ends |
| Linear Search | Partial text matching | O(n) |
| Binary Search | Exact title lookup on sorted data | O(log n) search after sorting |
| Merge Sort | Sort by title/author/year | O(n log n) time, O(n) extra space |

Binary Search sorts a copy before searching. Therefore the complete request includes the O(n log n) sorting cost, not just O(log n) searching.

## Exception handling
- Validates required fields, duplicate IDs/ISBNs/emails, publication years and circulation state.
- Handles missing, malformed, unreadable or incorrectly-shaped JSON files, logging problems.
- Writes JSON through a temporary file and atomic replacement; write failures are logged and raised clearly.
- Custom HTTP 400, 403, 404, 405 and 500 pages. Unexpected errors are logged without exposing tracebacks to visitors.
- Rotating logs are stored in `logs/library.log`.

## Backup and restore
Open **Backup & restore** in the navigation. Create a timestamped ZIP containing all five JSON data files, download a saved archive, or restore an archive made by this application. The application validates the manifest, exact file list, upload size, expanded size, JSON shape and duplicate IDs before applying data. It creates a safety backup of current data before restoring. Upload limit is 10 MB; expanded archive limit is 20 MB. Backups are saved locally in `backups/` and excluded from Git, so copy them to another safe location.

## Tests
```bash
python -m unittest discover -s tests -v
```
Install dependencies first with `pip install -r requirements.txt`.

## GitHub Wiki and Issues
Wiki Markdown sources are in `docs/wiki/`. GitHub stores its Wiki in a separate repository, so these files must be published separately. See [Publishing the Wiki](docs/wiki/Publishing-the-Wiki.md).

Issue forms are in `.github/ISSUE_TEMPLATE/`. Commit them to the default branch to show Bug Report and Feature Request in GitHub's New Issue flow. Suggested backlog: [ISSUE_BACKLOG.md](ISSUE_BACKLOG.md).

## Limitations
Educational local app, not production-ready. JSON is not safe for concurrent multi-user writes. No authentication, permissions, fines, due-date workflow or notifications. Reservations are queued but not automatically issued. See [Known Limitations](docs/wiki/Known-Limitations.md).

## Security
Set a strong `SECRET_KEY` environment variable before deployment. Never expose Flask's debug server publicly. See [SECURITY.md](SECURITY.md).
