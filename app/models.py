from datetime import datetime, timezone
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
from sqlalchemy import event
from sqlalchemy.orm import Session
import re
from .extensions import db, login_manager


def utcnow():
    return datetime.now(timezone.utc)

class User(UserMixin, db.Model):
    __tablename__ = "users"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(255), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    is_verified = db.Column(db.Boolean, nullable=False, default=False)
    is_deleted = db.Column(db.Boolean, nullable=False, default=False, index=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)
    profile = db.relationship("Profile", back_populates="user", uselist=False, cascade="all, delete-orphan")

    def set_password(self, password):
        self.password_hash = generate_password_hash(password, method="scrypt")

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    def public_name(self, anonymous=False):
        return "Anonymous" if anonymous or self.is_deleted else self.name

    @property
    def public_profile_available(self):
        return not self.is_deleted

class Profile(db.Model):
    __tablename__ = "profiles"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    department_id = db.Column(db.Integer, db.ForeignKey("departments.id"), nullable=False)
    semester_id = db.Column(db.Integer, db.ForeignKey("semesters.id"), nullable=False)
    bio = db.Column(db.Text, default="")
    avatar = db.Column(db.String(500))
    user = db.relationship("User", back_populates="profile")
    department = db.relationship("Department")
    semester = db.relationship("Semester")

class VerificationToken(db.Model):
    __tablename__ = "verification_tokens"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    code_hash = db.Column(db.String(255), nullable=False)
    expires_at = db.Column(db.DateTime(timezone=True), nullable=False)
    used_at = db.Column(db.DateTime(timezone=True))
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)
    user = db.relationship("User")

class Department(db.Model):
    __tablename__ = "departments"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True, nullable=False)
    courses = db.relationship("Course", back_populates="department")

course_semesters = db.Table(
    "course_semesters",
    db.Column("course_id", db.Integer, db.ForeignKey("courses.id", ondelete="CASCADE"), primary_key=True),
    db.Column("semester_id", db.Integer, db.ForeignKey("semesters.id", ondelete="CASCADE"), primary_key=True),
)

class Semester(db.Model):
    __tablename__ = "semesters"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), unique=True, nullable=False)

class Course(db.Model):
    __tablename__ = "courses"
    id = db.Column(db.Integer, primary_key=True)
    department_id = db.Column(db.Integer, db.ForeignKey("departments.id"), nullable=False)
    code = db.Column(db.String(30), nullable=False)
    title = db.Column(db.String(150), nullable=False)
    department = db.relationship("Department", back_populates="courses")
    semesters = db.relationship("Semester", secondary=course_semesters, backref=db.backref("courses", lazy="select"))
    __table_args__ = (db.UniqueConstraint("department_id", "code", name="uq_course_department_code"),)



DEPARTMENT_PREFIXES = {
    "computer science and engineering": "CSE",
    "computer science": "CSE",
    "cse": "CSE",
    "mechanical engineering": "ME",
    "me": "ME",
    "electrical and electronic engineering": "EEE",
    "electrical engineering": "EEE",
    "eee": "EEE",
    "industrial and production engineering": "IPE",
    "industrial production engineering": "IPE",
    "ipe": "IPE",
    "civil engineering": "CE",
    "ce": "CE",
    "information and communication technology": "ICT",
    "ict": "ICT",
    "english": "ENG",
    "eng": "ENG",
    "business administration": "BBA",
    "bba": "BBA",
    "dba": "BBA",
    "accounting and information systems": "AIS",
    "ais": "AIS",
    "arts and sciences": "AS",
    "arts & sciences": "AS",
    "a&s": "AS",
    "as": "AS",
}

SEMESTER_DIGITS = {
    "1-1": "11",
    "1-2": "12",
    "2-1": "21",
    "2-2": "22",
    "3-1": "31",
    "3-2": "32",
    "4-1": "41",
    "4-2": "42",
}


def department_prefix(department):
    if not department:
        return None

    return DEPARTMENT_PREFIXES.get(
        department.name.strip().casefold()
    )


def normalize_course_code(code):
    """Remove spaces and convert course codes to uppercase."""
    return re.sub(r"\s+", "", str(code or "")).upper()


def valid_course_code(code, department, semesters):
    """
    Validate course-code structure and semester digits.

    Allows shared courses such as CHEM1107, MATH1107,
    PHY1107, and HUM1107 across different departments.
    """
    if not department or not semesters:
        return False

    normalized = normalize_course_code(code)

    match = re.fullmatch(
        r"[A-Z]{2,6}(\d{2})(\d{2})",
        normalized
    )

    if not match:
        return False

    semester_digits = match.group(1)

    valid_semester_codes = {
        SEMESTER_DIGITS.get(semester.name)
        for semester in semesters
        if SEMESTER_DIGITS.get(semester.name)
    }

    return semester_digits in valid_semester_codes


def validate_course_code(code, department, semesters):
    if not department:
        raise ValueError("A department must be selected.")

    if not semesters:
        raise ValueError("At least one semester must be selected.")

    if not valid_course_code(code, department, semesters):
        valid_semesters = ", ".join(
            semester.name for semester in semesters
        )

        raise ValueError(
            "Invalid course code. The code must contain "
            "a valid semester number matching the selected "
            f"semester(s). Selected semester(s): {valid_semesters}."
        )


