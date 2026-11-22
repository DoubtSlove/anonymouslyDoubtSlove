from functools import wraps
from flask import Blueprint, jsonify, request, abort
from flask_login import current_user
from sqlalchemy import or_
from .extensions import db
from .models import Question, Answer, Department, Semester, Course, SavedQuestion, valid_course_code
from .utils import verified_required, owner_required, record_history

bp = Blueprint("api", __name__)


def api_verified_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not current_user.is_authenticated:
            return jsonify(success=False, message="Authentication required. Log in or create an account before submitting a question."), 401
        if not current_user.is_verified:
            return jsonify(success=False, message="Verify your email before submitting a question."), 403
        return view(*args, **kwargs)
    return wrapped

def question_json(q):
    return {
        "id": q.id,
        "title": q.title,
        "body": q.body,
        "author": q.author.public_name(q.is_anonymous),
        "author_profile_url": (
            None if q.is_anonymous or q.author.is_deleted
            else f"/users/{q.author.id}"
        ),
        "is_anonymous": q.is_anonymous,
        "is_solved": q.is_solved,
        "course": q.course.code if q.course else None,
        "department": q.department.name,
        "semester": q.semester.name,
        "answer_count": q.answer_count,
        "created_at": q.created_at.isoformat()
    }
@bp.get("/questions")
def list_questions():
    query = Question.query.filter_by(deleted_at=None)
    term = request.args.get("q", "").strip()
    if term:
        pattern = f"%{term}%"
        query = query.filter(or_(Question.title.ilike(pattern), Question.body.ilike(pattern)))
    for field in ("department_id", "semester_id", "course_id"):
        value = request.args.get(field, type=int)
        if value: query = query.filter(getattr(Question, field) == value)
    page = max(1, request.args.get("page", 1, type=int))
    pagination = query.order_by(Question.created_at.desc()).paginate(page=page, per_page=20, error_out=False)
    return jsonify(success=True, data=[question_json(q) for q in pagination.items], page=page, pages=pagination.pages)

@bp.get("/questions/<int:question_id>")
def get_question(question_id):
    q = Question.query.filter_by(id=question_id, deleted_at=None).first_or_404()
    data = question_json(q)
    data["answers"] = [{"id": a.id, "body": a.body, "author": a.author.public_name(a.is_anonymous), "author_profile_url": (None if a.is_anonymous or a.author.is_deleted else f"/users/{a.author.id}"), "is_anonymous": a.is_anonymous, "is_accepted": a.is_accepted, "score": a.score} for a in q.answers]
    return jsonify(success=True, data=data)

@bp.get("/departments")
def departments():
    return jsonify(success=True, data=[{"id": d.id, "name": d.name} for d in Department.query.order_by(Department.name).all()])

@bp.get("/semesters")
def semesters():
    return jsonify(success=True, data=[{"id": s.id, "name": s.name} for s in Semester.query.order_by(Semester.id).all()])

@bp.get("/courses")
def courses():
    """Return courses, optionally filtered by department and semester offering."""
    query = Course.query
    department_id = request.args.get("department_id", type=int)
    semester_id = request.args.get("semester_id", type=int)
    if request.args.get("department_id") and department_id is None:
        return jsonify(success=False, message="Department filter must be a numeric ID."), 400
    if request.args.get("semester_id") and semester_id is None:
        return jsonify(success=False, message="Semester filter must be a numeric ID."), 400
    if department_id is not None:
        if not db.session.get(Department, department_id):
            return jsonify(success=False, message="The selected department does not exist."), 400
        query = query.filter(Course.department_id == department_id)
    if semester_id is not None:
        if not db.session.get(Semester, semester_id):
            return jsonify(success=False, message="The selected semester does not exist."), 400
        query = query.join(Course.semesters).filter(Semester.id == semester_id)
    items = query.order_by(Course.department_id, Course.code, Course.title).all()
    return jsonify(success=True, data=[
        {
            "id": course.id,
            "code": course.code,
            "title": course.title,
            "department_id": course.department_id,
            "semester_ids": [semester.id for semester in course.semesters],
            "semester_names": [semester.name for semester in sorted(course.semesters, key=lambda item: item.id)],
        }
        for course in items
    ])

@bp.post("/questions")
@api_verified_required
def create_question_api():
    data = request.get_json(silent=True) or {}
    required = ("title", "body", "department_id", "semester_id", "course_id")
    if any(not data.get(k) for k in required):
        return jsonify(success=False, message="title, body, department_id, semester_id and course_id are required"), 400
    title, body = str(data["title"]).strip(), str(data["body"]).strip()
    if not 8 <= len(title) <= 200 or not 10 <= len(body) <= 10000:
        return jsonify(success=False, message="Title must be 8–200 characters and body 10–10000 characters"), 422
    department = db.session.get(Department, data["department_id"])
    semester = db.session.get(Semester, data["semester_id"])
    course = db.session.get(Course, data["course_id"])
    if not department or not semester:
        return jsonify(success=False, message="Select a valid department and semester."), 422
    if not course or course.department_id != department.id:
        return jsonify(success=False, message="Course does not belong to the selected department."), 422
    if semester not in course.semesters:
        return jsonify(success=False, message="This course is not offered in the selected semester."), 422
    if not valid_course_code(course.code, department, [semester]):
        return jsonify(success=False, message="Course code does not match the selected department and semester."), 422
    q = Question(user_id=current_user.id, title=title, body=body, department_id=data["department_id"], semester_id=data["semester_id"], course_id=data["course_id"], is_anonymous=bool(data.get("is_anonymous", False)))
    db.session.add(q); db.session.flush(); record_history(current_user.id, q.id, "ASKED"); db.session.commit()
    return jsonify(success=True, data=question_json(q)), 201

@bp.put("/questions/<int:question_id>")
@verified_required
def update_question_api(question_id):
    q = Question.query.filter_by(id=question_id, deleted_at=None).first_or_404(); owner_required(q)
    data = request.get_json(silent=True) or {}
    title, body = str(data.get("title", q.title)).strip(), str(data.get("body", q.body)).strip()
    if not 8 <= len(title) <= 200 or not 10 <= len(body) <= 10000:
        return jsonify(success=False, message="Invalid title or body length"), 422
    q.title, q.body = title, body
    q.is_anonymous = bool(data.get("is_anonymous", q.is_anonymous))
    record_history(current_user.id, q.id, "EDITED_QUESTION"); db.session.commit()
    return jsonify(success=True, data=question_json(q))
