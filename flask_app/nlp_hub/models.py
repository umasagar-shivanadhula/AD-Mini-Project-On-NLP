"""Database models."""
from datetime import datetime, timezone

from flask_login import UserMixin
from werkzeug.security import check_password_hash, generate_password_hash

from .extensions import db


def utc_now():
    """Current UTC time without tzinfo, because SQLite does not store it."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


class User(UserMixin, db.Model):
    """An account. Only a salted hash of the password is stored."""

    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(30), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)

    analyses = db.relationship("AnalysisRecord", back_populates="user",
                               cascade="all, delete-orphan", lazy="dynamic")

    @staticmethod
    def normalize_username(username):
        """Usernames are case-insensitive."""
        return username.strip().lower()

    @classmethod
    def find_by_username(cls, username):
        query = db.select(cls).filter_by(username=cls.normalize_username(username))
        return db.session.execute(query).scalar_one_or_none()

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    def __repr__(self):
        return f"<User {self.username}>"


class AnalysisRecord(db.Model):
    """One saved analysis. Keeps a snippet of the input, not the whole text."""

    __tablename__ = "analysis_records"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    feature = db.Column(db.String(50), nullable=False)
    input_snippet = db.Column(db.String(200), nullable=False)
    result = db.Column(db.JSON, nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)

    user = db.relationship("User", back_populates="analyses")
