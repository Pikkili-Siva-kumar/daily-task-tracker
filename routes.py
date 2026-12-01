"""All page routes and JSON API endpoints, grouped in one Blueprint."""
from datetime import date, datetime, timedelta

from flask import Blueprint, abort, flash, jsonify, redirect, render_template, request, url_for

from models import (CATEGORIES, PRIORITIES, REPEAT_TYPES, WEEKDAYS,
                    DayNote, StepLog, Task, TaskLog, TaskStep, db)

MAX_NOTE = 10_000   # characters; guards the DB against huge pastes

bp = Blueprint("main", __name__)


# ---------------------------------------------------------------- helpers

def parse_date(value, default=None):
    """'YYYY-MM-DD' -> date, or default when missing/invalid."""
    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError):
        return default


def ensure_logs(d):
    """Return [(task, log)] for date d, sorted by start time.

    Creates the missing task_log rows for every task scheduled on d
    (this is how recurring tasks 'appear' each day), and marks unfinished
    tasks whose end time has passed as 'missed'.
    """
    existing = {log.task_id: log for log in TaskLog.query.filter_by(date=d)}
    now = datetime.now()
    pairs = []
    for task in Task.query.filter_by(is_active=True).all():
        if not task.occurs_on(d):
            continue
        log = existing.get(task.id)
        if log is None:
            log = TaskLog(task_id=task.id, date=d, status="pending")
            db.session.add(log)
        if log.status in ("pending", "in_progress") and datetime.combine(d, task.end_time) < now:
            log.status = "missed"
        pairs.append((task, log))
    db.session.commit()
    pairs.sort(key=lambda p: p[0].start_time)
    return pairs


def day_stats(d):
    """(done, total) for date d."""
    pairs = ensure_logs(d)
    return sum(1 for _, log in pairs if log.status == "done"), len(pairs)


def percent(done, total):
    return round(done * 100 / total) if total else 0


def current_streak(today):
    """Consecutive days (ending today, or yesterday if today isn't there yet)
    with >= 80% completion. Days with no tasks are skipped, not counted."""
    first = db.session.query(db.func.min(TaskLog.date)).scalar()
    if first is None:
        return 0
    streak, d = 0, today
    while d >= first:
        done, total = day_stats(d)
        if total:
            if percent(done, total) >= 80:
                streak += 1
            elif d != today:          # today is still in progress: don't break on it
                break
        d -= timedelta(days=1)
    return streak


# ---------------------------------------------------------------- dashboard

@bp.route("/")
def dashboard():
    today = date.today()
    d = parse_date(request.args.get("d"), today)
    pairs = ensure_logs(d)
    done_steps = {s.step_id for s in StepLog.query.filter_by(date=d, is_done=True)}
    done = sum(1 for _, log in pairs if log.status == "done")
    day_note = DayNote.query.filter_by(date=d).first()
    return render_template(
        "dashboard.html", d=d, today=today, pairs=pairs, done_steps=done_steps,
        journal=day_note.text if day_note else "",
        done=done, total=len(pairs), pct=percent(done, len(pairs)),
        prev_day=d - timedelta(days=1), next_day=d + timedelta(days=1),
        streak=current_streak(today),
    )


# ---------------------------------------------------------------- task CRUD

def save_task_from_form(task):
    """Validate the form into `task`. Returns an error message or None."""
    f = request.form
    title = f.get("title", "").strip()
    if not title:
        return "Title is required."
    if f.get("category") not in CATEGORIES or f.get("priority") not in PRIORITIES \
            or f.get("repeat_type") not in REPEAT_TYPES:
        return "Invalid category, priority or repeat type."
    try:
        start = datetime.strptime(f.get("start_time", ""), "%H:%M").time()
        end = datetime.strptime(f.get("end_time", ""), "%H:%M").time()
    except ValueError:
        return "Start and end time are required."
    if end <= start:
        return "End time must be after start time."

    repeat = f["repeat_type"]
    task_date = parse_date(f.get("task_date"))
    if repeat == "none" and task_date is None:
        return "Pick a date for a one-time task."
    repeat_day = f.get("repeat_day", type=int)
    if repeat == "weekly" and repeat_day not in range(7):
        return "Pick a weekday for a weekly task."

    task.title, task.category, task.priority = title, f["category"], f["priority"]
    task.start_time, task.end_time, task.repeat_type = start, end, repeat
    task.task_date = task_date if repeat == "none" else None
    task.repeat_day = repeat_day if repeat == "weekly" else None
    task.notes = f.get("notes", "").strip() or None

    # Steps: keep existing rows (so their history survives), update text/order,
    # add new ones; rows not submitted are removed by delete-orphan.
    existing = {s.id: s for s in task.steps}
    steps = []
    for sid, text in zip(f.getlist("step_id"), f.getlist("step_text")):
        text = text.strip()
        if not text:
            continue
        step = existing.pop(int(sid), None) if sid.isdigit() else None
        step = step or TaskStep()
        step.step_text, step.order_no = text, len(steps)
        steps.append(step)
    task.steps = steps
    return None


