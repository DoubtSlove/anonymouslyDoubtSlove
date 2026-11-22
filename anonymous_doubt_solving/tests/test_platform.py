import pytest
from app.extensions import db
from app.models import User, Question, Course, Department, Semester, Answer, Vote, SavedQuestion


def login(client):
    return client.post("/login", data={"email": "test@example.edu", "password": "TestPassword123!"}, follow_redirects=True)


def make_question(app, user_id):
    with app.app_context():
        c = Course.query.filter_by(code="CSE3110").first()
        d = Department.query.first(); s = Semester.query.first()
        q = Question(user_id=user_id, course_id=c.id, department_id=d.id, semester_id=s.id, title="How does lexical analysis work?", body="Please explain how a lexer converts source code into tokens.", is_anonymous=True)
        db.session.add(q); db.session.commit(); return q.id


def test_home_loads(client):
    assert client.get("/").status_code == 200


def test_unauthenticated_user_is_redirected_from_question_form(client):
    response = client.get("/questions/new", follow_redirects=True)
    assert response.status_code == 200
    assert b"You must log in or create an account before asking a question." in response.data
    assert b"Create an account" in response.data


def test_unauthenticated_user_cannot_submit_question_through_ui(client):
    response = client.post("/questions/new", data={
        "title": "How does a parser work?",
        "body": "Please explain parsing in a compiler with an example.",
        "department_id": "1", "semester_id": "1", "course_id": "1"
    })
    assert response.status_code == 302
    assert "/login" in response.headers["Location"]


def test_unauthenticated_api_question_submission_returns_401(client):
    response = client.post("/api/v1/questions", json={
        "title": "How does a parser work?",
        "body": "Please explain parsing in a compiler with an example.",
        "department_id": 1, "semester_id": 1, "course_id": 1
    })
    assert response.status_code == 401
    assert response.json["success"] is False
    assert "log in or create an account" in response.json["message"].lower()


def test_verified_user_can_create_question(client, app, user):
    login(client)
    with app.app_context():
        c = Course.query.filter_by(code="CSE3110").first(); d = Department.query.first(); s = Semester.query.first()
        ids = (c.id, d.id, s.id)
    response = client.post("/api/v1/questions", json={"title":"How does a parser work?", "body":"Please explain parsing in a compiler with a simple example.", "course_id":ids[0], "department_id":ids[1], "semester_id":ids[2], "is_anonymous":True})
    assert response.status_code == 201
    assert response.json["data"]["author"] == "Anonymous"
    assert response.json["data"]["is_anonymous"] is True
    with app.app_context():
        question = db.session.get(Question, response.json["data"]["id"])
        assert question.user_id == user


def test_authenticated_question_shows_author_by_default(client, app, user):
    login(client)
    with app.app_context():
        c = Course.query.filter_by(code="CSE3110").first(); d = Department.query.first(); s = Semester.query.first()
        ids = (c.id, d.id, s.id)
    response = client.post("/api/v1/questions", json={
        "title": "How does a parser work?",
        "body": "Please explain parsing in a compiler with a simple example.",
        "course_id": ids[0], "department_id": ids[1], "semester_id": ids[2]
    })
    assert response.status_code == 201
    assert response.json["data"]["author"] == "Test User"
    assert response.json["data"]["is_anonymous"] is False
    with app.app_context():
        question = db.session.get(Question, response.json["data"]["id"])
        assert question.user_id == user


def test_anonymous_author_hidden_in_public_api(client, app, user):
    qid = make_question(app, user)
    data = client.get(f"/api/v1/questions/{qid}").json["data"]
    assert data["author"] == "Anonymous"
    assert "user_id" not in data


def test_owner_can_accept_answer_and_solve_question(client, app, user):
    qid = make_question(app, user)
    with app.app_context():
        answer = Answer(question_id=qid, user_id=user, body="A lexer produces tokens.")
        db.session.add(answer); db.session.commit(); aid = answer.id
    login(client)
    response = client.post(f"/questions/{qid}/accept/{aid}", follow_redirects=True)
    assert response.status_code == 200
    with app.app_context():
        q = db.session.get(Question, qid); a = db.session.get(Answer, aid)
        assert q.is_solved is True and a.is_accepted is True


