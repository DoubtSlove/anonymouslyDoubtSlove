import click
from sqlalchemy import or_
from .extensions import db
from .models import Department, Semester, Course, User, Question, Answer, Comment, SavedQuestion, QuestionHistory, VerificationToken, Profile, Vote, Follow



def register_commands(app):
    @app.cli.command("init-academic-options")
    def init_academic_options():
        """Create the supported departments and eight semester records (no courses or demo content)."""
        department_names = [
            "Computer Science and Engineering",
            "Electrical and Electronic Engineering",
            "Mechanical Engineering",
            "Industrial and Production Engineering",
            "Civil Engineering",
            "Information and Communication Technology",
            "Business Administration",
            "Accounting and Information Systems",
            "English",
            "Arts and Sciences",
        ]
        semester_names = ["1-1", "1-2", "2-1", "2-2", "3-1", "3-2", "4-1", "4-2"]
        for name in department_names:
            if not Department.query.filter_by(name=name).first():
                db.session.add(Department(name=name))
        for name in semester_names:
            if not Semester.query.filter_by(name=name).first():
                db.session.add(Semester(name=name))

        obsolete_departments = Department.query.filter(~Department.name.in_(department_names)).all()
        protected = []
        for department in obsolete_departments:
            has_courses = Course.query.filter_by(department_id=department.id).first() is not None
            has_questions = Question.query.filter_by(department_id=department.id).first() is not None
            if has_courses or has_questions:
                protected.append(department.name)
            else:
                db.session.delete(department)
        if protected:
            db.session.rollback()
            raise click.ClickException(
                "Obsolete departments contain courses or questions and were not removed: "
                + ", ".join(protected)
                + ". Back up and migrate their records before syncing departments."
            )
        db.session.commit()
        click.echo("BAUST's 10 departments and 8 semesters initialized. No courses or demo content were created.")
    @app.cli.command("clean-demo-data")
    @click.option("--confirm", is_flag=True, help="Confirm removal of demo/sample/placeholder data.")
    def clean_demo_data(confirm):
        """Remove demo account, sample discussion, and placeholder course records."""
        if not confirm:
            raise click.ClickException("Run with --confirm after backing up your database.")
        demo_user = User.query.filter_by(email="demo@example.edu").first()
        sample_question = Question.query.filter_by(title="What is the role of a lexical analyzer?").first()
        if sample_question:
            db.session.delete(sample_question)
        if demo_user:
            # Remove demo-authored records explicitly because the models preserve
            # user content and do not cascade all authorship relationships.
            for q in Question.query.filter_by(user_id=demo_user.id).all():
                db.session.delete(q)
            for a in Answer.query.filter_by(user_id=demo_user.id).all():
                db.session.delete(a)
            Comment.query.filter_by(user_id=demo_user.id).delete()
            SavedQuestion.query.filter_by(user_id=demo_user.id).delete()
            QuestionHistory.query.filter_by(user_id=demo_user.id).delete()
            VerificationToken.query.filter_by(user_id=demo_user.id).delete()
            Vote.query.filter_by(user_id=demo_user.id).delete()
            Follow.query.filter(or_(Follow.follower_id == demo_user.id, Follow.followed_id == demo_user.id)).delete(synchronize_session=False)
            db.session.delete(demo_user)
        db.session.flush()
        placeholders = Course.query.filter(
            or_(Course.code == "GENERAL", Course.code.like("CAT-%"), Course.code == "CSE0000")
        ).all()
        for course in placeholders:
            # Placeholder courses have no legitimate catalogue identity; remove any
            # remaining questions attached to them, including dependent discussion.
            for question in Question.query.filter_by(course_id=course.id).all():
                db.session.delete(question)
            db.session.delete(course)
        db.session.commit()
        click.echo(f"Removed demo account/sample question and {len(placeholders)} placeholder courses.")
        click.echo("No other user accounts or questions were intentionally removed.")

    @app.cli.command("add-course")
    @click.option("--department", required=True, help="Exact department name")
    @click.option("--code", required=True, help="Course code, e.g. CSE3110")
    @click.option("--title", required=True, help="Course title")
    @click.option("--semester", required=True, help="Semester, e.g. 3-1")
    def add_course(department, code, title, semester):
        """Add a real course and offering after validation."""
        department_record = Department.query.filter_by(name=department).first()
        semester_record = Semester.query.filter_by(name=semester).first()
        if not department_record:
            raise click.ClickException(f"Department not found: {department}")
        if not semester_record:
            raise click.ClickException(f"Semester not found: {semester}")
        normalized_code = code.strip().upper()
        if Course.query.filter_by(department_id=department_record.id, code=normalized_code).first():
            raise click.ClickException("This course code already exists in the department.")
        course = Course(department=department_record, code=normalized_code, title=title.strip())
        course.semesters.append(semester_record)
        db.session.add(course)
        try:
            db.session.commit()
        except ValueError as exc:
            db.session.rollback()
            raise click.ClickException(str(exc))
        click.echo(f"Added {normalized_code} — {title} ({semester}).")

    @app.cli.command("assign-course-semester")
    @click.option("--department", required=True, help="Exact department name")
    @click.option("--code", required=True, help="Exact course code")
    @click.option("--semester", required=True, help="Semester such as 3-1")
    def assign_course_semester(department, code, semester):
        """Link a course to its confirmed semester offering."""
        department_record = Department.query.filter_by(name=department).first()
        semester_record = Semester.query.filter_by(name=semester).first()
        if not department_record:
            raise click.ClickException(f"Department not found: {department}")
        if not semester_record:
            raise click.ClickException(f"Semester not found: {semester}")
        course = Course.query.filter_by(department_id=department_record.id, code=code.upper()).first()
        if not course:
            raise click.ClickException(f"Course not found: {code} in {department}")
        if semester_record not in course.semesters:
            course.semesters.append(semester_record)
            db.session.commit()
        click.echo(f"{course.code} — {course.title} linked to semester {semester_record.name}.")
