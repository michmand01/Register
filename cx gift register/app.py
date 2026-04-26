import os
from datetime import datetime
from functools import wraps

from flask import (
    Flask, render_template, request, redirect, url_for, session, flash, send_file
)
from werkzeug.security import check_password_hash, generate_password_hash

from config import Config
from models import db, User, GiftItem, Transaction


ROLE_PERMISSIONS = {
    "cx-admin": {
        "dashboard": True,
        "inventory_view": True,
        "inventory_manage": True,
        "issue_gifts": True,
        "users_view": True,
        "users_manage": True,
        "export_csv": True,
    },
    "cx-office": {
        "dashboard": True,
        "inventory_view": True,
        "inventory_manage": True,
        "issue_gifts": True,
        "users_view": True,
        "users_manage": True,
        "export_csv": True,
    },
    "interns": {
        "dashboard": True,
        "inventory_view": True,
        "inventory_manage": False,
        "issue_gifts": True,
        "users_view": False,
        "users_manage": False,
        "export_csv": False,
    }
}


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)
    db.init_app(app)

    with app.app_context():
        db.create_all()

    return app


app = create_app()


def current_user():
    uid = session.get("user_id")
    if not uid:
        return None
    return User.query.get(uid)


def permission_required(permission_key):
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            u = current_user()
            if not u:
                return redirect(url_for("login"))

            perms = ROLE_PERMISSIONS.get(u.role, {})
            if not perms.get(permission_key, False):
                flash("You do not have permission for this action.", "danger")
                return redirect(url_for("dashboard"))
            return fn(*args, **kwargs)
        return wrapper
    return decorator


@app.route("/")
def root():
    if current_user():
        return redirect(url_for("dashboard"))
    return redirect(url_for("login"))


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "GET":
        return render_template("login.html")

    email = (request.form.get("email") or "").strip().lower()
    password = request.form.get("password") or ""

    u = User.query.filter_by(email=email).first()
    if not u or u.status != "active":
        flash("Invalid credentials.", "danger")
        return redirect(url_for("login"))

    if not check_password_hash(u.password_hash, password):
        flash("Invalid credentials.", "danger")
        return redirect(url_for("login"))

    session["user_id"] = u.id
    u.last_login_at = datetime.utcnow()
    db.session.commit()

    return redirect(url_for("dashboard"))


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


@app.route("/dashboard")
@permission_required("dashboard")
def dashboard():
    u = current_user()

    gifts = GiftItem.query.all()
    total_items = sum(g.quantity for g in gifts)
    low_stock = sum(1 for g in gifts if 0 < g.quantity < 25)
    out_stock = sum(1 for g in gifts if g.quantity <= 0)
    in_stock_items = sum(1 for g in gifts if g.quantity > 0)
    inventory_health = int(in_stock_items / len(gifts) * 100) if gifts else 100

    issued_transactions = Transaction.query.filter_by(action="TAKE").all()
    total_issued = len(issued_transactions)
    avg_issue_qty = int(sum(abs(t.delta) for t in issued_transactions) / total_issued) if total_issued else 0
    total_adds = Transaction.query.filter_by(action="ADD").count()

    recent_tx = (
        Transaction.query
        .order_by(Transaction.created_at.desc())
        .limit(8)
        .all()
    )

    return render_template(
        "dashboard.html",
        user=u,
        total_items=total_items,
        low_stock=low_stock,
        out_stock=out_stock,
        inventory_health=inventory_health,
        total_issued=total_issued,
        avg_issue_qty=avg_issue_qty,
        total_adds=total_adds,
        recent_tx=recent_tx
    )


@app.route("/inventory")
@permission_required("inventory_view")
def inventory():
    q = (request.args.get("q") or "").strip().lower()
    status_filter = request.args.get("status")  # all/low/out

    query = GiftItem.query

    if q:
        query = query.filter(
            (GiftItem.name.ilike(f"%{q}%")) |
            (GiftItem.sku.ilike(f"%{q}%")) |
            (GiftItem.description.ilike(f"%{q}%"))
        )

    if status_filter == "low":
        query = query.filter(GiftItem.quantity > 0, GiftItem.quantity < 25)
    elif status_filter == "out":
        query = query.filter(GiftItem.quantity <= 0)

    items = query.order_by(GiftItem.quantity.asc()).all()

    return render_template("inventory.html", user=current_user(), items=items)


