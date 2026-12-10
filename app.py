import hmac
import os
import re
import sqlite3
from datetime import datetime, date
from functools import wraps

from flask import (Flask, render_template, request, redirect, url_for,
                   session, jsonify, flash, g, abort)

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "change-this-secret-key")
app.config["DATABASE"] = os.environ.get("DATABASE_PATH", "queue.db")
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "admin123")

# Service name -> prefix used in queue numbers (e.g. G001, B002)
SERVICES = {
    "General Enquiry": "G",
    "Billing": "B",
    "Technical Support": "T",
}

WAITING, SERVING, COMPLETED, CANCELLED = "waiting", "serving", "completed", "cancelled"


# ---------------------------------------------------------------- database
def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(app.config["DATABASE"])
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(_exc):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    db = sqlite3.connect(app.config["DATABASE"])
    db.executescript("""
        CREATE TABLE IF NOT EXISTS customers (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            queue_number TEXT NOT NULL,
            name         TEXT NOT NULL,
            phone        TEXT NOT NULL,
            service      TEXT NOT NULL,
            status       TEXT NOT NULL DEFAULT 'waiting',
            queue_date   TEXT NOT NULL,
            created_at   TEXT NOT NULL,
            called_at    TEXT,
            completed_at TEXT
        );
        CREATE INDEX IF NOT EXISTS idx_status_date ON customers (status, queue_date);
    """)
    db.commit()
    db.close()


# ---------------------------------------------------------------- helpers
def now_iso():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def today_iso():
    return date.today().isoformat()


def next_queue_number(db, service):
    """Queue numbers restart each day, per service: G001, G002, ..."""
    count = db.execute(
        "SELECT COUNT(*) FROM customers WHERE service = ? AND queue_date = ?",
        (service, today_iso()),
    ).fetchone()[0]
    return f"{SERVICES[service]}{count + 1:03d}"


def admin_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("is_admin"):
            if request.path.startswith("/api/"):
                return jsonify(error="Unauthorized"), 401
            return redirect(url_for("admin_login"))
        return view(*args, **kwargs)
    return wrapped


def fetch_ticket(ticket_id):
    return get_db().execute(
        "SELECT * FROM customers WHERE id = ?", (ticket_id,)
    ).fetchone()


# ---------------------------------------------------------------- user module
@app.route("/")
def index():
    return render_template("index.html", services=SERVICES)


@app.route("/register", methods=["POST"])
def register():
    name = request.form.get("name", "").strip()
    phone = request.form.get("phone", "").strip().replace(" ", "")
    service = request.form.get("service", "")

    errors = []
    if not 2 <= len(name) <= 60:
        errors.append("Name must be 2 to 60 characters.")
    if not re.fullmatch(r"\+?\d{7,15}", phone):
        errors.append("Enter a valid phone number (7 to 15 digits).")
    if service not in SERVICES:
        errors.append("Please choose a service.")
    if errors:
        for e in errors:
            flash(e, "error")
        return redirect(url_for("index"))

    db = get_db()
    number = next_queue_number(db, service)
    cur = db.execute(
        """INSERT INTO customers
           (queue_number, name, phone, service, status, queue_date, created_at)
           VALUES (?, ?, ?, ?, ?, ?, ?)""",
        (number, name, phone, service, WAITING, today_iso(), now_iso()),
    )
    db.commit()
    return redirect(url_for("ticket", ticket_id=cur.lastrowid))


@app.route("/ticket/<int:ticket_id>")
def ticket(ticket_id):
    row = fetch_ticket(ticket_id)
    if row is None:
        abort(404)
    return render_template("ticket.html", ticket=row)


