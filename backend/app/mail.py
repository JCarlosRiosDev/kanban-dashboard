"""Entrega posterior al commit. No registrar el mensaje ni sus enlaces."""

from email.message import EmailMessage
from smtplib import SMTP

import httpx

from .config import settings as cfg


def send(email, subject, body):
    try:
        if cfg.mail_provider == "mailpit":
            msg = EmailMessage()
            msg["To"], msg["From"], msg["Subject"] = email, cfg.mail_from, subject
            msg.set_content(body)
            with SMTP(cfg.smtp_host, cfg.smtp_port, timeout=5) as smtp:
                smtp.send_message(msg)
        else:
            httpx.post(
                "https://api.resend.com/emails",
                headers={"Authorization": "Bearer " + cfg.mail_api_key},
                json={
                    "to": [email],
                    "from": cfg.mail_from,
                    "subject": subject,
                    "text": body,
                },
                timeout=5,
            ).raise_for_status()
        return "sent"
    except (OSError, httpx.HTTPError, ValueError):
        return "failed"