def test_vote_constraint_and_score(client, app, user):
    qid = make_question(app, user)
    with app.app_context():
        other = User(name="Other", email="other@example.edu", is_verified=True); other.set_password("OtherPassword123!")
        db.session.add(other); db.session.flush()
        answer = Answer(question_id=qid, user_id=other.id, body="An answer with useful detail.")
        db.session.add(answer); db.session.commit(); aid = answer.id
    login(client)
    client.post(f"/answers/{aid}/vote", data={"value":"1"})
    with app.app_context():
        assert db.session.get(Answer, aid).score == 1


def test_search_filters_questions(client, app, user):
    login(client)
    make_question(app, user)

    response = client.get("/search?q=lexical")

    assert response.status_code == 200
    assert b"lexical analysis" in response.data.lower()


def test_registration_verification_flow(client, app, capsys):
    with app.app_context():
        department = Department.query.first().id
        semester = Semester.query.first().id
    response = client.post("/register", data={
        "name": "New Student", "email": "new@example.edu",
        "department_id": str(department), "semester_id": str(semester),
        "password": "NewStudentPass123!", "confirm": "NewStudentPass123!"
    }, follow_redirects=True)
    assert response.status_code == 200
    output = capsys.readouterr().out
    import re
    match = re.search(r"verification code is (\d{6})", output)
    assert match
    response = client.post("/verify", data={"email": "new@example.edu", "code": match.group(1)}, follow_redirects=True)
    assert response.status_code == 200
    with app.app_context():
        assert User.query.filter_by(email="new@example.edu").first().is_verified is True


def test_non_owner_cannot_edit_question(client, app, user):
    qid = make_question(app, user)
    with app.app_context():
        other = User(name="Second User", email="second@example.edu", is_verified=True)
        other.set_password("SecondPassword123!")
        db.session.add(other); db.session.commit()
    client.post("/login", data={"email": "second@example.edu", "password": "SecondPassword123!"})
    response = client.get(f"/questions/{qid}/edit")
    assert response.status_code == 403


def test_registration_rejects_invalid_full_name(client, app):
    with app.app_context():
        department = Department.query.first().id
        semester = Semester.query.first().id
    response = client.post("/register", data={
        "name": "Student123", "email": "valid@university.edu",
        "department_id": str(department), "semester_id": str(semester),
        "password": "NewStudentPass123!", "confirm": "NewStudentPass123!"
    })
    assert response.status_code == 200
    assert b"Full name can contain letters and spaces only" in response.data
    with app.app_context():
        assert User.query.filter_by(email="valid@university.edu").first() is None


@pytest.mark.parametrize("email", ["not-an-email", "student@@gmail.com"])
def test_registration_rejects_invalid_email(client, app, email):
    with app.app_context():
        department = Department.query.first().id
        semester = Semester.query.first().id
    response = client.post("/register", data={
        "name": "Valid Student", "email": email,
        "department_id": str(department), "semester_id": str(semester),
        "password": "NewStudentPass123!", "confirm": "NewStudentPass123!"
    })
    assert response.status_code == 200
    assert b"valid email address" in response.data.lower()
    with app.app_context():
        assert User.query.filter_by(email=email.lower()).first() is None


def test_deleted_user_cannot_log_in(client, app):
    with app.app_context():
        user = User(name="Removed User", email="removed@example.edu", is_verified=True, is_deleted=True)
        user.set_password("RemovedPassword123!")
        db.session.add(user); db.session.commit()
    response = client.post("/login", data={"email":"removed@example.edu", "password":"RemovedPassword123!"}, follow_redirects=True)
    assert b"Invalid email or password" in response.data


def test_anonymous_question_api_does_not_expose_profile_link(client, app, user):
    qid = make_question(app, user)
    payload = client.get(f"/api/v1/questions/{qid}").json["data"]
    assert payload["author"] == "Anonymous"
    assert payload["author_profile_url"] is None


def test_course_endpoint_can_filter_by_department(client, app):
    with app.app_context():
        dept_id = Department.query.first().id
    response = client.get(f"/api/v1/courses?department_id={dept_id}")
    assert response.status_code == 200
    assert all(course["department_id"] == dept_id for course in response.json["data"])


