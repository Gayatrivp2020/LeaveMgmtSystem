from flask import Flask, request, jsonify
from flask_cors import CORS
import sqlite3
from datetime import datetime, date

app = Flask(__name__)
CORS(app)

DB = "leave_mgmt.db"

# ---------- DB Helpers ----------
def get_db():
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    c = conn.cursor()
    c.execute("""
        CREATE TABLE IF NOT EXISTS employees (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            department TEXT NOT NULL,
            joining_date TEXT NOT NULL,          -- ISO date (YYYY-MM-DD)
            total_leaves INTEGER NOT NULL DEFAULT 20
        )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS leave_requests (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            employee_id INTEGER NOT NULL,
            start_date TEXT NOT NULL,            -- ISO date
            end_date TEXT NOT NULL,              -- ISO date
            status TEXT NOT NULL DEFAULT 'Pending', -- Pending|Approved|Rejected
            applied_on TEXT NOT NULL,            -- ISO datetime
            FOREIGN KEY(employee_id) REFERENCES employees(id)
        )
    """)
    conn.commit()
    conn.close()

init_db()

def parse_iso_date(s: str):
    try:
        return date.fromisoformat(s)
    except Exception:
        return None

def overlapping(a1, a2, b1, b2):
    # ranges [a1,a2] and [b1,b2] overlap if max(start) <= min(end)
    return max(a1, b1) <= min(a2, b2)

def approved_days_for_employee(conn, emp_id: int):
    c = conn.cursor()
    c.execute("""
        SELECT start_date, end_date
        FROM leave_requests
        WHERE employee_id = ? AND status = 'Approved'
    """, (emp_id,))
    days = 0
    for row in c.fetchall():
        s = date.fromisoformat(row["start_date"])
        e = date.fromisoformat(row["end_date"])
        days += (e - s).days + 1
    return days

# ---------- Routes ----------
@app.route("/")
def home():
    return "Leave Management System Backend Running!"

# Add employee
@app.route("/employees", methods=["POST"])
def add_employee():
    data = request.get_json(force=True, silent=True) or {}
    name = (data.get("name") or "").strip()
    email = (data.get("email") or "").strip().lower()
    dept = (data.get("department") or "").strip()
    joining = parse_iso_date(data.get("joining_date") or "")

    if not all([name, email, dept, joining]):
        return jsonify({"error": "name, email, department, joining_date (YYYY-MM-DD) are required"}), 400

    conn = get_db()
    c = conn.cursor()
    try:
        c.execute(
            "INSERT INTO employees (name, email, department, joining_date) VALUES (?,?,?,?)",
            (name, email, dept, joining.isoformat()),
        )
        emp_id = c.lastrowid
        conn.commit()
        return jsonify({"message": "Employee added successfully!", "employee_id": emp_id}), 201
    except sqlite3.IntegrityError as e:
        if "UNIQUE" in str(e):
            return jsonify({"error": "Email already exists"}), 409
        return jsonify({"error": "DB constraint failed"}), 400
    finally:
        conn.close()

# List employees
@app.route("/employees", methods=["GET"])
def list_employees():
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT id, name, email, department, joining_date, total_leaves FROM employees ORDER BY id DESC")
    rows = [dict(r) for r in c.fetchall()]
    conn.close()
    return jsonify(rows)

# Apply leave
@app.route("/leave/apply", methods=["POST"])
def apply_leave():
    data = request.get_json(force=True, silent=True) or {}
    try:
        emp_id = int(data.get("employee_id"))
    except Exception:
        return jsonify({"error": "employee_id must be an integer"}), 400
    s = parse_iso_date(data.get("start_date") or "")
    e = parse_iso_date(data.get("end_date") or "")
    if not s or not e:
        return jsonify({"error": "start_date and end_date must be YYYY-MM-DD"}), 400
    if e < s:
        return jsonify({"error": "Invalid dates: end_date is before start_date"}), 400

    # Business rules
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT id, joining_date, total_leaves FROM employees WHERE id = ?", (emp_id,))
    emp = c.fetchone()
    if not emp:
        conn.close()
        return jsonify({"error": "Employee not found"}), 404

    joining = date.fromisoformat(emp["joining_date"])
    if s < joining:
        conn.close()
        return jsonify({"error": "Cannot apply leave before joining date"}), 400

    # (Optional) prevent absurd range (e.g., > 60 days in a single request)
    max_span = 60
    span_days = (e - s).days + 1
    if span_days > max_span:
        conn.close()
        return jsonify({"error": f"Leave span too large; max {max_span} days per request"}), 400

    # Overlap check with Approved and Pending (to avoid double booking)
    c.execute("""
        SELECT start_date, end_date, status FROM leave_requests
        WHERE employee_id = ?
          AND (status = 'Approved' OR status = 'Pending')
    """, (emp_id,))
    for r in c.fetchall():
        os, oe = date.fromisoformat(r["start_date"]), date.fromisoformat(r["end_date"])
        if overlapping(s, e, os, oe):
            conn.close()
            return jsonify({"error": f"Overlapping {r['status'].lower()} leave exists"}), 400

    # Balance check (only counts approved leaves)
    total = emp["total_leaves"]
    approved_used = approved_days_for_employee(conn, emp_id)
    if approved_used + span_days > total:
        conn.close()
        return jsonify({"error": "Insufficient leave balance"}), 400

    # Insert request
    c.execute("""
        INSERT INTO leave_requests (employee_id, start_date, end_date, status, applied_on)
        VALUES (?,?,?,?,?)
    """, (emp_id, s.isoformat(), e.isoformat(), "Pending", datetime.now().isoformat()))
    conn.commit()
    conn.close()
    return jsonify({"message": "Leave request submitted (Pending approval)", "days": span_days}), 201

