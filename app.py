from flask import Flask, render_template, request, redirect, url_for, flash
from dataclasses import dataclass, asdict
from collections import deque
from pathlib import Path
from datetime import date, datetime
from werkzeug.exceptions import HTTPException
from logging.handlers import RotatingFileHandler
import json
import logging
import os

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
LOG_DIR = BASE_DIR / "logs"
DATA_DIR.mkdir(exist_ok=True)
LOG_DIR.mkdir(exist_ok=True)

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "development-only-change-this-key")
handler = RotatingFileHandler(LOG_DIR / "library.log", maxBytes=1_000_000, backupCount=3, encoding="utf-8")
handler.setLevel(logging.INFO)
handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
if not any(isinstance(h, RotatingFileHandler) for h in app.logger.handlers):
    app.logger.addHandler(handler)
app.logger.setLevel(logging.INFO)

BOOKS_FILE = DATA_DIR / "books.json"
MEMBERS_FILE = DATA_DIR / "members.json"
LOANS_FILE = DATA_DIR / "loans.json"
RESERVATIONS_FILE = DATA_DIR / "reservations.json"
ACTIVITY_FILE = DATA_DIR / "activity.json"

@dataclass
class Book:
    book_id: str
    title: str
    author: str
    isbn: str
    publication_year: int
    category: str = "General"
    is_available: bool = True

@dataclass
class Member:
    member_id: str
    name: str
    email: str
    phone: str = ""

def read_json(path, default):
    """Safely load a JSON file; recover with a default when it is missing or invalid."""
    if not path.exists():
        return default
    try:
        with path.open("r", encoding="utf-8") as file:
            value = json.load(file)
        if not isinstance(value, type(default)):
            raise ValueError(f"Expected {type(default).__name__} in {path.name}")
        return value
    except (json.JSONDecodeError, UnicodeDecodeError, OSError, ValueError):
        app.logger.exception("Unable to read JSON file: %s", path.name)
        return default

def write_json(path, value):
    """Write via a temporary file to avoid leaving a partially-written JSON file."""
    temporary = path.with_suffix(path.suffix + ".tmp")
    try:
        with temporary.open("w", encoding="utf-8") as file:
            json.dump(value, file, indent=2, ensure_ascii=False)
        temporary.replace(path)
    except (OSError, TypeError, ValueError) as exc:
        app.logger.exception("Unable to save JSON file: %s", path.name)
        try:
            temporary.unlink(missing_ok=True)
        except OSError:
            app.logger.warning("Could not remove temporary file: %s", temporary.name)
        raise RuntimeError(f"Unable to save {path.name}. Check file permissions and data.") from exc

def load_books():
    result = {}
    for item in read_json(BOOKS_FILE, []):
        try:
            book = Book(**item)
            if book.book_id:
                result[book.book_id] = book
        except (TypeError, KeyError, ValueError):
            app.logger.exception("Skipping invalid book record")
    return result

def load_members():
    result = {}
    for item in read_json(MEMBERS_FILE, []):
        try:
            member = Member(**item)
            if member.member_id:
                result[member.member_id] = member
        except (TypeError, KeyError, ValueError):
            app.logger.exception("Skipping invalid member record")
    return result

books = load_books()
members = load_members()
loans = read_json(LOANS_FILE, [])
reservations = deque(read_json(RESERVATIONS_FILE, []))
activity = read_json(ACTIVITY_FILE, [])

def save_all():
    write_json(BOOKS_FILE, [asdict(book) for book in books.values()])
    write_json(MEMBERS_FILE, [asdict(member) for member in members.values()])
    write_json(LOANS_FILE, loans)
    write_json(RESERVATIONS_FILE, list(reservations))
    write_json(ACTIVITY_FILE, activity[:100])

def log_activity(message):
    activity.insert(0, {"message": message, "time": datetime.now().strftime("%d %b %Y, %H:%M")})
    save_all()

def linear_search(book_list, query):
    query = query.casefold()
    if not query:
        return list(book_list)
    return [book for book in book_list if query in book.title.casefold()
            or query in book.author.casefold() or query in book.isbn.casefold()
            or query in book.book_id.casefold() or query in book.category.casefold()]

def merge_sort_books(items, key=lambda item: item):
    """Stable Merge Sort: O(n log n) time and O(n) additional space."""
    if len(items) <= 1:
        return items
    middle = len(items) // 2
    left = merge_sort_books(items[:middle], key)
    right = merge_sort_books(items[middle:], key)
    merged, i, j = [], 0, 0
    while i < len(left) and j < len(right):
        if key(left[i]) <= key(right[j]):
            merged.append(left[i]); i += 1
        else:
            merged.append(right[j]); j += 1
    return merged + left[i:] + right[j:]

def binary_search(book_list, target):
    """Exact, case-insensitive title search. Sorting is included in this function."""
    ordered = merge_sort_books(list(book_list), key=lambda book: book.title.casefold())
    low, high = 0, len(ordered) - 1
    target = target.casefold()
    while low <= high:
        middle = (low + high) // 2
        title = ordered[middle].title.casefold()
        if title == target:
            return ordered[middle]
        if title < target:
            low = middle + 1
        else:
            high = middle - 1
    return None

