from functools import wraps
from flask import abort, flash, redirect, request, url_for
from flask_login import current_user
from .models import QuestionHistory
from .extensions import db


def verified_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not current_user.is_authenticated:
            flash("You must log in or create an account before asking a question.", "warning")
            return redirect(url_for("auth.login", next=request.url))
        if not current_user.is_verified:
            flash("Verify your email before using this feature.", "warning")
            return redirect(url_for("auth.verify"))
        return view(*args, **kwargs)
    return wrapped


def owner_required(question):
    if question.user_id != current_user.id:
        abort(403)


def record_history(user_id, question_id, action):
    db.session.add(QuestionHistory(user_id=user_id, question_id=question_id, action=action))
