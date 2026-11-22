
from flask import current_app


def send_verification_code(recipient, code):
    """
    Display the verification code in the terminal.
    No SMTP or email delivery is used.
    """

    current_app.logger.info(
        "Verification code generated for %s", recipient
    )

    print("\n" + "=" * 55)
    print("       DOUBTSPACE - EMAIL VERIFICATION")
    print("=" * 55)
    print(f"Recipient: {recipient}")
    print(f"Verification Code: {code}")
    print("Expires in: 10 minutes")
    print("=" * 55 + "\n")

    return True