def next_member_id():
    numbers = [int(mid[1:]) for mid in members if mid.startswith("M") and mid[1:].isdigit()]
    return f"M{max(numbers, default=0) + 1:03d}"

@app.route("/")
def dashboard():
    active = [loan for loan in loans if not loan.get("returned", False)]
    return render_template("dashboard.html", total_books=len(books),
        available=sum(book.is_available for book in books.values()),
        borrowed=len(active), total_members=len(members),
        activity=activity[:6], recent_loans=loans[:5])

@app.route("/books")
def book_list():
    query = request.args.get("q", "").strip()
    category = request.args.get("category", "").strip()
    results = linear_search(books.values(), query)
    if category:
        results = [book for book in results if book.category == category]
    return render_template("books.html", books=results, query=query,
        categories=sorted({book.category for book in books.values()}), selected_category=category)

@app.route("/books/add", methods=["GET", "POST"])
def add_book():
    if request.method == "POST":
        book_id = request.form.get("book_id", "").strip().upper()
        title = request.form.get("title", "").strip()
        author = request.form.get("author", "").strip()
        isbn = request.form.get("isbn", "").strip()
        year = request.form.get("publication_year", "").strip()
        category = request.form.get("category", "General").strip() or "General"
        try:
            if not all([book_id, title, author, isbn, year]):
                raise ValueError("Complete all required fields.")
            if book_id in books:
                raise ValueError("That Book ID already exists.")
            if any(book.isbn == isbn for book in books.values()):
                raise ValueError("That ISBN is already registered.")
            year_number = int(year)
            if not 0 <= year_number <= date.today().year:
                raise ValueError("Enter a valid publication year.")
            books[book_id] = Book(book_id, title, author, isbn, year_number, category)
            log_activity(f"Added book: {title} ({book_id})")
            flash("Book added successfully.", "success")
            return redirect(url_for("book_list"))
        except ValueError as exc:
            flash(str(exc) or "Check the submitted values.", "error")
    return render_template("book_form.html", book=None)

@app.route("/books/<book_id>")
def book_detail(book_id):
    book = books.get(book_id)
    if not book:
        flash("Book not found.", "error")
        return redirect(url_for("book_list"))
    active_loan = next((loan for loan in loans if loan.get("book_id") == book_id and not loan.get("returned")), None)
    return render_template("book_detail.html", book=book, active_loan=active_loan)

@app.route("/books/<book_id>/edit", methods=["GET", "POST"])
def edit_book(book_id):
    book = books.get(book_id)
    if not book:
        flash("Book not found.", "error")
        return redirect(url_for("book_list"))
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        author = request.form.get("author", "").strip()
        isbn = request.form.get("isbn", "").strip()
        year = request.form.get("publication_year", "").strip()
        category = request.form.get("category", "General").strip()
        try:
            year_number = int(year)
            duplicate = any(other.book_id != book_id and other.isbn == isbn for other in books.values())
            if not all([title, author, isbn, category]) or duplicate or not 0 <= year_number <= date.today().year:
                raise ValueError("Check all fields, ensure ISBN is unique and enter a valid year.")
            book.title, book.author, book.isbn = title, author, isbn
            book.publication_year, book.category = year_number, category
            log_activity(f"Updated book: {title} ({book_id})")
            flash("Book updated.", "success")
            return redirect(url_for("book_detail", book_id=book_id))
        except ValueError as exc:
            flash(str(exc) or "Enter a valid publication year.", "error")
    return render_template("book_form.html", book=book)

@app.post("/books/<book_id>/delete")
def delete_book(book_id):
    book = books.get(book_id)
    if not book:
        flash("Book not found.", "error")
    elif any(loan.get("book_id") == book_id and not loan.get("returned") for loan in loans):
        flash("Return this book before deleting it.", "error")
    else:
        title = book.title
        del books[book_id]
        log_activity(f"Deleted book: {title} ({book_id})")
        flash("Book deleted.", "success")
    return redirect(url_for("book_list"))

@app.route("/members")
def member_list():
    return render_template("members.html", members=members.values())

@app.route("/members/add", methods=["GET", "POST"])
def add_member():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        phone = request.form.get("phone", "").strip()
        if not name or not email:
            flash("Name and email are required.", "error")
        elif any(member.email.lower() == email for member in members.values()):
            flash("A member with that email already exists.", "error")
        else:
            member_id = next_member_id()
            members[member_id] = Member(member_id, name, email, phone)
            log_activity(f"Registered member: {name} ({member_id})")
            flash(f"Member registered with ID {member_id}.", "success")
            return redirect(url_for("member_list"))
    return render_template("member_form.html")

@app.route("/loans")
def loan_list():
    return render_template("loans.html", loans=loans)

