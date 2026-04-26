from werkzeug.security import generate_password_hash
from app import create_app
from models import db, User, GiftItem

def seed():
    app = create_app()
    with app.app_context():
        db.drop_all()
        db.create_all()

        users = [
            User(
                full_name="CX Admin",
                email="admin@cx.local",
                password_hash=generate_password_hash("Admin123!"),
                role="cx-admin",
                status="active",
            ),
            User(
                full_name="CX Office",
                email="office@cx.local",
                password_hash=generate_password_hash("Office123!"),
                role="cx-office",
                status="active",
            ),
            User(
                full_name="Intern One",
                email="intern@cx.local",
                password_hash=generate_password_hash("Intern123!"),
                role="interns",
                status="active",
            ),
        ]
        db.session.add_all(users)
        db.session.flush()

        items = [
            GiftItem(name="Executive Pen Set", sku="PEN-001", description="Premium engraved pen set.", quantity=42, unit="set"),
            GiftItem(name="Branded Hoodie (L)", sku="CLO-002", description="Company branded hoodie.", quantity=2, unit="item"),
            GiftItem(name="Ceramic Mug", sku="MUG-003", description="Logo printed ceramic mug.", quantity=150, unit="item"),
            GiftItem(name="Leather Notebook", sku="NB-005", description="Genuine leather-bound notebook.", quantity=0, unit="item"),
        ]
        db.session.add_all(items)
        db.session.commit()

        print("Seed complete!")