@app.route("/inventory/add", methods=["POST"])
@permission_required("inventory_manage")
def inventory_add():
    name = (request.form.get("name") or "").strip()
    sku = (request.form.get("sku") or "").strip()
    description = (request.form.get("description") or "").strip()
    quantity = int(request.form.get("quantity") or 0)
    unit = (request.form.get("unit") or "item").strip() or "item"

    if not name or not sku:
        flash("Name and SKU are required.", "danger")
        return redirect(url_for("inventory"))

    existing = GiftItem.query.filter_by(sku=sku).first()
    if existing:
        flash("SKU already exists. Use Edit/Restock instead.", "danger")
        return redirect(url_for("inventory"))

    item = GiftItem(
        name=name, sku=sku, description=description if description else None,
        quantity=quantity, unit=unit, created_by_user_id=current_user().id
    )
    db.session.add(item)
    db.session.commit()

    # Audit transaction
    if quantity > 0:
        tx = Transaction(
            action="ADD",
            gift_item_id=item.id,
            gift_item_name_snapshot=item.name,
            delta=quantity,
            recipient_name=None,
            reason="New item added",
            performed_by_user_id=current_user().id,
            performed_by_name_snapshot=current_user().full_name
        )
        db.session.add(tx)
        db.session.commit()

    flash("Inventory item added.", "success")
    return redirect(url_for("inventory"))


@app.route("/inventory/update/<int:item_id>", methods=["POST"])
@permission_required("inventory_manage")
def inventory_update(item_id):
    item = GiftItem.query.get_or_404(item_id)

    # Update basic fields
    item.name = (request.form.get("name") or item.name).strip()
    item.sku = (request.form.get("sku") or item.sku).strip()
    item.description = (request.form.get("description") or "").strip() or None
    item.unit = (request.form.get("unit") or item.unit).strip() or item.unit

    qty = int(request.form.get("quantity") or item.quantity)
    qty_before = item.quantity
    item.quantity = qty

    db.session.commit()

    # If quantity changed, write ADD/TAKE audit snapshot
    diff = qty - qty_before
    if diff != 0:
        action = "ADD" if diff > 0 else "TAKE"
        tx = Transaction(
            action=action,
            gift_item_id=item.id,
            gift_item_name_snapshot=item.name,
            delta=diff,
            recipient_name=None if action == "ADD" else "(adjustment)",
            reason="Inventory adjustment",
            performed_by_user_id=current_user().id,
            performed_by_name_snapshot=current_user().full_name
        )
        db.session.add(tx)
        db.session.commit()

    flash("Inventory updated.", "success")
    return redirect(url_for("inventory"))


@app.route("/issue/<int:item_id>", methods=["POST"])
@permission_required("issue_gifts")
def issue(item_id):
    item = GiftItem.query.get_or_404(item_id)

    qty = int(request.form.get("quantity") or 0)
    recipient = (request.form.get("recipient_name") or "").strip()
    reason = (request.form.get("reason") or "").strip()

    if qty <= 0 or not recipient or not reason:
        flash("Please provide quantity, recipient name, and reason.", "danger")
        return redirect(url_for("inventory"))

    if item.quantity < qty:
        flash("Not enough stock for this issue.", "danger")
        return redirect(url_for("inventory"))

    item.quantity -= qty
    db.session.commit()

    tx = Transaction(
        action="TAKE",
        gift_item_id=item.id,
        gift_item_name_snapshot=item.name,
        delta=-qty,
        recipient_name=recipient,
        reason=reason,
        performed_by_user_id=current_user().id,
        performed_by_name_snapshot=current_user().full_name
    )
    db.session.add(tx)
    db.session.commit()

    flash("Gift issued successfully.", "success")
    return redirect(url_for("inventory"))


@app.route("/transactions")
@permission_required("dashboard")
def transactions():
    action_filter = request.args.get("action")  # all/add/take
    tx_query = Transaction.query

    if action_filter == "add":
        tx_query = tx_query.filter_by(action="ADD")
    elif action_filter == "take":
        tx_query = tx_query.filter_by(action="TAKE")

    txs = tx_query.order_by(Transaction.created_at.desc()).all()
    return render_template("transactions.html", user=current_user(), txs=txs)


