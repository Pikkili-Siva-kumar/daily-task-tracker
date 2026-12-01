# ✅ Daily Task Tracker

A full-stack web app to plan your daily schedule and track whether each task actually got done.
Built with **Python Flask + SQLAlchemy + SQLite**, server-rendered Jinja2 templates and vanilla JavaScript.

🌐 **Live demo:** https://daily-task-tracker-1ail.onrender.com
*(free hosting: the first load after a quiet spell can take ~50 s while the server wakes up)*

## Features

**Phase 1**
- **Today dashboard**: today's tasks sorted by start time, with category badge, priority colour and a checklist of steps
- **AJAX updates**: tick a task or step, or press Done / Skip, and it saves via `fetch` with no page reload
- **Progress bar**: "6/8 done – 75%", updated live
- **Missed detection**: unfinished tasks whose end time has passed are highlighted red as *Missed*
- **Add / Edit / Delete** tasks, with dynamic "+ Add step / ✕" rows for the task's method/plan
- **Recurring tasks**: one-time, daily, weekdays or weekly. Opening any date auto-creates that day's log rows.
- **Date navigation**: ← Previous / Today / Next →

**Phase 2**
- **Calendar**: week view with completion % per day (green > 80%, yellow 50–80%, red < 50%)
- **Reports**: Chart.js line chart (last 7 days) and doughnut chart (completed tasks by category)
- **Streak 🔥**: consecutive days with ≥ 80% completion
- **Browser notifications** at each task's start time (while the page is open)
- **Daily work log**: a "What did you do?" note on every task card, plus a whole-day journal at the top. Both autosave as you type and are stored per date, so past days keep their notes.
- Dark mode toggle (saved in `localStorage`), mobile-responsive layout, Inter font

## Screenshots

| Dashboard | Calendar | Reports |
|-----------|----------|---------|
| ![Dashboard](docs/dashboard.png) | ![Calendar](docs/calendar.png) | ![Reports](docs/reports.png) |

*(Add your own screenshots to a `docs/` folder.)*

## Tech stack

| Layer | Tech |
|-------|------|
| Backend | Python 3, Flask, Flask-SQLAlchemy |
| Database | SQLite (switchable to MySQL/Postgres with one env var) |
| Frontend | Jinja2, HTML, CSS (custom properties for theming), vanilla JS |
| Charts | Chart.js 4 (CDN) |

## Project structure

```
task_tracker/
├── app.py            # app factory, table creation, sample seed data
├── models.py         # Task, TaskStep, TaskLog, StepLog models
├── routes.py         # pages + JSON API (Blueprint)
├── config.py         # settings from environment variables
├── test_app.py       # quick self-check (python test_app.py)
├── requirements.txt
├── static/css/style.css
├── static/js/main.js
└── templates/        # base, dashboard, task_form, calendar, reports
```

## Database design

```
tasks ──< task_steps ──< step_log      (step ticked on a date)
  └────< task_log                       (task status + work note on a date)
day_note                                (journal text, one row per date)
```

- **tasks** is the *template* (what and when it repeats). **task_log** is one row per task per date with its status (`pending / in_progress / done / skipped / missed`).
- Recurring tasks don't need pre-generated rows. When a date is opened, `ensure_logs(date)` in `routes.py` creates any missing `task_log` rows for the tasks scheduled that day.
- Deleting a task is a **soft delete** (`is_active = False`), so its history stays in the database.
- Unique constraints on `(task_id, date)` and `(step_id, date)` prevent duplicate logs.

## Run locally

```bash
cd task_tracker
python -m venv venv
venv\Scripts\activate          # Windows   (macOS/Linux: source venv/bin/activate)
pip install -r requirements.txt
python app.py                  # → http://127.0.0.1:5000
```

The first run creates `tasks.db` and seeds 6 sample tasks with a week of demo history.
Delete `tasks.db` to start fresh. Run the self-check with `python test_app.py`.

## Switch to MySQL

```bash
pip install pymysql
set DATABASE_URL=mysql+pymysql://user:password@localhost/task_tracker   # Windows
python app.py
```

No code changes are needed: tables are created automatically.

## Deploy on Render

**One click:** [![Deploy to Render](https://render.com/images/deploy-to-render-button.svg)](https://render.com/deploy?repo=https://github.com/Pikkili-Siva-kumar/daily-task-tracker)
(uses `render.yaml`; sign in to Render with GitHub, then click **Apply**.)

**Manually:**

1. Push the `task_tracker` folder to a GitHub repo.
2. On [render.com](https://render.com), choose **New → Web Service** and pick the repo.
3. Settings:
   - **Build command:** `pip install -r requirements.txt`
   - **Start command:** `gunicorn app:app`
   - **Environment variables:**
     - `SECRET_KEY`: any long random string
     - `TZ`: your timezone, e.g. `Asia/Kolkata` (otherwise "missed" is judged in UTC)
4. Deploy.

> 💾 **Data storage:** `render.yaml` also creates a free Render **PostgreSQL** database and passes it to
> the app as `DATABASE_URL`, so tasks and notes survive restarts and redeploys.
> Render's *free* Postgres expires after 30 days. Before then, upgrade it or point `DATABASE_URL`
> at another Postgres (e.g. Neon's free tier). No code changes are needed.

## Interview talking points

- **Template vs. instance pattern**: `tasks` describe the schedule and `task_log` records what happened each day, which is how recurring events stay cheap to store.
- **Lazy generation**: logs are created on demand when a date is viewed (`ensure_logs`), so no cron job is needed.
- **AJAX with progressive feedback**: small JSON endpoints, one delegated event listener, and a revert or reload on failure.
- **Portability**: only ORM-level types and the DB URL from env, so SQLite in dev and MySQL/Postgres in prod.
