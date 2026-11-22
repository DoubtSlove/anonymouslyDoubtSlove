
from run import app
from app.extensions import db
from app.models import (
    Department,
    Semester,
    Course,
    department_prefix
)


# Temporary sample courses.
# These are NOT verified official BAUST curriculum records.

COURSES = {
    "CSE": [
        ("CSE1101", "Introduction to Computer Science", "1-1"),
        ("CSE1201", "Programming Fundamentals", "1-2"),
        ("CSE2101", "Object Oriented Programming", "2-1"),
        ("CSE2202", "Data Structures and Algorithms", "2-2"),
        ("CSE3101", "Object Oriented Programming 2", "3-2"),
        ("CSE3201", "microprocessor", "3-2"),
        ("CSE4101", "Software Engineering", "4-1"),
        ("CSE4201", "compiler", "4-2"),

    ],
    "EEE": [
        ("EEE1101", "Basic Electrical Engineering", "1-1"),
        ("EEE1102", "Electrical Circuit Analysis", "1-1"),
        ("EEE1201", "Electronics Fundamentals", "1-2"),
    ],
    "ME": [
        ("ME1101", "Engineering Mechanics", "1-1"),
        ("ME1102", "Workshop Practice", "1-1"),
        ("ME1201", "Engineering Drawing", "1-2"),
    ],
    "IPE": [
        ("IPE1101", "Introduction to Industrial Engineering", "1-1"),
        ("IPE1102", "Manufacturing Processes", "1-1"),
        ("IPE1201", "Production Management", "1-2"),
    ],
    "CE": [
        ("CE1101", "Introduction to Civil Engineering", "1-1"),
        ("CE1102", "Engineering Mechanics", "1-1"),
        ("CE1201", "Building Materials", "1-2"),
    ],
    "ICT": [
        ("ICT1101", "Introduction to ICT", "1-1"),
        ("ICT1102", "Programming Fundamentals", "1-1"),
        ("ICT1201", "Data Communication", "1-2"),
    ],
    "BBA": [
        ("BBA1101", "Introduction to Business", "1-1"),
        ("BBA1102", "Principles of Management", "1-1"),
        ("BBA1201", "Financial Accounting", "1-2"),
    ],
    "AIS": [
        ("AIS1101", "Introduction to Accounting", "1-1"),
        ("AIS1102", "Business Mathematics", "1-1"),
        ("AIS1201", "Financial Accounting", "1-2"),
    ],
    "ENG": [
        ("ENG1101", "Introduction to English Literature", "1-1"),
        ("ENG1102", "Academic Writing", "1-1"),
        ("ENG1201", "History of English Literature", "1-2"),
    ],
    "AS": [
        ("AS1101", "Introduction to Arts and Sciences", "1-1"),
        ("AS1102", "Basic Science", "1-1"),
        ("AS1201", "Communication Skills", "1-2"),
    ],
}

# Shared courses for engineering departments.
SHARED_COURSES = [
    ("MATH1107", "Engineering Mathematics", "1-1"),
    ("PHY1107", "Engineering Physics", "1-1"),
    ("HUM1107", "Humanities", "1-1"),
]

ENGINEERING_DEPARTMENTS = ["CSE", "EEE", "ME", "IPE", "CE", "ICT"]


def seed_courses():
    added = 0
    skipped = 0

    departments = Department.query.all()

    for prefix, courses in COURSES.items():

        department = next(
            (
                d for d in departments
                if department_prefix(d) == prefix
            ),
            None
        )

        if department is None:
            print(f"Department not found: {prefix}")
            continue

        for code, title, semester_name in courses:

            semester = Semester.query.filter_by(
                name=semester_name
            ).first()

            if semester is None:
                print(f"Semester not found: {semester_name}")
                continue

            existing = Course.query.filter_by(
                department_id=department.id,
                code=code
            ).first()

            if existing:
                skipped += 1
                continue

            course = Course(
                department_id=department.id,
                code=code,
                title=title
            )

            course.semesters.append(semester)

            db.session.add(course)
            added += 1

    # Add shared courses to each engineering department.
    for prefix in ENGINEERING_DEPARTMENTS:

        department = next(
            (
                d for d in departments
                if department_prefix(d) == prefix
            ),
            None
        )

        if department is None:
            continue

        for code, title, semester_name in SHARED_COURSES:

            semester = Semester.query.filter_by(
                name=semester_name
            ).first()

            if semester is None:
                continue

            existing = Course.query.filter_by(
                department_id=department.id,
                code=code
            ).first()

            if existing:
                skipped += 1
                continue

            course = Course(
                department_id=department.id,
                code=code,
                title=title
            )

            course.semesters.append(semester)

            db.session.add(course)
            added += 1

    try:
        db.session.commit()
        print("\nTemporary course seeding completed!")
        print(f"Courses added: {added}")
        print(f"Existing courses skipped: {skipped}")

    except Exception:
        db.session.rollback()
        raise


if __name__ == "__main__":
    with app.app_context():
        seed_courses()
