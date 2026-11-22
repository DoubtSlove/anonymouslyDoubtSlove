"""Standardise CSE course codes and add semester offerings.

Revision ID: 20261121cs
Revises: 20261121af
"""
from alembic import op
import sqlalchemy as sa
import re

revision = "20261121cs"
down_revision = "20261121af"
branch_labels = None
depends_on = None


def _normalise_cse_codes(connection):
    rows = connection.execute(sa.text(
        "SELECT courses.id, courses.department_id, courses.code "
        "FROM courses JOIN departments ON departments.id = courses.department_id "
        "WHERE lower(departments.name) LIKE '%computer science%' "
        "ORDER BY courses.id"
    )).mappings().all()
    if not rows:
        return

    used = set()
    updates = []
    next_number = 1
    for row in rows:
        original = str(row["code"] or "").strip()
        if original.upper() == "GENERAL":
            candidate = "CSE0000"
        else:
            match = re.fullmatch(r"CSE\s*(\d{4})", original, flags=re.IGNORECASE)
            digits = match.group(1) if match else "".join(re.findall(r"\d", original))
            if 1 <= len(digits) <= 4:
                candidate = f"CSE{int(digits):04d}"
            else:
                while f"CSE{next_number:04d}" in used:
                    next_number += 1
                candidate = f"CSE{next_number:04d}"
                next_number += 1
        if candidate in used:
            while f"CSE{next_number:04d}" in used:
                next_number += 1
            candidate = f"CSE{next_number:04d}"
            next_number += 1
        used.add(candidate)
        updates.append((row["id"], candidate))

    # Temporary values avoid unique-key collisions while normalising legacy rows.
    for course_id, _ in updates:
        connection.execute(sa.text(
            "UPDATE courses SET code = :code WHERE id = :id"
        ), {"code": f"__CSE_MIGRATION_{course_id}__", "id": course_id})
    for course_id, code in updates:
        connection.execute(sa.text(
            "UPDATE courses SET code = :code WHERE id = :id"
        ), {"code": code, "id": course_id})


def upgrade():
    _normalise_cse_codes(op.get_bind())
    op.create_table(
        "course_semesters",
        sa.Column("course_id", sa.Integer(), sa.ForeignKey("courses.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("semester_id", sa.Integer(), sa.ForeignKey("semesters.id", ondelete="CASCADE"), primary_key=True),
    )


def downgrade():
    op.drop_table("course_semesters")
    # Course-code normalisation is intentionally not reversed: the original
    # values are ambiguous and may have collided after standardisation.
