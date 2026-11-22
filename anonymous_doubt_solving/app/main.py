from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import current_user, login_required
from flask_wtf import FlaskForm
from wtforms import StringField, TextAreaField, SelectField, SubmitField
from wtforms.validators import DataRequired, Length, Optional, Regexp
from .extensions import db
from .models import Question, Department, Semester, Course, Profile, SavedQuestion, QuestionHistory, User, Follow

bp = Blueprint("main", __name__)

class ProfileForm(FlaskForm):
    name = StringField("Full name", validators=[DataRequired(), Length(min=2, max=100), Regexp(r"^[A-Za-z]+(?:[ ]+[A-Za-z]+)*$")])
    bio = TextAreaField("About me", validators=[Optional(), Length(max=1000)])
    department_id = SelectField("Department", coerce=int, validators=[DataRequired()])
    semester_id = SelectField("Semester", coerce=int, validators=[DataRequired()])
    submit = SubmitField("Save profile")

@bp.get("/")
def home():
    page = request.args.get("page", 1, type=int)
    department_id = request.args.get("department_id", type=int)
    semester_id = request.args.get("semester_id", type=int)
    invalid = False
    for key, value, model in (("department_id", department_id, Department), ("semester_id", semester_id, Semester)):
        if request.args.get(key) and value is None:
            invalid = True
        if value and not db.session.get(model, value):
            invalid = True
    if invalid:
        flash("Invalid department or semester filter. Please choose a valid option.", "warning")
        department_id = semester_id = None
    query = Question.query.filter_by(deleted_at=None)
    if department_id:
        query = query.filter_by(department_id=department_id)
    if semester_id:
        query = query.filter_by(semester_id=semester_id)
    questions = query.order_by(Question.created_at.desc()).paginate(page=page, per_page=10, error_out=False)
    return render_template("home.html", questions=questions, departments=Department.query.order_by(Department.name).all(), semesters=Semester.query.order_by(Semester.id).all(), selected_department=department_id, selected_semester=semester_id)

@bp.get("/profile")
@login_required
def profile():
    return render_template("profile.html", profile=current_user.profile)

@bp.route("/profile/edit", methods=["GET", "POST"])
@login_required
def edit_profile():
    form = ProfileForm(obj=current_user.profile)
    if request.method == "GET":
        form.name.data = current_user.name
    form.department_id.choices = [(d.id, d.name) for d in Department.query.order_by(Department.name).all()]
    form.semester_id.choices = [(s.id, s.name) for s in Semester.query.order_by(Semester.id).all()]
    if form.validate_on_submit():
        current_user.name = form.name.data.strip()
        current_user.profile.bio = form.bio.data or ""
        current_user.profile.department_id = form.department_id.data
        current_user.profile.semester_id = form.semester_id.data
        db.session.commit()
        flash("Profile updated.", "success")
        return redirect(url_for("main.profile"))
    return render_template("auth/edit_profile.html", form=form)

@bp.get("/saved")
@login_required
def saved():
    items = SavedQuestion.query.join(Question, SavedQuestion.question_id == Question.id).filter(SavedQuestion.user_id == current_user.id, Question.deleted_at.is_(None)).order_by(SavedQuestion.saved_at.desc()).all()
    return render_template("saved.html", items=items)

@bp.get("/history")
@login_required
def history():
    items = QuestionHistory.query.filter_by(user_id=current_user.id).order_by(QuestionHistory.timestamp.desc()).limit(100).all()
    return render_template("history.html", items=items)

@bp.get("/users/<int:user_id>")
def public_profile(user_id):
    user = User.query.filter_by(id=user_id, is_deleted=False).first_or_404()
    followed = current_user.is_authenticated and Follow.query.filter_by(follower_id=current_user.id, followed_id=user.id).first() is not None
    follower_count = Follow.query.filter_by(followed_id=user.id).count()
    return render_template("public_profile.html", user=user, followed=followed, follower_count=follower_count)
