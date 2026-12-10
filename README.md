# Smart Queue

A web-based queue management system built with Python, Flask, SQLite, HTML, CSS and JavaScript.

## Features

- **Customer module:** register online, pick a service, and receive a unique queue number (e.g. `G001`).
- **Live ticket page:** customers see their status, people ahead of them, and who is being served now. It updates automatically.
- **Admin module (password protected):** call the next customer, mark service complete, cancel waiting tickets.
- **Real-time dashboard:** queue list and daily statistics refresh every 3 seconds.
- Queue numbers reset every day, per service.

## Project structure

```
smart-queue/
├── app.py                  # Flask app: routes, database, queue logic
├── requirements.txt
├── templates/
│   ├── base.html           # Shared layout and navigation
│   ├── index.html          # Customer registration
│   ├── ticket.html         # Customer live ticket page
│   ├── admin_login.html    # Admin login
│   └── admin.html          # Admin dashboard
└── static/
    ├── css/style.css
    └── js/
        ├── ticket.js       # Polls ticket status
        └── admin.js        # Polls queue and handles admin actions
```

## Run locally

Requires Python 3.9 or newer.

```bash
# 1. Go into the project folder
cd smart-queue

# 2. Create and activate a virtual environment
python -m venv venv
# Windows:  venv\Scripts\activate
# macOS/Linux:  source venv/bin/activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Start the app
python app.py
```

Open:
- Customer page: http://127.0.0.1:5000/
- Admin login: http://127.0.0.1:5000/admin/login (default password: `admin123`)

The SQLite database file `queue.db` is created automatically on first run.

## Configuration (environment variables)

| Variable        | Purpose                          | Default               |
|-----------------|----------------------------------|-----------------------|
| `SECRET_KEY`    | Signs the admin session cookie   | `change-this-secret-key` |
| `ADMIN_PASSWORD`| Admin dashboard password         | `admin123`            |
| `DATABASE_PATH` | Location of the SQLite file      | `queue.db`            |

Set these before running in any real environment, for example:

```bash
export SECRET_KEY="a-long-random-string"
export ADMIN_PASSWORD="a-strong-password"
```

## Upload to GitHub

**Option A: GitHub website (no Git needed)**
1. Go to https://github.com/new and create a repository named `smart-queue`. Do not add a README or .gitignore there.
2. Unzip the project and open the `smart-queue` folder.
3. Click **Add file → Upload files**, drag all files and folders in, and click **Commit changes**.

**Option B: Command line**
```bash
cd smart-queue
git init
git add .
git commit -m "Initial commit: Smart Queue system"
git branch -M main
git remote add origin https://github.com/<your-username>/smart-queue.git
git push -u origin main
```

## Deploy (optional)

The included `requirements.txt` contains `gunicorn`, so you can run it on a host such as Render, Railway, or PythonAnywhere with:

```bash
gunicorn app:app
```

Set `SECRET_KEY` and `ADMIN_PASSWORD` as environment variables on the host.

## Notes for production

- Add CSRF protection (for example, Flask-WTF) to the admin action forms.
- Use a stronger authentication method than a single shared password if several staff members use it.
- Move from SQLite to PostgreSQL if you expect many simultaneous counters.
- Replace polling with WebSockets (Flask-SocketIO) for instant updates, if needed.
