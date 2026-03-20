from django.conf import settings
from django.core.mail import send_mail


def send_topup_request(*, pipeline_id: str, requester_email: str, balance: int, message: str = "") -> int:
    recipients = getattr(settings, "LICENSE_TOPUP_REQUEST_RECIPIENTS", None)
    if not recipients:
        default_recipient = getattr(settings, "DEFAULT_FROM_EMAIL", "noreply@biopipe.local")
        recipients = [default_recipient]

    subject = f"License top-up request for pipeline {pipeline_id}"
    body_lines = [
        "A license top-up request was submitted.",
        "",
        f"Pipeline ID: {pipeline_id}",
        f"Requested by: {requester_email}",
        f"Current balance: {balance}",
    ]

    if message:
        body_lines.extend(["", "Request message:", message])

    from_email = getattr(settings, "DEFAULT_FROM_EMAIL", "noreply@biopipe.local")
    return send_mail(
        subject=subject,
        message="\n".join(body_lines),
        from_email=from_email,
        recipient_list=list(recipients),
        fail_silently=False,
    )