# Approve/Reject
@app.route("/leave/action", methods=["POST"])
def leave_action():
    data = request.get_json(force=True, silent=True) or {}
    try:
        leave_id = int(data.get("leave_id"))
    except Exception:
        return jsonify({"error": "leave_id must be an integer"}), 400
    action = (data.get("action") or "").strip().capitalize()
    if action not in ("Approve", "Reject"):
        return jsonify({"error": "action must be Approve or Reject"}), 400

    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT id, employee_id, start_date, end_date, status FROM leave_requests WHERE id = ?", (leave_id,))
    lr = c.fetchone()
    if not lr:
        conn.close()
        return jsonify({"error": "Leave request not found"}), 404
    if lr["status"] != "Pending":
        conn.close()
        return jsonify({"error": "Leave already processed"}), 400

    # On approve, re-check balance & overlaps (in case state changed)
    if action == "Approve":
        emp_id = lr["employee_id"]
        s, e = date.fromisoformat(lr["start_date"]), date.fromisoformat(lr["end_date"])
        span_days = (e - s).days + 1

        c.execute("SELECT total_leaves FROM employees WHERE id = ?", (emp_id,))
        row = c.fetchone()
        if not row:
            conn.close()
            return jsonify({"error": "Employee not found"}), 404

        total = row["total_leaves"]
        approved_used = approved_days_for_employee(conn, emp_id)
        if approved_used + span_days > total:
            conn.close()
            return jsonify({"error": "Insufficient leave balance to approve"}), 400

        # Check overlap with other approved requests (exclude this one)
        c.execute("""
            SELECT start_date, end_date FROM leave_requests
            WHERE employee_id = ? AND status = 'Approved' AND id <> ?
        """, (emp_id, leave_id))
        for r in c.fetchall():
            os, oe = date.fromisoformat(r["start_date"]), date.fromisoformat(r["end_date"])
            if overlapping(s, e, os, oe):
                conn.close()
                return jsonify({"error": "Overlaps with another approved leave"}), 400

        c.execute("UPDATE leave_requests SET status = 'Approved' WHERE id = ?", (leave_id,))
    else:
        c.execute("UPDATE leave_requests SET status = 'Rejected' WHERE id = ?", (leave_id,))

    conn.commit()
    conn.close()
    return jsonify({"message": f"Leave {action}d successfully"})

# List requests
@app.route("/leave/requests", methods=["GET"])
def list_requests():
    conn = get_db()
    c = conn.cursor()
    c.execute("""
        SELECT r.id, r.employee_id, e.name as employee_name, r.start_date, r.end_date, r.status, r.applied_on
        FROM leave_requests r
        JOIN employees e ON e.id = r.employee_id
        ORDER BY r.id DESC
    """)
    rows = [dict(r) for r in c.fetchall()]
    conn.close()
    return jsonify(rows)

# Leave balance
@app.route("/employees/<int:emp_id>/leave-balance", methods=["GET"])
def leave_balance(emp_id: int):
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT id, total_leaves FROM employees WHERE id = ?", (emp_id,))
    emp = c.fetchone()
    if not emp:
        conn.close()
        return jsonify({"error": "Employee not found"}), 404

    used = approved_days_for_employee(conn, emp_id)
    balance = emp["total_leaves"] - used
    conn.close()
    return jsonify({"employee_id": emp_id, "leave_balance": max(balance, 0)})

if __name__ == "__main__":
    app.run(debug=True)