@app.route("/issue", methods=["GET", "POST"])
def issue_book():
    if request.method == "POST":
        book_id = request.form.get("book_id", "").strip().upper()
        member_id = request.form.get("member_id", "").strip().upper()
        book, member = books.get(book_id), members.get(member_id)
        if not book or not member:
            flash("Choose a valid book and member.", "error")
        elif not book.is_available:
            flash("This book is already on loan.", "error")
        else:
            loan = {"loan_id": f"L{len(loans)+1:04d}", "book_id": book_id,
                "book_title": book.title, "member_id": member_id, "member_name": member.name,
                "issued_on": date.today().isoformat(), "returned_on": "", "returned": False}
            loans.insert(0, loan)
            book.is_available = False
            log_activity(f"Issued '{book.title}' to {member.name}")
            flash("Book issued successfully.", "success")
            return redirect(url_for("loan_list"))
    return render_template("issue.html", books=books.values(), members=members.values())

@app.post("/return/<loan_id>")
def return_book(loan_id):
    loan = next((item for item in loans if item.get("loan_id") == loan_id), None)
    if not loan or loan.get("returned"):
        flash("Active loan not found.", "error")
    else:
        loan["returned"], loan["returned_on"] = True, date.today().isoformat()
        if loan["book_id"] in books:
            books[loan["book_id"]].is_available = True
        log_activity(f"Returned '{loan['book_title']}' from {loan['member_name']}")
        next_request = next((item for item in reservations if item["book_id"] == loan["book_id"]), None)
        if next_request:
            reservations.remove(next_request)
            log_activity(f"Reservation queue advanced for {loan['book_title']}: {next_request['member_name']}")
        flash("Book returned successfully.", "success")
    return redirect(url_for("loan_list"))

@app.route("/search")
def search_page():
    query = request.args.get("q", "").strip()
    mode = request.args.get("mode", "linear")
    if mode not in {"linear", "binary"}:
        mode = "linear"
    results = []
    if query:
        if mode == "binary":
            found = binary_search(books.values(), query)
            results = [found] if found else []
        else:
            results = linear_search(books.values(), query)
    return render_template("search.html", query=query, mode=mode, results=results)

@app.route("/sorting")
def sorting_page():
    key_name = request.args.get("by", "title")
    key_functions = {"title": lambda book: book.title.casefold(),
                     "author": lambda book: book.author.casefold(),
                     "year": lambda book: book.publication_year}
    if key_name not in key_functions:
        key_name = "title"
    results = merge_sort_books(list(books.values()), key=key_functions[key_name])
    return render_template("sorting.html", books=results, by=key_name)

@app.route("/reservations")
def reservation_page():
    return render_template("reservations.html", reservations=list(reservations),
        books=books.values(), members=members.values())

@app.post("/reservations/add")
def add_reservation():
    book_id = request.form.get("book_id", "").strip().upper()
    member_id = request.form.get("member_id", "").strip().upper()
    book, member = books.get(book_id), members.get(member_id)
    if not book or not member:
        flash("Choose a valid book and member.", "error")
    elif any(item["book_id"] == book_id and item["member_id"] == member_id for item in reservations):
        flash("This member is already in the reservation queue.", "error")
    else:
        reservations.append({"book_id": book_id, "book_title": book.title, "member_id": member_id,
            "member_name": member.name, "reserved_on": date.today().isoformat()})
        log_activity(f"{member.name} joined the reservation queue for '{book.title}'")
        flash("Reservation added to the queue.", "success")
    return redirect(url_for("reservation_page"))

@app.route("/data-structures")
def data_structures():
    return render_template("data_structures.html")

@app.errorhandler(400)
def bad_request(error):
    return render_template("error.html", code=400, heading="Bad request",
        message="The request could not be understood. Check the submitted information."), 400

@app.errorhandler(403)
def forbidden(error):
    return render_template("error.html", code=403, heading="Access denied",
        message="You do not have permission to access this page."), 403

@app.errorhandler(404)
def not_found(error):
    return render_template("error.html", code=404, heading="Page not found",
        message="The page or record you requested could not be found."), 404

@app.errorhandler(405)
def method_not_allowed(error):
    return render_template("error.html", code=405, heading="Method not allowed",
        message="This action is not available using the requested method."), 405

@app.errorhandler(500)
def internal_server_error(error):
    original = getattr(error, "original_exception", None)
    if original:
        app.logger.error("Unhandled application exception",
            exc_info=(type(original), original, original.__traceback__))
    else:
        app.logger.error("Internal server error: %s", error)
    return render_template("error.html", code=500, heading="Something went wrong",
        message="The application encountered an unexpected error. Please try again."), 500

@app.errorhandler(Exception)
def handle_unexpected_exception(error):
    if isinstance(error, HTTPException):
        return error
    app.logger.exception("Unhandled exception during request")
    return render_template("error.html", code=500, heading="Something went wrong",
        message="The application encountered an unexpected error. Please try again."), 500

if __name__ == "__main__":
    app.run(debug=os.environ.get("FLASK_DEBUG", "1") == "1")
