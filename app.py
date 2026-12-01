"""Entry point: builds the Flask app, creates tables and seeds sample data."""
from datetime import date, datetime, time, timedelta

from flask import Flask

from config import Config
from models import Task, TaskLog, TaskStep, db
from routes import bp


def seed():
    """Insert sample tasks (+ a week of fake history) when the DB is empty."""
    if Task.query.first():
        return
    week_ago = datetime.now() - timedelta(days=7)
    samples = [
        ("DSA Practice", "Learning", "High", time(7, 0), time(8, 30), "daily",
         ["Solve 2 LeetCode mediums", "Revise 1 pattern", "Note mistakes"]),
        ("Job Applications", "Job", "High", time(10, 0), time(11, 0), "weekdays",
         ["Find 5 relevant openings", "Tailor resume", "Apply & log in sheet"]),
        ("Python Learning", "Learning", "Medium", time(14, 0), time(15, 30), "daily",
         ["Watch 1 lesson", "Build a small exercise"]),
        ("Write LinkedIn Post", "Content", "Medium", time(18, 0), time(18, 45), "weekly",
         ["Pick topic", "Draft", "Publish"]),
        ("Evening Workout", "Personal", "Low", time(19, 0), time(20, 0), "daily", []),
        ("Mock Interview", "Job", "High", time(16, 0), time(17, 0), "none",
         ["Prepare intro", "Revise projects"]),
    ]
    for title, cat, pri, start, end, repeat, steps in samples:
        db.session.add(Task(
            title=title, category=cat, priority=pri, start_time=start, end_time=end,
            repeat_type=repeat, created_at=week_ago,
            repeat_day=date.today().weekday() if repeat == "weekly" else None,
            task_date=date.today() if repeat == "none" else None,
            steps=[TaskStep(step_text=s, order_no=i) for i, s in enumerate(steps)],
        ))
    db.session.commit()

    # Demo history (fake past days) only for local SQLite, so screenshots/charts aren't empty.
    # A real database (Postgres in production) starts clean: reports show only real work.
    if not db.engine.url.drivername.startswith("sqlite"):
        return
    from routes import ensure_logs
    for back in range(7, 0, -1):
        for i, (_, log) in enumerate(ensure_logs(date.today() - timedelta(days=back))):
            if (i + back) % 4:          # deterministic mix of done / missed
                log.status, log.completed_at = "done", datetime.now()
    db.session.commit()


def add_missing_columns():
    """Tiny migration: databases created before the notes feature lack task_log.note.
    shortcut: hand-written ALTER; switch to Flask-Migrate once schema changes get frequent."""
    cols = {c["name"] for c in db.inspect(db.engine).get_columns("task_log")}
    if "note" not in cols:
        with db.engine.begin() as conn:
            conn.execute(db.text("ALTER TABLE task_log ADD COLUMN note TEXT"))


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)
    db.init_app(app)
    app.register_blueprint(bp)
    with app.app_context():
        db.create_all()      # creates missing tables (e.g. day_note), never alters existing ones
        add_missing_columns()
        seed()
    return app


app = create_app()

if __name__ == "__main__":
    app.run(debug=True)