def test_registration_accepts_gmail_address(client, app, capsys):
    with app.app_context():
        department = Department.query.first().id
        semester = Semester.query.first().id
    response = client.post("/register", data={
        "name": "Gmail Student", "email": "student@gmail.com",
        "department_id": str(department), "semester_id": str(semester),
        "password": "GmailStudentPass123!", "confirm": "GmailStudentPass123!"
    }, follow_redirects=True)
    assert response.status_code == 200
    assert b"verification code" in response.data.lower()
    with app.app_context():
        account = User.query.filter_by(email="student@gmail.com").first()
        assert account is not None and account.is_verified is False

def test_non_cse_department_can_post_general_question(client, app, user):
    login(client)

    with app.app_context():
        department = Department(name="Business Administration")
        db.session.add(department)
        db.session.commit()

        semester_id = Semester.query.first().id
        department_id = department.id

    response = client.get("/questions/new")
    assert response.status_code == 200

    with app.app_context():
        general = Course.query.filter_by(
            department_id=department_id,
            code="GENERAL"
        ).first()

        assert general is not None
        course_id = general.id

    response = client.post("/questions/new", data={
        "title": "How do marketing concepts work?",
        "body": "Please explain the basic marketing concepts with an example.",
        "department_id": str(department_id),
        "semester_id": str(semester_id),
        "course_id": str(course_id),
        "is_anonymous": "y"
    }, follow_redirects=True)

    assert response.status_code == 200
    assert b"How do marketing concepts work?" in response.data


def test_cse_course_codes_must_use_prefix_and_four_digits(app):
    with app.app_context():
        department = Department.query.first()

        # Create semester 1-1
        first_semester = Semester(name="1-1")
        db.session.add(first_semester)
        db.session.flush()

        # Valid course code
        valid = Course(
            department_id=department.id,
            code="CSE1131",
            title="Algorithms II",
            semesters=[first_semester]
        )

        db.session.add(valid)
        db.session.commit()

        assert Course.query.filter_by(code="CSE1131").first() is not None

        # Invalid course code
        invalid = Course(
            department_id=department.id,
            code="CSE 1131",
            title="Invalid spaced code",
            semesters=[first_semester]
        )

        db.session.add(invalid)

        with pytest.raises(ValueError, match="Course code must start with CSE"):
            db.session.commit()

        db.session.rollback()

@pytest.mark.parametrize("code", ["CSE113", "CSE11311", "cse1131", "CAT-113", "1131"])
def test_cse_course_code_rejects_noncanonical_values(app, code):
    with app.app_context():
        department = Department.query.first()
        db.session.add(Course(department_id=department.id, code=code, title="Invalid code", semesters=[Semester.query.first()]))
        with pytest.raises(ValueError, match="Course code must start with CSE"):
            db.session.commit()
        db.session.rollback()


def test_course_endpoint_filters_by_semester_and_department(client, app):
    with app.app_context():
        department = Department.query.first()
        first_semester = Semester.query.first()
        second_semester = Semester(name="3-2")
        course = Course(department_id=department.id, code="CSE3211", title="Algorithms II", semesters=[second_semester])
        db.session.add_all([second_semester, course])
        db.session.commit()
        second_id = second_semester.id
        first_id = first_semester.id
        department_id = department.id
        course_id = course.id

    all_courses = client.get("/api/v1/courses")
    assert all_courses.status_code == 200
    assert any(item["id"] == course_id for item in all_courses.json["data"])

    matching = client.get(f"/api/v1/courses?department_id={department_id}&semester_id={second_id}")
    assert matching.status_code == 200
    assert [item["id"] for item in matching.json["data"]] == [course_id]
    assert matching.json["data"][0]["semester_names"] == ["3-2"]

    non_matching = client.get(f"/api/v1/courses?semester_id={first_id}")
    assert non_matching.status_code == 200
    assert all(course_id != item["id"] for item in non_matching.json["data"])


def test_course_endpoint_handles_missing_and_invalid_semester(client):
    all_courses = client.get("/api/v1/courses?semester_id=")
    assert all_courses.status_code == 200
    invalid = client.get("/api/v1/courses?semester_id=99999")
    assert invalid.status_code == 400
    assert "semester" in invalid.json["message"].lower()
