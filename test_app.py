"""Quick self-check. Run: python test_app.py  (uses an in-memory DB)."""
import os
os.environ["DATABASE_URL"] = "sqlite://"

from datetime import date, datetime, time, timedelta

from app import app
from models import Task, TaskLog, db
from routes import ensure_logs

client = app.test_client()
with app.app_context():
    today = date.today()
    monday = today - timedelta(days=today.weekday())

    # recurrence rules
    t = Task(title="x", start_time=time(9), end_time=time(10), repeat_type="weekdays",
             created_at=datetime(2000, 1, 1), is_active=True)
    assert t.occurs_on(monday) and not t.occurs_on(monday + timedelta(days=5))
    t.repeat_type, t.repeat_day = "weekly", 2
    assert t.occurs_on(monday + timedelta(days=2)) and not t.occurs_on(monday)

    # dashboard auto-creates logs for seeded recurring tasks, idempotently
    assert client.get("/").status_code == 200
    n = TaskLog.query.filter_by(date=today).count()
    client.get("/")
    assert n > 0 and TaskLog.query.filter_by(date=today).count() == n

    # past unfinished tasks become 'missed'
    yesterday = [log for _, log in ensure_logs(today - timedelta(days=1))]
    assert all(l.status in ("done", "missed") for l in yesterday)

    # AJAX: status + step toggle
    log = TaskLog.query.filter_by(date=today + timedelta(days=1)).first() or \
        ensure_logs(today + timedelta(days=1))[0][1]
    r = client.post(f"/api/log/{log.id}/status", json={"status": "done"})
    assert r.status_code == 200 and r.json["status"] == "done" and r.json["done"] >= 1
    assert client.post(f"/api/log/{log.id}/status", json={"status": "bogus"}).status_code == 400
    step = log.task.steps[0]
    assert client.post(f"/api/step/{step.id}/toggle", json={"date": "nope"}).status_code == 400
    assert client.post(f"/api/step/{step.id}/toggle",
                       json={"date": log.date.isoformat(), "is_done": True}).json["ok"]

    # work notes (per task per day) and day journal
    assert client.post(f"/api/log/{log.id}/note", json={"note": " Solved Two Sum "}).json["ok"]
    db.session.refresh(log)
    assert log.note == "Solved Two Sum"
    assert client.post(f"/api/log/{log.id}/note", json={"note": "x" * 10_001}).status_code == 400
    assert client.post("/api/day-note", json={"date": "bad", "text": "hi"}).status_code == 400
    for text in ("Good day", "Better day"):      # second save updates, not duplicates
        assert client.post("/api/day-note", json={"date": today.isoformat(), "text": text}).json["ok"]
    from models import DayNote
    assert [n.text for n in DayNote.query.filter_by(date=today)] == ["Better day"]
    page = client.get("/").data.decode()
    assert "Better day" in page

    # create, edit (steps kept/added/removed), validate, delete
    form = {"title": "Read book", "category": "Personal", "priority": "Low",
            "start_time": "21:00", "end_time": "21:30", "repeat_type": "daily",
            "step_id": ["", ""], "step_text": ["Chapter 1", "Notes"]}
    assert client.post("/task/new", data=form).status_code == 302
    task = Task.query.filter_by(title="Read book").one()
    keep_id = task.steps[0].id
    form.update(step_id=[str(keep_id), ""], step_text=["Chapter 1-2", "Summary"])
    client.post(f"/task/{task.id}/edit", data=form)
    db.session.refresh(task)
    assert [s.step_text for s in task.steps] == ["Chapter 1-2", "Summary"] and task.steps[0].id == keep_id
    bad = dict(form, end_time="20:00")
    assert b"End time must be after" in client.post("/task/new", data=bad).data
    client.post(f"/task/{task.id}/delete")
    assert not db.session.get(Task, task.id).is_active

    for page in ("/calendar", "/reports", f"/?d={monday}"):
        if page.split("?")[0] in {r.rule for r in app.url_map.iter_rules()}:
            assert client.get(page).status_code == 200, page

print("all checks passed")
