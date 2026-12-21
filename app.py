"""Savanna Market: Flask + MySQL + Paystack checkout.
Serves the storefront and payment API from one origin.
"""
import hashlib, hmac, json, os, re, secrets

import mysql.connector, requests
from dotenv import load_dotenv
from flask import Flask, abort, jsonify, redirect, request, send_from_directory

load_dotenv()
E = os.environ
PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
PUBLIC_ROOT = os.path.join(PROJECT_ROOT, "public")
app = Flask(__name__, static_folder=os.path.join(PUBLIC_ROOT, "static"), static_url_path="/static")
PS = "https://api.paystack.co"
COMMIT_FEE = 25  # USD commitment fee for pay-on-delivery orders

# Prices live HERE, not in the browser. Keep in sync with static/index.html.
MATS = {"Fabric": 0, "Velvet": 20, "Leather": 50}
PRODUCTS = {  # id: (price for first material, seats, available materials)
    1: (349, 3, ["Fabric", "Velvet", "Leather"]), 2: (449, 5, ["Fabric", "Velvet"]),
    3: (399, 2, ["Leather", "Fabric"]),           4: (449, 6, ["Fabric", "Leather"]),
    5: (339, 2, ["Velvet", "Fabric"]),            6: (429, 4, ["Velvet", "Leather", "Fabric"]),
    7: (499, 5, ["Leather"]),                    8: (319, 3, ["Fabric", "Velvet"]),
}
ZONES = [99, 199, 299, 499]  # USD delivery fee per zone

SCHEMA = """
CREATE TABLE IF NOT EXISTS orders (
  id INT AUTO_INCREMENT PRIMARY KEY,
  customer_name VARCHAR(120), email VARCHAR(160), address VARCHAR(255),
  zone TINYINT, items JSON, total INT NOT NULL,
  payment_type ENUM('full','deposit','cod') NOT NULL,
  amount_due_now INT NOT NULL,
  status ENUM('Pending','Paid','Failed') DEFAULT 'Pending',
  reference VARCHAR(40) UNIQUE,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
)"""


def q(sql, args=(), fetch=False):
    con = mysql.connector.connect(host=E.get("DB_HOST", "localhost"), user=E["DB_USER"],
                                  password=E["DB_PASS"], database=E["DB_NAME"])
    cur = con.cursor(dictionary=True)
    cur.execute(sql, args)
    rows = cur.fetchall() if fetch else None
    con.commit(); last = cur.lastrowid; con.close()
    return rows if fetch else last


def auth():
    return {"Authorization": "Bearer " + E["PAYSTACK_SECRET_KEY"]}


def price_order(items, zone):
    if not items or zone not in range(len(ZONES)): raise ValueError("Invalid order")
    sub, big = 0, False
    for it in items:
        price, seats, mats = PRODUCTS[int(it["id"])]
        mat, qty = it["mat"], int(it["qty"])
        if mat not in mats or not 1 <= qty <= 10: raise ValueError("Invalid item")
        sub += (price + MATS[mat] - MATS[mats[0]]) * qty
        big = big or seats >= 4
    return sub + round(ZONES[zone] * (1.25 if big else 1))


@app.get("/")
def home():
    return send_from_directory(os.path.join(PUBLIC_ROOT, "static"), "index.html")


@app.get("/images/<path:filename>")
def catalog_images(filename):
    return send_from_directory(os.path.join(PUBLIC_ROOT, "images"), filename)


@app.get("/paid/<int:oid>")
def paid(oid):  # Paystack sends the customer back here after paying
    return redirect(f"/?paid={oid}")


def payments_enabled():
    required = ("PAYSTACK_SECRET_KEY", "DB_HOST", "DB_USER", "DB_PASS", "DB_NAME", "PUBLIC_URL")
    enabled = E.get("PAYMENTS_ENABLED", "").strip().lower() in {"1", "true", "yes"}
    return enabled and all(E.get(key, "").strip() for key in required)


