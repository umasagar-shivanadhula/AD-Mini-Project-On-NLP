"""Reading and writing history. Every query is limited to one user."""
from flask import current_app
from sqlalchemy.exc import SQLAlchemyError

from ..extensions import db
from ..models import AnalysisRecord

SNIPPET_CHARS = 200


def make_snippet(text, limit=SNIPPET_CHARS):
    """Collapse whitespace and cut long text to fit the snippet column."""
    flat = " ".join(text.split())
    return flat if len(flat) <= limit else flat[:limit - 1].rstrip() + "…"


def save_analysis(user, feature, text, result):
    """Save one result. A database problem is logged and never blocks the
    analysis the user asked for."""
    if not user.is_authenticated:
        return None
    record = AnalysisRecord(user_id=user.id, feature=feature,
                            input_snippet=make_snippet(text), result=result)
    try:
        db.session.add(record)
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        current_app.logger.exception("Could not save history for %s", feature)
        return None
    return record


def paginate_history(user, page, per_page):
    """Newest first."""
    query = (db.select(AnalysisRecord)
             .filter_by(user_id=user.id)
             .order_by(AnalysisRecord.created_at.desc(), AnalysisRecord.id.desc()))
    return db.paginate(query, page=page, per_page=per_page, error_out=False)


def delete_analysis(user, record_id):
    """Delete a record only if it belongs to this user."""
    query = db.select(AnalysisRecord).filter_by(id=record_id, user_id=user.id)
    record = db.session.execute(query).scalar_one_or_none()
    if record is None:
        return False
    db.session.delete(record)
    db.session.commit()
    return True
