from email.message import EmailMessage

import pytest

from app import mail
from app.settings import settings


@pytest.mark.asyncio
async def test_send_email_renders_template_and_sends(monkeypatch, faker):
    sent = {}

    async def fake_send(message, **kwargs):
        sent['message'] = message
        sent['kwargs'] = kwargs

    monkeypatch.setattr(mail.aiosmtplib, 'send', fake_send)

    await mail.send_email(
        to='dest@test.com',
        subject='Welcome',
        template_name='welcome.html',
        context={
            'full_name': 'Fulano <b>',
            'username': 'fulano',
            'password': faker.password(),
        },
    )

    message: EmailMessage = sent['message']
    body = message.get_content()

    assert message['To'] == 'dest@test.com'
    assert message['From'] == settings.SMTP_FROM
    assert message['Subject'] == 'Welcome'
    assert 'fulano' in body
    assert 'Fulano &lt;b&gt;' in body
    assert sent['kwargs'] == {
        'hostname': settings.SMTP_HOST,
        'port': settings.SMTP_PORT,
        'username': settings.SMTP_USER,
        'password': settings.SMTP_PASSWORD,
        'start_tls': settings.SMTP_USE_TLS,
    }
