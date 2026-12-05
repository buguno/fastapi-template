from email.message import EmailMessage
from pathlib import Path

import aiosmtplib
from jinja2 import Environment, FileSystemLoader, select_autoescape

from app.settings import settings

TEMPLATES_DIR = Path(__file__).resolve().parent.parent / 'templates' / 'emails'

_env = Environment(
    loader=FileSystemLoader(TEMPLATES_DIR),
    autoescape=select_autoescape(['html']),
)


async def send_email(
    to: str, subject: str, template_name: str, context: dict
) -> None:
    html = _env.get_template(template_name).render(**context)

    message = EmailMessage()
    message['From'] = settings.SMTP_FROM
    message['To'] = to
    message['Subject'] = subject
    message.set_content(html, subtype='html')

    await aiosmtplib.send(
        message,
        hostname=settings.SMTP_HOST,
        port=settings.SMTP_PORT,
        username=settings.SMTP_USER,
        password=settings.SMTP_PASSWORD,
        start_tls=settings.SMTP_USE_TLS,
    )