@app.route("/transactions/export.csv")
@permission_required("export_csv")
def export_csv():
    import csv
    import io

    txs = Transaction.query.order_by(Transaction.created_at.desc()).all()

    output = io.StringIO()
    writer = csv.writer(output)

    writer.writerow([
        "Date", "Time", "Action", "GiftItem", "Delta", "Recipient", "Reason", "PerformedBy"
    ])

    for t in txs:
        writer.writerow([
            t.created_at.date().isoformat(),
            t.created_at.time().strftime("%H:%M"),
            t.action,
            t.gift_item_name_snapshot,
            t.delta,
            t.recipient_name or "",
            t.reason,
            t.performed_by_name_snapshot
        ])

    mem = io.BytesIO(output.getvalue().encode("utf-8"))
    mem.seek(0)

    return send_file(
        mem,
        mimetype="text/csv",
        as_attachment=True,
        download_name=f"transactions_{datetime.utcnow().date().isoformat()}.csv"
    )


@app.route("/users")
@permission_required("users_view")
def users_page():
    users = User.query.order_by(User.created_at.desc()).all()
    perms = ROLE_PERMISSIONS.get(current_user().role, {})
    return render_template("users.html", user=current_user(), users=users, perms=perms)


@app.route("/users/create", methods=["POST"])
@permission_required("users_manage")
def users_create():
    full_name = (request.form.get("full_name") or "").strip()
    email = (request.form.get("email") or "").strip().lower()
    role = request.form.get("role") or "interns"
    password = request.form.get("password") or ""

    if not full_name or not email or not password:
        flash("All fields are required.", "danger")
        return redirect(url_for("users_page"))

    if User.query.filter_by(email=email).first():
        flash("Email already exists.", "danger")
        return redirect(url_for("users_page"))

    pw_hash = generate_password_hash(password)

    u = User(full_name=full_name, email=email, password_hash=pw_hash, role=role, status="active")
    db.session.add(u)
    db.session.commit()

    flash("User created.", "success")
    return redirect(url_for("users_page"))


@app.route("/users/toggle/<int:user_id>", methods=["POST"])
@permission_required("users_manage")
def users_toggle(user_id):
    u = User.query.get_or_404(user_id)
    if u.id == current_user().id:
        flash("You cannot disable yourself.", "danger")
        return redirect(url_for("users_page"))

    u.status = "inactive" if u.status == "active" else "active"
    db.session.commit()

    flash("User status updated.", "success")
    return redirect(url_for("users_page"))


@app.route("/change-password", methods=["GET", "POST"])
@permission_required("dashboard")
def change_password():
    u = current_user()
    if request.method == "GET":
        return render_template("change_password.html", user=u)

    current_password = request.form.get("current_password") or ""
    new_password = request.form.get("new_password") or ""
    confirm_password = request.form.get("confirm_password") or ""

    if not check_password_hash(u.password_hash, current_password):
        flash("Current password is incorrect.", "danger")
        return redirect(url_for("change_password"))

    if len(new_password) < 8:
        flash("New password must be at least 8 characters long.", "danger")
        return redirect(url_for("change_password"))

    if new_password != confirm_password:
        flash("New passwords do not match.", "danger")
        return redirect(url_for("change_password"))

    u.password_hash = generate_password_hash(new_password)
    db.session.commit()
    flash("Password updated successfully. Please use your new password next time you log in.", "success")
    return redirect(url_for("dashboard"))


@app.route("/forgot-password", methods=["GET", "POST"])
def forgot_password():
    if request.method == "GET":
        return render_template("forgot_password.html")

    email = (request.form.get("email") or "").strip().lower()
    new_password = request.form.get("new_password") or ""
    confirm_password = request.form.get("confirm_password") or ""

    u = User.query.filter_by(email=email).first()
    if not u or u.status != "active":
        flash("No active account found with that email.", "danger")
        return redirect(url_for("forgot_password"))

    if len(new_password) < 8:
        flash("Password must be at least 8 characters long.", "danger")
        return redirect(url_for("forgot_password"))

    if new_password != confirm_password:
        flash("Passwords do not match.", "danger")
        return redirect(url_for("forgot_password"))

    u.password_hash = generate_password_hash(new_password)
    db.session.commit()
    flash("Password reset successfully. You can now log in with your new password.", "success")
    return redirect(url_for("login"))


@app.route("/users/reset-password/<int:user_id>", methods=["POST"])
@permission_required("users_manage")
def users_reset_password(user_id):
    u = User.query.get_or_404(user_id)
    new_password = request.form.get("new_password") or ""

    if len(new_password) < 8:
        flash("Temporary password must be at least 8 characters long.", "danger")
        return redirect(url_for("users_page"))

    u.password_hash = generate_password_hash(new_password)
    db.session.commit()
    flash(f"Password reset for {u.full_name}.", "success")
    return redirect(url_for("users_page"))



if __name__ == "__main__":
    app.run(debug=True)