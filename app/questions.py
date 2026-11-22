from flask import Blueprint, render_template, request, redirect, url_for, flash, abort
from flask_login import current_user, login_required
from sqlalchemy import or_
from flask_wtf import FlaskForm
from wtforms import StringField, TextAreaField, SelectField, BooleanField, SubmitField
from wtforms.validators import DataRequired, Length
from .extensions import db
from .models import Question, Course, Department, Semester, Answer, Comment, SavedQuestion, valid_course_code
from .utils import verified_required, owner_required, record_history

bp = Blueprint("questions", __name__)

class QuestionForm(FlaskForm):
    title = StringField("Question title", validators=[DataRequired(), Length(min=8, max=200)])
    body = TextAreaField("Describe your doubt", validators=[DataRequired(), Length(min=10, max=10000)])
    department_id = SelectField("Department", coerce=int, validators=[DataRequired()])
    semester_id = SelectField("Semester", coerce=int, validators=[DataRequired()])
    course_id = SelectField("Course", coerce=int, validators=[DataRequired()])
    is_anonymous = BooleanField("Post anonymously")
    submit = SubmitField("Publish question")

class AnswerForm(FlaskForm):
    body = TextAreaField("Your answer", validators=[DataRequired(), Length(min=5, max=10000)])
    is_anonymous = BooleanField("Answer anonymously")
    submit = SubmitField("Post answer")

class CommentForm(FlaskForm):
    text = StringField("Add a comment", validators=[DataRequired(), Length(min=2, max=2000)])
    is_anonymous = BooleanField("Comment anonymously")
    submit = SubmitField("Comment")


def populate_choices(form):
    departments = Department.query.order_by(
        Department.name
    ).all()

    semesters = Semester.query.order_by(
        Semester.id
    ).all()

    courses = Course.query.order_by(
        Course.department_id,
        Course.code
    ).all()

    form.department_id.choices = [
        (d.id, d.name) for d in departments
    ]

    form.semester_id.choices = [
        (s.id, s.name) for s in semesters
    ]

    form.course_id.choices = [
        (0, "Select a course")
    ] + [
        (c.id, f"{c.code} — {c.title}")
        for c in courses
    ]


def valid_question_course(department_id, semester_id, course_id):
    department = db.session.get(Department, department_id)
    semester = db.session.get(Semester, semester_id)
    course = db.session.get(Course, course_id)
    if not department or not semester:
        return False, "Please select a valid department and semester."
    if not course or course.department_id != department.id:
        return False, "Please choose a course belonging to the selected department."
    if semester not in course.semesters:
        return False, "This course is not offered in the selected semester."
    if not valid_course_code(course.code, department, [semester]):
        return False, "The course code does not match the selected department and semester."
    return True, ""

@bp.route("/questions/new", methods=["GET", "POST"])
@verified_required
def create_question():
    form = QuestionForm()
    populate_choices(form)
    if form.validate_on_submit():
        is_valid, message = valid_question_course(form.department_id.data, form.semester_id.data, form.course_id.data)
        if not is_valid:
            flash(message, "danger")
        else:
            question = Question(user_id=current_user.id, title=form.title.data.strip(), body=form.body.data.strip(), department_id=form.department_id.data, semester_id=form.semester_id.data, course_id=form.course_id.data, is_anonymous=form.is_anonymous.data)
            db.session.add(question)
            db.session.flush()
            record_history(current_user.id, question.id, "ASKED")
            db.session.commit()
            flash("Your question has been published.", "success")
            return redirect(url_for("questions.detail", question_id=question.id))
    return render_template("questions/form.html", form=form, heading="Ask a question")

