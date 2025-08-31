from flask import Flask, render_template, request, redirect, url_for, session, flash
import sqlite3, os, datetime

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "dev-secret-key")

DB_PATH = os.path.join(os.path.dirname(__file__), "food.db")

ORDER_STATES = ["Created", "Confirmed", "Prepared", "Dispatched", "Delivered", "Cancelled"]

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    cur = conn.cursor()
    # Create tables
    cur.executescript(
        """
        CREATE TABLE IF NOT EXISTS menu_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            category TEXT NOT NULL,
            price REAL NOT NULL,
            available INTEGER NOT NULL DEFAULT 1
        );
        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            customer_name TEXT NOT NULL,
            address TEXT NOT NULL,
            phone TEXT,
            status TEXT NOT NULL,
            created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS order_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_id INTEGER NOT NULL,
            item_id INTEGER NOT NULL,
            quantity INTEGER NOT NULL,
            price_each REAL NOT NULL,
            FOREIGN KEY(order_id) REFERENCES orders(id),
            FOREIGN KEY(item_id) REFERENCES menu_items(id)
        );
        """
    )
    conn.commit()

    # Seed menu if empty
    cur.execute("SELECT COUNT(*) AS c FROM menu_items")
    if cur.fetchone()["c"] == 0:
        sample_menu = [
            ("Margherita Pizza", "Pizza", 249.0),
            ("Farmhouse Pizza", "Pizza", 349.0),
            ("Paneer Tikka Pizza", "Pizza", 329.0),
            ("Veg Burger", "Burgers", 129.0),
            ("Aloo Tikki Burger", "Burgers", 99.0),
            ("French Fries", "Sides", 79.0),
            ("Peri Peri Fries", "Sides", 99.0),
            ("Coke 500ml", "Beverages", 49.0),
            ("Cold Coffee", "Beverages", 119.0),
            ("Brownie", "Desserts", 149.0),
        ]
        cur.executemany(
            "INSERT INTO menu_items(name, category, price) VALUES(?,?,?)",
            sample_menu,
        )
        conn.commit()
    conn.close()


def _cart():
    return session.setdefault("cart", {})

def cart_items():
    cart = _cart()
    if not cart:
        return []
    ids = list(map(int, cart.keys()))
    if not ids:
        return []
    q_marks = ",".join(["?"] * len(ids))
    conn = get_db()
    rows = conn.execute(f"SELECT * FROM menu_items WHERE id IN ({q_marks})", ids).fetchall()
    conn.close()
    items = []
    for r in rows:
        qty = int(cart.get(str(r["id"]), 0))
        items.append({
            "id": r["id"],
            "name": r["name"],
            "price": r["price"],
            "qty": qty,
            "subtotal": qty * r["price"],
        })
    return items

def cart_total():
    return sum(i["subtotal"] for i in cart_items())

@app.route("/")
def index():
    conn = get_db()
    rows = conn.execute("SELECT * FROM menu_items WHERE available=1 ORDER BY category, name").fetchall()
    conn.close()
    # group by category
    menu = {}
    for r in rows:
        menu.setdefault(r["category"], []).append(r)
    return render_template("index.html", menu=menu, cart_count=sum(_cart().values()))

@app.route("/add_to_cart", methods=["POST"])
def add_to_cart():
    item_id = request.form.get("item_id")
    qty = int(request.form.get("qty", "1"))
    cart = _cart()
    cart[item_id] = cart.get(item_id, 0) + max(1, qty)
    session["cart"] = cart
    flash("Added to cart.")
    return redirect(request.referrer or url_for("index"))

@app.route("/cart")
def view_cart():
    items = cart_items()
    total = cart_total()
    return render_template("cart.html", items=items, total=total)

@app.route("/update_cart", methods=["POST"])
def update_cart():
    cart = _cart()
    for key, val in request.form.items():
        if key.startswith("qty_"):
            item_id = key.split("_", 1)[1]
            qty = max(0, int(val or 0))
            if qty == 0:
                cart.pop(item_id, None)
            else:
                cart[item_id] = qty
    session["cart"] = cart
    flash("Cart updated.")
    return redirect(url_for("view_cart"))

@app.route("/checkout", methods=["POST"])
def checkout():
    items = cart_items()
    if not items:
        flash("Your cart is empty.")
        return redirect(url_for("index"))
    name = request.form.get("name", "").strip()
    address = request.form.get("address", "").strip()
    phone = request.form.get("phone", "").strip()
    if not name or not address:
        flash("Name and address are required.")
        return redirect(url_for("view_cart"))

    conn = get_db()
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO orders(customer_name, address, phone, status, created_at) VALUES(?,?,?,?,?)",
        (name, address, phone, "Created", datetime.datetime.utcnow().isoformat())
    )
    order_id = cur.lastrowid
    for it in items:
        cur.execute(
            "INSERT INTO order_items(order_id, item_id, quantity, price_each) VALUES(?,?,?,?)",
            (order_id, it["id"], it["qty"], it["price"])
        )
    conn.commit()
    conn.close()
    # clear cart
    session["cart"] = {}
    return redirect(url_for("order_status", order_id=order_id))

@app.route("/order/<int:order_id>")
def order_status(order_id):
    conn = get_db()
    order = conn.execute("SELECT * FROM orders WHERE id=?", (order_id,)).fetchone()
    if not order:
        conn.close()
        return render_template("order_status.html", not_found=True, order_id=order_id)
    items = conn.execute(
        """SELECT oi.quantity, oi.price_each, m.name
           FROM order_items oi JOIN menu_items m ON m.id = oi.item_id
           WHERE oi.order_id=?""",
        (order_id,)
    ).fetchall()
    conn.close()
    total = sum(r["quantity"] * r["price_each"] for r in items)
    return render_template("order_status.html", order=order, items=items, total=total, states=ORDER_STATES)

# --- Admin (demo) ---
@app.route("/admin")
def admin_home():
    conn = get_db()
    orders = conn.execute("SELECT * FROM orders ORDER BY id DESC").fetchall()
    conn.close()
    return render_template("admin.html", orders=orders, states=ORDER_STATES)

@app.route("/admin/order/<int:order_id>/status", methods=["POST"])
def admin_update_status(order_id):
    new_status = request.form.get("status")
    if new_status not in ORDER_STATES:
        flash("Invalid status")
        return redirect(url_for("admin_home"))
    conn = get_db()
    conn.execute("UPDATE orders SET status=? WHERE id=?", (new_status, order_id))
    conn.commit()
    conn.close()
    flash(f"Order #{order_id} updated to {new_status}.")
    return redirect(url_for("admin_home"))


if __name__ == "__main__":
    init_db()   # ✅ DB ready before app starts
    app.run(debug=True)
