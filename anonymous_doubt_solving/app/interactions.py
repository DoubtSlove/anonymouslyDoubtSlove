from flask import Blueprint, redirect, url_for, flash, request, abort
from flask_login import current_user
from flask_wtf import FlaskForm
from wtforms import StringField, BooleanField, SubmitField
from wtforms.validators import DataRequired, Length
from sqlalchemy import func
from .extensions import db
from .models import Question, Answer, Comment, Vote, SavedQuestion, QuestionHistory, User, Follow
from .utils import verified_required, owner_required, record_history

bp = Blueprint("interactions", __name__)

class ReplyForm(FlaskForm):
    text = StringField("Reply", validators=[DataRequired(), Length(min=2, max=2000)])
    is_anonymous = BooleanField("Reply anonymously")
    submit = SubmitField("Reply")

@bp.post("/answers/<int:answer_id>/vote")
@verified_required
def vote(answer_id):
    answer = Answer.query.filter_by(id=answer_id).with_for_update().first() or abort(404)
    if answer.user_id == current_user.id:
        flash("You cannot vote on your own answer.", "warning")
        return redirect(url_for("questions.detail", question_id=answer.question_id))
    value = request.form.get("value", type=int)
    if value not in (-1, 1):
        abort(400)
    existing = Vote.query.filter_by(user_id=current_user.id, answer_id=answer.id).first()
    if existing:
        if existing.value == value:
            db.session.delete(existing)
        else:
            existing.value = value
    else:
        db.session.add(Vote(user_id=current_user.id, answer_id=answer.id, value=value))
    db.session.flush()
    answer.score = db.session.query(func.coalesce(func.sum(Vote.value), 0)).filter_by(answer_id=answer.id).scalar()
    record_history(current_user.id, answer.question_id, "VOTED")
    db.session.commit()
    flash("Vote updated.", "success")
    return redirect(url_for("questions.detail", question_id=answer.question_id) + f"#answer-{answer.id}")

@bp.post("/questions/<int:question_id>/save")
@verified_required
def save_question(question_id):
    question = Question.query.filter_by(id=question_id, deleted_at=None).first_or_404()
    existing = SavedQuestion.query.filter_by(user_id=current_user.id, question_id=question.id).first()
    if existing:
        db.session.delete(existing)
        action = "UNSAVED"
        message = "Question removed from saved items."
    else:
        db.session.add(SavedQuestion(user_id=current_user.id, question_id=question.id))
        action = "SAVED"
        message = "Question saved."
    record_history(current_user.id, question.id, action)
    db.session.commit()
    flash(message, "success")
    return redirect(request.referrer or url_for("questions.detail", question_id=question.id))

@bp.post("/questions/<int:question_id>/accept/<int:answer_id>")
@verified_required
def accept_answer(question_id, answer_id):
    question = Question.query.filter_by(id=question_id, deleted_at=None).with_for_update().first_or_404()
    owner_required(question)
    answer = Answer.query.filter_by(id=answer_id, question_id=question.id).with_for_update().first_or_404()
    # Atomic logical update: one accepted answer per question.
    Answer.query.filter_by(question_id=question.id).update({Answer.is_accepted: False}, synchronize_session=False)
    answer.is_accepted = True
    question.is_solved = True
    record_history(current_user.id, question.id, "ACCEPTED_ANSWER")
    db.session.commit()
    flash("Answer accepted. The question is now solved.", "success")
    return redirect(url_for("questions.detail", question_id=question.id))

@bp.post("/answers/<int:answer_id>/comments")
@verified_required
def answer_comment(answer_id):
    answer = db.session.get(Answer, answer_id) or abort(404)
    text = request.form.get("text", "").strip()
    if not 2 <= len(text) <= 2000:
        flash("Comment must contain 2–2000 characters.", "danger")
    else:
        anonymous = request.form.get("is_anonymous") == "on"
        db.session.add(Comment(user_id=current_user.id, answer_id=answer.id, text=text, is_anonymous=anonymous))
        record_history(current_user.id, answer.question_id, "COMMENTED")
        db.session.commit()
        flash("Comment posted.", "success")
    return redirect(url_for("questions.detail", question_id=answer.question_id) + f"#answer-{answer.id}")

@bp.post("/comments/<int:comment_id>/reply")
@verified_required
def reply_comment(comment_id):
    parent = db.session.get(Comment, comment_id) or abort(404)
    text = request.form.get("text", "").strip()
    if not 2 <= len(text) <= 2000:
        flash("Reply must contain 2–2000 characters.", "danger")
    else:
        reply = Comment(user_id=current_user.id, question_id=parent.question_id, answer_id=parent.answer_id, parent_comment_id=parent.id, text=text, is_anonymous=request.form.get("is_anonymous") == "on")
        db.session.add(reply)
        qid = parent.question_id or parent.answer.question_id
        record_history(current_user.id, qid, "COMMENTED")
        db.session.commit()
        flash("Reply posted.", "success")
    qid = parent.question_id or parent.answer.question_id
    return redirect(url_for("questions.detail", question_id=qid) + f"#comment-{parent.id}")

@bp.post("/comments/<int:comment_id>/delete")
@verified_required
def delete_comment(comment_id):
    comment = db.session.get(Comment, comment_id) or abort(404)
    if comment.user_id != current_user.id:
        abort(403)
    question_id = comment.question_id or comment.answer.question_id
    db.session.delete(comment)
    db.session.commit()
    flash("Comment deleted.", "success")
    return redirect(url_for("questions.detail", question_id=question_id))

@bp.post("/account/delete")
@verified_required
def delete_account():
    confirmation = request.form.get("confirm_delete", "")
    if confirmation != "DELETE":
        flash("Type DELETE in the confirmation field to permanently delete your account.", "danger")
        return redirect(url_for("main.profile"))
    user = db.session.get(User, current_user.id)
    if not user:
        abort(404)
    # Preserve authored content and relational integrity while removing identifying data.
    user.name = "Deleted account"
    user.email = f"deleted-{user.id}@invalid.local"
    user.password_hash = __import__("secrets").token_urlsafe(48)
    user.is_verified = False
    user.is_deleted = True
    if user.profile:
        user.profile.bio = ""
        user.profile.avatar = None
    db.session.query(Follow).filter((Follow.follower_id == user.id) | (Follow.followed_id == user.id)).delete(synchronize_session=False)
    db.session.commit()
    from flask_login import logout_user
    logout_user()
    flash("Your account has been deleted and identifying profile information anonymized.", "success")
    return redirect(url_for("main.home"))

@bp.post("/users/<int:user_id>/follow")
@verified_required
def follow_user(user_id):
    target = db.session.get(User, user_id) or abort(404)
    if target.is_deleted or target.id == current_user.id:
        abort(400)
    existing = Follow.query.filter_by(follower_id=current_user.id, followed_id=target.id).first()
    if existing:
        db.session.delete(existing)
        message = "You unfollowed this user."
    else:
        db.session.add(Follow(follower_id=current_user.id, followed_id=target.id))
        message = "You are now following this user."
    db.session.commit()
    flash(message, "success")
    return redirect(url_for("main.public_profile", user_id=target.id))