@event.listens_for(Session, "before_flush")
def validate_course_codes(session, flush_context, instances):
    for course in session.new.union(session.dirty):

        if not isinstance(course, Course):
            continue

        department = course.department or (
            session.get(Department, course.department_id)
            if course.department_id
            else None
        )

        semesters = list(course.semesters)

        validate_course_code(
            course.code,
            department,
            semesters
        )




@event.listens_for(Session, "before_flush")
def validate_course_codes(session, flush_context, instances):
    for course in session.new.union(session.dirty):
        if not isinstance(course, Course):
            continue
        department = course.department or (session.get(Department, course.department_id) if course.department_id else None)
        semesters = list(course.semesters)
        validate_course_code(course.code, department, semesters)

class Question(db.Model):
    __tablename__ = "questions"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    course_id = db.Column(db.Integer, db.ForeignKey("courses.id"), nullable=True, index=True)
    department_id = db.Column(db.Integer, db.ForeignKey("departments.id"), nullable=False, index=True)
    semester_id = db.Column(db.Integer, db.ForeignKey("semesters.id"), nullable=False, index=True)
    title = db.Column(db.String(200), nullable=False)
    body = db.Column(db.Text, nullable=False)
    is_anonymous = db.Column(db.Boolean, nullable=False, default=False)
    is_solved = db.Column(db.Boolean, nullable=False, default=False, index=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow, index=True)
    updated_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)
    deleted_at = db.Column(db.DateTime(timezone=True))
    author = db.relationship("User")
    course = db.relationship("Course")
    department = db.relationship("Department")
    semester = db.relationship("Semester")
    answers = db.relationship("Answer", back_populates="question", cascade="all, delete-orphan", order_by="Answer.created_at")
    comments = db.relationship("Comment", back_populates="question", cascade="all, delete-orphan")

    @property
    def answer_count(self):
        return len(self.answers)

class Answer(db.Model):
    __tablename__ = "answers"
    id = db.Column(db.Integer, primary_key=True)
    question_id = db.Column(db.Integer, db.ForeignKey("questions.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    body = db.Column(db.Text, nullable=False)
    is_anonymous = db.Column(db.Boolean, nullable=False, default=False)
    is_accepted = db.Column(db.Boolean, nullable=False, default=False, index=True)
    score = db.Column(db.Integer, nullable=False, default=0)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)
    question = db.relationship("Question", back_populates="answers")
    author = db.relationship("User")
    votes = db.relationship("Vote", back_populates="answer", cascade="all, delete-orphan")
    comments = db.relationship("Comment", back_populates="answer", cascade="all, delete-orphan")

class Comment(db.Model):
    __tablename__ = "comments"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    question_id = db.Column(db.Integer, db.ForeignKey("questions.id", ondelete="CASCADE"), nullable=True, index=True)
    answer_id = db.Column(db.Integer, db.ForeignKey("answers.id", ondelete="CASCADE"), nullable=True, index=True)
    parent_comment_id = db.Column(db.Integer, db.ForeignKey("comments.id", ondelete="CASCADE"), nullable=True)
    text = db.Column(db.String(2000), nullable=False)
    is_anonymous = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)
    author = db.relationship("User")
    question = db.relationship("Question", back_populates="comments")
    answer = db.relationship("Answer", back_populates="comments")
    parent = db.relationship("Comment", remote_side=[id], backref=db.backref("replies", cascade="all, delete-orphan"))
    __table_args__ = (
        db.CheckConstraint("(question_id IS NOT NULL AND answer_id IS NULL) OR (question_id IS NULL AND answer_id IS NOT NULL)", name="ck_comment_one_target"),
    )

class Vote(db.Model):
    __tablename__ = "votes"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    answer_id = db.Column(db.Integer, db.ForeignKey("answers.id", ondelete="CASCADE"), nullable=False)
    value = db.Column(db.SmallInteger, nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)
    answer = db.relationship("Answer", back_populates="votes")
    __table_args__ = (
        db.UniqueConstraint("user_id", "answer_id", name="uq_vote_user_answer"),
        db.CheckConstraint("value IN (-1, 1)", name="ck_vote_value"),
    )


class Follow(db.Model):
    __tablename__ = "follows"
    id = db.Column(db.Integer, primary_key=True)
    follower_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    followed_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)
    __table_args__ = (db.UniqueConstraint("follower_id", "followed_id", name="uq_follow_pair"), db.CheckConstraint("follower_id != followed_id", name="ck_follow_not_self"))

class SavedQuestion(db.Model):
    __tablename__ = "saved_questions"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    question_id = db.Column(db.Integer, db.ForeignKey("questions.id", ondelete="CASCADE"), nullable=False)
    saved_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)
    question = db.relationship("Question")
    __table_args__ = (db.UniqueConstraint("user_id", "question_id", name="uq_saved_user_question"),)

class QuestionHistory(db.Model):
    __tablename__ = "question_history"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    question_id = db.Column(db.Integer, db.ForeignKey("questions.id", ondelete="SET NULL"), nullable=True)
    action = db.Column(db.String(50), nullable=False)
    timestamp = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow, index=True)
    question = db.relationship("Question")

@login_manager.user_loader
def load_user(user_id):
    user = db.session.get(User, int(user_id))
    return user if user and not user.is_deleted else None
