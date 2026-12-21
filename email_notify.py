import os
import ssl
import smtplib
from email.message import EmailMessage

def send_email(message):
    host = os.getenv('SMTP_HOST', '').strip()
    sender = os.getenv('SMTP_FROM', '').strip()
    recipient = os.getenv('SMTP_TO', '').strip()
    if not all((host, sender, recipient)):
        return False
    try:
        mode = os.getenv('SMTP_SECURITY', 'ssl').strip().lower()
        if mode not in ('ssl', 'starttls'):
            return False
        port = int(os.getenv('SMTP_PORT') or ('465' if mode == 'ssl' else '587'))
        username = os.getenv('SMTP_USER', '').strip()
        password = os.getenv('SMTP_PASSWORD', '')
        mail = EmailMessage()
        mail['Subject'] = 'Новая заявка на занятие — Алина'
        mail['From'] = sender
        mail['To'] = recipient
        mail.set_content(message)
        context = ssl.create_default_context()
        if mode == 'ssl':
            connection = smtplib.SMTP_SSL(host, port, timeout=5, context=context)
        else:
            connection = smtplib.SMTP(host, port, timeout=5)
        with connection as server:
            if mode == 'starttls':
                server.starttls(context=context)
            if username:
                server.login(username, password)
            server.send_message(mail)
        return True
    except (OSError, smtplib.SMTPException, ValueError):
        return False
if __name__ == '__main__':
    from pathlib import Path
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).with_name('.env'), override=False)
    if send_email('Тестовое уведомление. Настройки почты сайта Алины работают.'):
        print('SMTP-сервер принял тестовое письмо. Проверь входящие и спам.')
    else:
        print('Письмо не отправлено. Проверь SMTP-настройки и доступ к серверу.')
        raise SystemExit(1)
