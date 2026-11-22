import smtplib
from email.message import EmailMessage
from flask import current_app


def send_verification_code(recipient, code):
    """Send a real verification email using configured SMTP credentials.

    Tests and explicit local development may print the code to the terminal;
    a normal deployment never reports a fake successful delivery.
    """
    host = current_app.config.get("SMTP_HOST") or "smtp.gmail.com"
    username = current_app.config.get("SMTP_USERNAME")
    password = current_app.config.get("SMTP_PASSWORD")
    if not username or not password:
        if current_app.testing or current_app.debug:
            current_app.logger.warning("DEV EMAIL for %s: verification code %s", recipient, code)
            print(f"\n[DEVELOPMENT EMAIL] To: {recipient}\nYour Anonymous Doubt-Solving Platform verification code is {code}. It expires in 10 minutes.\n")
            return
        raise RuntimeError("Email is not configured. Set SMTP_USERNAME and SMTP_PASSWORD (a Gmail App Password).")

    message = EmailMessage()
    message["Subject"] = "Your DoubtSpace verification code"
    message["From"] = current_app.config.get("SMTP_FROM") or username
    message["To"] = recipient
    message.set_content(
        "Welcome to DoubtSpace!\n\n"
        f"Your six-digit verification code is: {code}\n\n"
        "This code expires in 10 minutes. If you did not create this account, ignore this email."
    )
    with smtplib.SMTP(host, current_app.config.get("SMTP_PORT", 587), timeout=20) as server:
        if current_app.config.get("SMTP_USE_TLS", True):
            server.starttls()
        server.login(username, password)
        server.send_message(message)
