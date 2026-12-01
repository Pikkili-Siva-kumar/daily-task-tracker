"""Database models (Flask-SQLAlchemy). Only portable column types are used,
so the same models work on SQLite, MySQL and Postgres."""
from datetime import datetime, date

from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()

CATEGORIES = ["Learning", "Job", "Content", "Personal"]
PRIORITIES = ["High", "Medium", "Low"]
REPEAT_TYPES = ["none", "daily", "weekdays", "weekly"]
STATUSES = ["pending", "in_progress", "done", "skipped", "missed"]
WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


class Task(db.Model):
    """A task template: one-time (task_date set) or recurring (repeat_type)."""
    __tablename__ = "tasks"

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    category = db.Column(db.String(20), nullable=False, default="Personal")
    priority = db.Column(db.String(10), nullable=False, default="Medium")
    start_time = db.Column(db.Time, nullable=False)
    end_time = db.Column(db.Time, nullable=False)
    repeat_type = db.Column(db.String(10), nullable=False, default="none")
    repeat_day = db.Column(db.Integer)            # 0=Monday .. 6=Sunday (weekly only)
    task_date = db.Column(db.Date)                # one-time tasks only
    notes = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.now)
    is_active = db.Column(db.Boolean, default=True)  # soft delete keeps history for reports

    steps = db.relationship("TaskStep", backref="task", order_by="TaskStep.order_no",
                            cascade="all, delete-orphan")
    logs = db.relationship("TaskLog", backref="task", cascade="all, delete-orphan")

    def occurs_on(self, d: date) -> bool:
        """Does this task belong on date d?"""
        if not self.is_active:
            return False
        if self.repeat_type == "none":
            return self.task_date == d
        if d < self.created_at.date():   # recurring tasks don't apply before they existed
            return False
        if self.repeat_type == "daily":
            return True
        if self.repeat_type == "weekdays":
            return d.weekday() < 5
        if self.repeat_type == "weekly":
            return d.weekday() == self.repeat_day
        return False


class TaskStep(db.Model):
    """One checklist step (the 'method/plan') of a task."""
    __tablename__ = "task_steps"

    id = db.Column(db.Integer, primary_key=True)
    task_id = db.Column(db.Integer, db.ForeignKey("tasks.id"), nullable=False)
    step_text = db.Column(db.String(300), nullable=False)
    order_no = db.Column(db.Integer, default=0)

    step_logs = db.relationship("StepLog", backref="step", cascade="all, delete-orphan")


class TaskLog(db.Model):
    """Status of one task on one date. One row per (task, date)."""
    __tablename__ = "task_log"
    __table_args__ = (db.UniqueConstraint("task_id", "date"),)

    id = db.Column(db.Integer, primary_key=True)
    task_id = db.Column(db.Integer, db.ForeignKey("tasks.id"), nullable=False)
    date = db.Column(db.Date, nullable=False, index=True)
    status = db.Column(db.String(20), nullable=False, default="pending")
    completed_at = db.Column(db.DateTime)
    note = db.Column(db.Text)        # "what I did today" for this task on this date


class DayNote(db.Model):
    """Free-text journal for a whole day (one row per date)."""
    __tablename__ = "day_note"

    id = db.Column(db.Integer, primary_key=True)
    date = db.Column(db.Date, nullable=False, unique=True)
    text = db.Column(db.Text)


class StepLog(db.Model):
    """Whether a step was ticked on a given date."""
    __tablename__ = "step_log"
    __table_args__ = (db.UniqueConstraint("step_id", "date"),)

    id = db.Column(db.Integer, primary_key=True)
    step_id = db.Column(db.Integer, db.ForeignKey("task_steps.id"), nullable=False)
    date = db.Column(db.Date, nullable=False)
    is_done = db.Column(db.Boolean, default=False)
