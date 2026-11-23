
import secrets
from datetime import datetime, timedelta, timezone
from urllib.parse import urljoin, urlparse

from flask import (
    Blueprint, current_app, flash, redirect, render_template,
    request, url_for, session
)
from flask_login import current_user, login_user, logout_user
from flask_wtf import FlaskForm
from wtforms import StringField, PasswordField, SelectField, SubmitField
from wtforms.validators import DataRequired, Email, Length, EqualTo, Regexp
from werkzeug.security import generate_password_hash, check_password_hash

from .extensions import db, limiter
from .models import User, Profile, Department, Semester, VerificationToken
from .services.email_service import send_verification_code

bp = Blueprint("auth", __name__)


class RegisterForm(FlaskForm):
    name = StringField("Full name", validators=[
        DataRequired(message="Please enter your full name."),
        Length(min=2, max=100, message="Full name must be between 2 and 100 characters."),
        Regexp(
            r"^[A-Za-z]+(?:[ ]+[A-Za-z]+)*$",
            message="Full name can contain letters and spaces only. Numbers and special characters are not allowed."
        ),
    ])

    email = StringField("Email", validators=[
        DataRequired(message="Please enter your email address."),
        Email(message="Please enter a valid email address."),
        Length(max=255, message="Email address is too long."),
    ])

    department_id = SelectField("Department", coerce=int, validators=[DataRequired()])
    semester_id = SelectField("Semester", coerce=int, validators=[DataRequired()])

    password = PasswordField("Password", validators=[
        DataRequired(),
        Length(min=10, max=128)
    ])

    confirm = PasswordField("Confirm password", validators=[
        DataRequired(),
        EqualTo("password")
    ])

    submit = SubmitField("Create account")


class LoginForm(FlaskForm):
    email = StringField("Email", validators=[
        DataRequired(message="Please enter your email address."),
        Email(message="Please enter a valid email address."),
    ])

    password = PasswordField("Password", validators=[DataRequired()])
    submit = SubmitField("Log in")


class VerifyForm(FlaskForm):
    code = StringField("Verification code", validators=[
        DataRequired(),
        Length(min=6, max=6)
    ])

    submit = SubmitField("Verify email")


@bp.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("main.home"))

    form = RegisterForm()

    form.department_id.choices = [
        (d.id, d.name)
        for d in Department.query.order_by(Department.name).all()
    ]

    form.semester_id.choices = [
        (s.id, s.name)
        for s in Semester.query.order_by(Semester.id).all()
    ]

    if form.validate_on_submit():
        email = form.email.data.strip().lower()

        if User.query.filter_by(email=email).first():
            flash("That email is already registered. Please log in.", "danger")

        elif not form.department_id.choices or not form.semester_id.choices:
            flash(
                "Academic options are not configured yet. Contact the administrator.",
                "danger"
            )

        else:
            user = User(
                name=form.name.data.strip(),
                email=email,
                is_verified=False
            )

            user.set_password(form.password.data)

            db.session.add(user)
            db.session.flush()

            db.session.add(Profile(
                user_id=user.id,
                department_id=form.department_id.data,
                semester_id=form.semester_id.data
            ))

            code = f"{secrets.randbelow(1_000_000):06d}"

            token = VerificationToken(
                user_id=user.id,
                code_hash=generate_password_hash(code),
                expires_at=datetime.now(timezone.utc) + timedelta(minutes=10)
            )

            db.session.add(token)
            db.session.commit()

            session["pending_email"] = user.email

            # TEMPORARY OTP LOGGING
            try:
                send_verification_code(user.email, code)

                current_app.logger.warning(
                    "REGISTRATION OTP for %s: %s",
                    user.email,
                    code
                )

            except Exception:
                current_app.logger.exception(
                    "Verification email failed for user_id=%s",
                    user.id
                )

                current_app.logger.warning(
                    "REGISTRATION OTP for %s: %s",
                    user.email,
                    code
                )

                flash(
                    "Account created, but email delivery failed. "
                    "Use the verification code from server logs temporarily.",
                    "warning"
                )

                return redirect(url_for("auth.verify"))

            flash(
                "Account created. Check your email for the verification code.",
                "success"
            )

            return redirect(url_for("auth.verify"))

    return render_template("auth/register.html", form=form)


@bp.route("/verify", methods=["GET", "POST"])
@limiter.limit("10 per minute")
def verify():
    form = VerifyForm()

    if form.validate_on_submit():
        email = (
            request.form.get("email")
            or request.args.get("email")
            or session.get("pending_email")
            or ""
        ).strip().lower()

        user = User.query.filter_by(email=email).first() if email else None

        if not user and current_user.is_authenticated:
            user = current_user

        if not user:
            flash(
                "Enter the email address used during registration.",
                "info"
            )

        else:
            token = VerificationToken.query.filter_by(
                user_id=user.id,
                used_at=None
            ).order_by(
                VerificationToken.created_at.desc()
            ).first()

            now = datetime.now(timezone.utc)
            expiry = token.expires_at if token else None

            if expiry and expiry.tzinfo is None:
                expiry = expiry.replace(tzinfo=timezone.utc)

            if (
                token
                and expiry > now
                and check_password_hash(token.code_hash, form.code.data.strip())
            ):
                user.is_verified = True
                token.used_at = now
                db.session.commit()

                session.pop("pending_email", None)

                flash("Email verified. You can now log in.", "success")

                return redirect(url_for("auth.login"))

            flash("The code is invalid or expired.", "danger")

    return render_template("auth/verify.html", form=form)


@bp.route("/resend-code", methods=["POST"])
@limiter.limit("3 per hour")
def resend_code():
    email = request.form.get("email", "").strip().lower()

    user = User.query.filter_by(
        email=email,
        is_verified=False
    ).first()

    if user:
        code = f"{secrets.randbelow(1_000_000):06d}"

        token = VerificationToken(
            user_id=user.id,
            code_hash=generate_password_hash(code),
            expires_at=datetime.now(timezone.utc) + timedelta(minutes=10)
        )

        db.session.add(token)
        db.session.commit()

        # TEMPORARY OTP LOGGING
        try:
            send_verification_code(user.email, code)

            current_app.logger.warning(
                "RESEND OTP for %s: %s",
                user.email,
                code
            )

        except Exception:
            current_app.logger.exception(
                "Verification resend failed"
            )

            current_app.logger.warning(
                "RESEND OTP for %s: %s",
                user.email,
                code
            )

    flash(
        "If an unverified account exists for that email, a new code has been sent.",
        "info"
    )

    return redirect(url_for("auth.verify"))


@bp.route("/login", methods=["GET", "POST"])
@limiter.limit("10 per minute")
def login():
    form = LoginForm()

    if form.validate_on_submit():
        user = User.query.filter_by(
            email=form.email.data.strip().lower(),
            is_deleted=False
        ).first()

        if user and user.check_password(form.password.data):

            if not user.is_verified:
                flash(
                    "Please verify your email before logging in.",
                    "warning"
                )

                return redirect(
                    url_for("auth.verify", email=user.email)
                )

            login_user(user, remember=False, fresh=True)

            target = request.args.get("next")

            if target:
                ref = urlparse(urljoin(request.host_url, target))

                if (
                    ref.scheme in ("http", "https")
                    and ref.netloc == request.host
                ):
                    return redirect(target)

            return redirect(url_for("main.home"))

        flash("Invalid email or password.", "danger")

    return render_template("auth/login.html", form=form)


@bp.post("/logout")
def logout():
    logout_user()

    flash("You have been logged out.", "success")

    return redirect(url_for("main.home"))