@bp.route("/task/new", methods=["GET", "POST"])
@bp.route("/task/<int:task_id>/edit", methods=["GET", "POST"])
def task_form(task_id=None):
    task = db.get_or_404(Task, task_id) if task_id else Task()
    if task_id and not task.is_active:
        abort(404)
    if request.method == "POST":
        error = save_task_from_form(task)
        if error:
            flash(error, "error")
        else:
            db.session.add(task)
            db.session.commit()
            flash("Task saved.", "success")
            return redirect(url_for("main.dashboard", d=request.args.get("d")))
    elif task_id is None:  # sensible defaults for a new task
        task.task_date = parse_date(request.args.get("d"), date.today())
    return render_template("task_form.html", task=task, categories=CATEGORIES,
                           priorities=PRIORITIES, weekdays=WEEKDAYS)


@bp.route("/task/<int:task_id>/delete", methods=["POST"])
def task_delete(task_id):
    task = db.get_or_404(Task, task_id)
    task.is_active = False      # soft delete: logs stay in the DB
    db.session.commit()
    flash(f"Deleted '{task.title}'.", "success")
    return redirect(url_for("main.dashboard", d=request.args.get("d")))


# ---------------------------------------------------------------- Phase 2: calendar & reports

@bp.route("/calendar")
def calendar():
    """Week view (Mon–Sun) with completion % per day."""
    today = date.today()
    d = parse_date(request.args.get("d"), today)
    monday = d - timedelta(days=d.weekday())
    tasks = Task.query.filter_by(is_active=True).all()
    days = []
    for i in range(7):
        day = monday + timedelta(days=i)
        if day > today:  # future: just count scheduled tasks, don't create logs
            days.append({"date": day, "total": sum(t.occurs_on(day) for t in tasks), "pct": None})
        else:
            done, total = day_stats(day)
            days.append({"date": day, "done": done, "total": total,
                         "pct": percent(done, total) if total else None})
    return render_template("calendar.html", days=days, today=today,
                           prev_week=monday - timedelta(days=7), next_week=monday + timedelta(days=7))


@bp.route("/reports")
def reports():
    today = date.today()
    last7 = [today - timedelta(days=i) for i in range(6, -1, -1)]
    line = [percent(*day_stats(d)) for d in last7]
    by_cat = dict(
        db.session.query(Task.category, db.func.count(TaskLog.id))
        .join(TaskLog).filter(TaskLog.status == "done", Task.is_active.is_(True))
        .group_by(Task.category).all()
    )
    return render_template(
        "reports.html",
        line_labels=[d.strftime("%a %d") for d in last7], line_data=line,
        cat_labels=CATEGORIES, cat_data=[by_cat.get(c, 0) for c in CATEGORIES],
    )


# ---------------------------------------------------------------- JSON API (AJAX)

def progress_json(d):
    done, total = day_stats(d)
    return {"done": done, "total": total, "pct": percent(done, total)}


@bp.route("/api/log/<int:log_id>/status", methods=["POST"])
def api_set_status(log_id):
    log = db.get_or_404(TaskLog, log_id)
    status = (request.get_json(silent=True) or {}).get("status")
    if status not in ("pending", "done", "skipped"):
        return jsonify(error="invalid status"), 400
    log.status = status
    log.completed_at = datetime.now() if status == "done" else None
    db.session.commit()
    # ensure_logs (inside progress_json) may turn 'pending' back into 'missed'
    return jsonify(**progress_json(log.date), status=log.status)


def note_from_request(field):
    """Read a note from the JSON body. Returns (text, error_response)."""
    text = (request.get_json(silent=True) or {}).get(field, "")
    if not isinstance(text, str) or len(text) > MAX_NOTE:
        return None, (jsonify(error=f"note must be text up to {MAX_NOTE} characters"), 400)
    return text.strip() or None, None


@bp.route("/api/log/<int:log_id>/note", methods=["POST"])
def api_task_note(log_id):
    """Save 'what I did today' for one task on one date (autosaved from the card)."""
    log = db.get_or_404(TaskLog, log_id)
    text, error = note_from_request("note")
    if error:
        return error
    log.note = text
    db.session.commit()
    return jsonify(ok=True)


@bp.route("/api/day-note", methods=["POST"])
def api_day_note():
    """Save the whole-day journal for a date (creates the row on first save)."""
    d = parse_date((request.get_json(silent=True) or {}).get("date"))
    if d is None:
        return jsonify(error="invalid date"), 400
    text, error = note_from_request("text")
    if error:
        return error
    note = DayNote.query.filter_by(date=d).first() or DayNote(date=d)
    note.text = text
    db.session.add(note)
    db.session.commit()
    return jsonify(ok=True)


@bp.route("/api/step/<int:step_id>/toggle", methods=["POST"])
def api_toggle_step(step_id):
    step = db.get_or_404(TaskStep, step_id)
    data = request.get_json(silent=True) or {}
    d = parse_date(data.get("date"))
    if d is None:
        return jsonify(error="invalid date"), 400
    sl = StepLog.query.filter_by(step_id=step.id, date=d).first() or StepLog(step_id=step.id, date=d)
    sl.is_done = bool(data.get("is_done"))
    db.session.add(sl)
    # ticking a step means the task has started
    log = TaskLog.query.filter_by(task_id=step.task_id, date=d).first()
    if log and sl.is_done and log.status == "pending":
        log.status = "in_progress"
    db.session.commit()
    return jsonify(ok=True, status=log.status if log else None)
