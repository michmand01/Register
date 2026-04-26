from flask_sqlalchemy import SQLAlchemy
from datetime import datetime

db = SQLAlchemy()


class User(db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(160), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(30), nullable=False)  # cx-admin, cx-office, interns
    status = db.Column(db.String(20), default="active")  # active/inactive

    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    last_login_at = db.Column(db.DateTime, nullable=True)


class GiftItem(db.Model):
    __tablename__ = "gift_items"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    sku = db.Column(db.String(80), unique=True, nullable=False, index=True)
    description = db.Column(db.Text, nullable=True)
    quantity = db.Column(db.Integer, default=0, nullable=False)
    unit = db.Column(db.String(20), default="item")  # item/set etc.

    created_by_user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class Transaction(db.Model):
    __tablename__ = "transactions"

    id = db.Column(db.Integer, primary_key=True)
    action = db.Column(db.String(10), nullable=False)  # ADD or TAKE

    gift_item_id = db.Column(db.Integer, db.ForeignKey("gift_items.id"), nullable=False)
    gift_item_name_snapshot = db.Column(db.String(120), nullable=False)

    delta = db.Column(db.Integer, nullable=False)  # +qty for ADD, -qty for TAKE

    recipient_name = db.Column(db.String(120), nullable=True)  # only for TAKE
    reason = db.Column(db.String(120), nullable=False)

    performed_by_user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    performed_by_name_snapshot = db.Column(db.String(120), nullable=False)

    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    gift_item = db.relationship("GiftItem", lazy=True)