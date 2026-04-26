# Customer Experience Gift Register System

A Flask + SQLite localhost system for managing Customer Experience gifts, inventory movement, issuing gifts, transaction audit trails, and role-based users.

## Roles

- **CX Admin**: full access, create users, activate/deactivate users, reset user passwords, manage inventory, issue gifts, export CSV.
- **CX Office**: manage inventory, issue gifts, view dashboard and transactions, export CSV. Cannot view/manage users.
- **Interns**: issue gifts and view operational records. Cannot manage users.

## Default Login Accounts

| Role | Email | Password |
|---|---|---|
| Admin | admin@cx.local | Admin123! |
| CX Office | office@cx.local | Office123! |
| Intern | intern@cx.local | Intern123! |

## How to Run Locally

1. Open the project folder in VS Code.
2. Open a terminal in the project folder.
3. Create a virtual environment:

```bash
python -m venv venv
```

4. Activate it on Windows PowerShell:

```bash
.\venv\Scripts\Activate.ps1
```

If PowerShell blocks activation, run:

```bash
Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser
```

Then activate again.

5. Install packages:

```bash
pip install -r requirements.txt
```

6. Start the app:

```bash
python app.py
```

7. Open this link in your browser:

```text
http://127.0.0.1:5000
```

## Reset Database / Reseed Demo Data

Run this command from the project folder:

```bash
python -c "from seed_data import seed; seed()"
```

## Important Files

- `app.py` - main Flask routes and system logic
- `models.py` - database tables
- `config.py` - database and app configuration
- `seed_data.py` - default users and sample inventory data
- `templates/` - HTML pages
- `static/style.css` - Old Mutual themed styling
- `instance/gift_register.db` - SQLite database for localhost demo