@bp.route("/questions/<int:question_id>", methods=["GET", "POST"])
@login_required
def detail(question_id):
    question = Question.query.filter_by(id=question_id, deleted_at=None).first_or_404()
    answer_form = AnswerForm()
    comment_form = CommentForm()
    if request.method == "POST":
        if not current_user.is_authenticated or not current_user.is_verified:
            flash("Log in with a verified account to participate.", "warning")
            return redirect(url_for("auth.login"))
        if "answer_submit" in request.form and answer_form.validate_on_submit():
            answer = Answer(question_id=question.id, user_id=current_user.id, body=answer_form.body.data.strip(), is_anonymous=answer_form.is_anonymous.data)
            db.session.add(answer)
            db.session.flush()
            record_history(current_user.id, question.id, "ANSWERED")
            db.session.commit()
            flash("Answer posted.", "success")
        elif "question_comment_submit" in request.form and comment_form.validate_on_submit():
            db.session.add(Comment(user_id=current_user.id, question_id=question.id, text=comment_form.text.data.strip(), is_anonymous=comment_form.is_anonymous.data))
            record_history(current_user.id, question.id, "COMMENTED")
            db.session.commit()
            flash("Comment posted.", "success")
        return redirect(url_for("questions.detail", question_id=question.id))
    saved = current_user.is_authenticated and SavedQuestion.query.filter_by(user_id=current_user.id, question_id=question.id).first() is not None
    return render_template("questions/detail.html", question=question, answer_form=answer_form, comment_form=comment_form, saved=saved)

@bp.route("/questions/<int:question_id>/edit", methods=["GET", "POST"])
@verified_required
def edit_question(question_id):
    question = Question.query.filter_by(id=question_id, deleted_at=None).first_or_404()
    owner_required(question)
    form = QuestionForm(obj=question)
    populate_choices(form)
    if form.validate_on_submit():
        is_valid, message = valid_question_course(form.department_id.data, form.semester_id.data, form.course_id.data)
        if not is_valid:
            flash(message, "danger")
        else:
            question.title = form.title.data.strip(); question.body = form.body.data.strip()
            question.department_id = form.department_id.data; question.semester_id = form.semester_id.data
            question.course_id = form.course_id.data; question.is_anonymous = form.is_anonymous.data
            record_history(current_user.id, question.id, "EDITED_QUESTION")
            db.session.commit()
            flash("Question updated.", "success")
            return redirect(url_for("questions.detail", question_id=question.id))
    return render_template("questions/form.html", form=form, heading="Edit question")

@bp.post("/questions/<int:question_id>/delete")
@verified_required
def delete_question(question_id):
    question = Question.query.filter_by(id=question_id, deleted_at=None).first_or_404()
    owner_required(question)
    from .models import utcnow
    question.deleted_at = utcnow()
    record_history(current_user.id, question.id, "DELETED_QUESTION")
    db.session.commit()
    flash("Question deleted.", "success")
    return redirect(url_for("main.home"))

@bp.get("/search")
@login_required
def search():
    q = request.args.get("q", "").strip()
    department_id = request.args.get("department_id", type=int)
    semester_id = request.args.get("semester_id", type=int)
    course_id = request.args.get("course_id", type=int)
    invalid_filter = False
    for key, value in (("department_id", department_id), ("semester_id", semester_id), ("course_id", course_id)):
        if request.args.get(key) and value is None:
            invalid_filter = True
    if department_id and not db.session.get(Department, department_id):
        invalid_filter = True
    if semester_id and not db.session.get(Semester, semester_id):
        invalid_filter = True
    if course_id and not db.session.get(Course, course_id):
        invalid_filter = True
    if course_id and (department_id or semester_id):
        selected_course = db.session.get(Course, course_id)
        if selected_course and department_id and selected_course.department_id != department_id:
            invalid_filter = True
        if selected_course and semester_id and db.session.get(Semester, semester_id) not in selected_course.semesters:
            invalid_filter = True
    if invalid_filter:
        flash("One or more filters are invalid. Please select valid options.", "warning")
        department_id = semester_id = course_id = None
    query = Question.query.filter_by(deleted_at=None)
    if q:
        pattern = f"%{q}%"
        query = query.filter(or_(Question.title.ilike(pattern), Question.body.ilike(pattern)))
    if department_id: query = query.filter_by(department_id=department_id)
    if semester_id: query = query.filter_by(semester_id=semester_id)
    if course_id: query = query.filter_by(course_id=course_id)
    results = query.order_by(Question.created_at.desc()).paginate(page=request.args.get("page", 1, type=int), per_page=10, error_out=False)
    return render_template("search.html", results=results, q=q, departments=Department.query.all(), semesters=Semester.query.all(), courses=Course.query.all(), selected_department=department_id, selected_semester=semester_id, selected_course=course_id)
