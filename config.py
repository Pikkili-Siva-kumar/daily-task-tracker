"""App configuration. Values come from environment variables so the same code
runs locally (SQLite) and in production (e.g. MySQL/Postgres on Render)."""
import os

BASE_DIR = os.path.abspath(os.path.dirname(__file__))


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-secret-change-me")
    # Switch DB by setting DATABASE_URL, e.g.
    #   mysql+pymysql://user:pass@host/dbname
    # `or` (not a .get default) so an empty DATABASE_URL also falls back to SQLite
    SQLALCHEMY_DATABASE_URI = (
        os.environ.get("DATABASE_URL") or "sqlite:///" + os.path.join(BASE_DIR, "tasks.db")
    ).replace("postgres://", "postgresql://", 1)   # SQLAlchemy rejects the old 'postgres://' scheme
    SQLALCHEMY_TRACK_MODIFICATIONS = False