@app.route("/api/ticket/<int:ticket_id>")
def api_ticket(ticket_id):
    row = fetch_ticket(ticket_id)
    if row is None:
        return jsonify(error="Not found"), 404

    db = get_db()
    ahead = 0
    if row["status"] == WAITING:
        ahead = db.execute(
            """SELECT COUNT(*) FROM customers
               WHERE status = ? AND queue_date = ? AND id < ?""",
            (WAITING, row["queue_date"], row["id"]),
        ).fetchone()[0]

    serving = db.execute(
        """SELECT queue_number FROM customers
           WHERE status = ? AND queue_date = ?
           ORDER BY called_at DESC LIMIT 1""",
        (SERVING, row["queue_date"]),
    ).fetchone()

    return jsonify(
        id=row["id"],
        queue_number=row["queue_number"],
        name=row["name"],
        service=row["service"],
        status=row["status"],
        ahead=ahead,
        now_serving=serving["queue_number"] if serving else None,
    )


# ---------------------------------------------------------------- admin module
@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    if request.method == "POST":
        password = request.form.get("password", "")
        if hmac.compare_digest(password, ADMIN_PASSWORD):
            session["is_admin"] = True
            return redirect(url_for("admin"))
        flash("Incorrect password.", "error")
    return render_template("admin_login.html")


@app.route("/admin/logout")
def admin_logout():
    session.pop("is_admin", None)
    return redirect(url_for("index"))


@app.route("/admin")
@admin_required
def admin():
    return render_template("admin.html")


@app.route("/api/queue")
@admin_required
def api_queue():
    db = get_db()
    today = today_iso()

    def list_by_status(status, order_sql):
        rows = db.execute(
            f"SELECT * FROM customers WHERE status = ? AND queue_date = ? ORDER BY {order_sql}",
            (status, today),
        ).fetchall()
        return [dict(r) for r in rows]

    def count(status=None):
        if status:
            sql, params = "SELECT COUNT(*) FROM customers WHERE status = ? AND queue_date = ?", (status, today)
        else:
            sql, params = "SELECT COUNT(*) FROM customers WHERE queue_date = ?", (today,)
        return db.execute(sql, params).fetchone()[0]

    return jsonify(
        serving=list_by_status(SERVING, "called_at DESC"),
        waiting=list_by_status(WAITING, "id ASC"),
        stats={
            "waiting": count(WAITING),
            "completed": count(COMPLETED),
            "cancelled": count(CANCELLED),
            "total": count(),
        },
    )


@app.route("/api/admin/next", methods=["POST"])
@admin_required
def call_next():
    """Complete the customer currently being served, then call the next waiting one."""
    db = get_db()
    today = today_iso()
    now = now_iso()

    db.execute(
        "UPDATE customers SET status = ?, completed_at = ? WHERE status = ? AND queue_date = ?",
        (COMPLETED, now, SERVING, today),
    )
    nxt = db.execute(
        "SELECT id, queue_number FROM customers WHERE status = ? AND queue_date = ? ORDER BY id LIMIT 1",
        (WAITING, today),
    ).fetchone()

    called = None
    if nxt is not None:
        db.execute(
            "UPDATE customers SET status = ?, called_at = ? WHERE id = ?",
            (SERVING, now, nxt["id"]),
        )
        called = nxt["queue_number"]
    db.commit()
    return jsonify(ok=True, called=called)


@app.route("/api/admin/tickets/<int:ticket_id>/<action>", methods=["POST"])
@admin_required
def ticket_action(ticket_id, action):
    row = fetch_ticket(ticket_id)
    if row is None:
        return jsonify(error="Ticket not found"), 404

    db = get_db()
    if action == "cancel" and row["status"] == WAITING:
        db.execute("UPDATE customers SET status = ? WHERE id = ?", (CANCELLED, ticket_id))
    elif action == "complete" and row["status"] == SERVING:
        db.execute(
            "UPDATE customers SET status = ?, completed_at = ? WHERE id = ?",
            (COMPLETED, now_iso(), ticket_id),
        )
    else:
        return jsonify(error="That action is not allowed for this ticket."), 400

    db.commit()
    return jsonify(ok=True)


# ---------------------------------------------------------------- start
init_db()

if __name__ == "__main__":
    app.run(debug=True)
