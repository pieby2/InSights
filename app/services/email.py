from app.config import settings
import aiosmtplib
from email.message import EmailMessage

async def send_email(to: str, subject: str, content: str):
    if not settings.smtp_enabled:
        print(f"[STUB EMAIL] To: {to} | Subject: {subject} | Content: {content}")
        return
        
    message = EmailMessage()
    message["From"] = settings.smtp_from
    message["To"] = to
    message["Subject"] = subject
    message.set_content(content)
    
    await aiosmtplib.send(
        message,
        hostname=settings.smtp_host,
        port=settings.smtp_port,
        username=settings.smtp_user,
        password=settings.smtp_password,
        use_tls=True
    )
