import pytest
from app import create_app
from app.extensions import db
from app.models import Department, Semester, Course, User, Profile

@pytest.fixture()
def app():
    app = create_app({"TESTING": True, "SECRET_KEY": "test-secret", "SQLALCHEMY_DATABASE_URI": "sqlite://", "WTF_CSRF_ENABLED": False, "RATELIMIT_ENABLED": False})
    with app.app_context():
        db.create_all()
        dept = Department(name="Computer Science")
        sem = Semester(name="3-1")
        db.session.add_all([dept, sem]); db.session.flush()
        course = Course(department_id=dept.id, code="CSE3110", title="Compiler Design", semesters=[sem])
        user = User(name="Test User", email="test@example.edu", is_verified=True)
        user.set_password("TestPassword123!")
        db.session.add_all([course, user]); db.session.flush()
        db.session.add(Profile(user_id=user.id, department_id=dept.id, semester_id=sem.id))
        db.session.commit()
    yield app
    with app.app_context():
        db.session.remove(); db.drop_all()

@pytest.fixture()
def client(app):
    return app.test_client()

@pytest.fixture()
def user(app):
    from app.models import User
    with app.app_context():
        return User.query.filter_by(email="test@example.edu").first().id