@app.get("/api/config")
def store_config():
    return jsonify(payments_enabled=payments_enabled())


@app.post("/api/checkout")
def checkout():
    if not payments_enabled():
        return jsonify(error="Online checkout is not enabled yet."), 503
    d = request.get_json(force=True)
    try:
        email = (d.get("email") or "").strip()
        name, addr = (d.get("name") or "").strip(), (d.get("address") or "").strip()
        if not re.fullmatch(r"\S+@\S+\.\S+", email): raise ValueError("Enter a valid email address")
        if not name or not addr: raise ValueError("Name and delivery address are required")
        ptype = d.get("payment_type")
        if ptype not in ("full", "deposit", "cod"): raise ValueError("Invalid payment type")
        zone = int(d.get("zone", -1))
        total = price_order(d.get("items"), zone)
    except (ValueError, KeyError, TypeError) as e:
        return jsonify(error=str(e) or "Invalid order"), 400

    due = COMMIT_FEE if ptype == "cod" else (total + 1) // 2 if ptype == "deposit" else total
    ref = "SOFA-" + secrets.token_hex(6)
    oid = q("""INSERT INTO orders (customer_name, email, address, zone, items, total,
               payment_type, amount_due_now, reference) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
            (name, email, addr, zone, json.dumps(d["items"]), total, ptype, due, ref))
    try:
        r = requests.post(f"{PS}/transaction/initialize", headers=auth(), timeout=25, json={
            "email": email, "amount": due * 100, "currency": "USD", "reference": ref,
            "callback_url": f"{E['PUBLIC_URL']}/paid/{oid}",
            "metadata": {"order_id": oid, "customer": name}}).json()
    except requests.RequestException:
        r = {}
    if not r.get("status"):
        q("UPDATE orders SET status='Failed' WHERE id=%s", (oid,))
        return jsonify(error=r.get("message") or "Could not start payment. Please try again."), 502
    return jsonify(order_id=oid, url=r["data"]["authorization_url"], amount_due_now=due, total=total)


def confirm_with_paystack(o):
    """Ask Paystack directly whether this order was paid (does not depend on the webhook)."""
    try:
        d = requests.get(f"{PS}/transaction/verify/{o['reference']}", headers=auth(), timeout=20).json().get("data") or {}
    except requests.RequestException:
        return
    if d.get("status") == "success" and d.get("currency") == "USD" and d.get("amount") == o["amount_due_now"] * 100:
        q("UPDATE orders SET status='Paid' WHERE id=%s AND status='Pending'", (o["id"],))
    elif d.get("status") == "failed":
        q("UPDATE orders SET status='Failed' WHERE id=%s AND status='Pending'", (o["id"],))


@app.get("/api/orders/<int:oid>")
def order_status(oid):  # polled by the page after the customer returns from Paystack
    rows = q("SELECT id, status, reference, amount_due_now FROM orders WHERE id=%s", (oid,), True)
    if not rows: return jsonify(error="Not found"), 404
    if rows[0]["status"] == "Pending": confirm_with_paystack(rows[0])
    return jsonify(status=q("SELECT status FROM orders WHERE id=%s", (oid,), True)[0]["status"])


@app.post("/api/paystack/webhook")
def webhook():
    mac = hmac.new(E["PAYSTACK_SECRET_KEY"].encode(), request.get_data(), hashlib.sha512).hexdigest()
    if not hmac.compare_digest(mac, request.headers.get("x-paystack-signature", "")): abort(401)
    ev = request.get_json(force=True)
    if ev.get("event") == "charge.success":
        d = ev["data"]
        if d.get("currency") == "USD":
            q("UPDATE orders SET status='Paid' WHERE reference=%s AND amount_due_now*100=%s AND status='Pending'",
              (d["reference"], d["amount"]))
    return "", 200


try:
    q(SCHEMA)
except Exception as e:  # DB not configured yet
    print("DB init skipped:", e)

if __name__ == "__main__":
    app.run(port=5000, debug=E.get("FLASK_DEBUG") == "1")
