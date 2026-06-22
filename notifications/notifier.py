import smtplib
import logging
import os
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)


def _send_email(subject: str, body: str):
    smtp_host = os.getenv("SMTP_HOST", "smtp.gmail.com")
    smtp_port = int(os.getenv("SMTP_PORT", 587))
    smtp_user = os.getenv("SMTP_USER", "")
    smtp_password = os.getenv("SMTP_PASSWORD", "")
    alert_email = os.getenv("ALERT_EMAIL", "")

    if not smtp_user or not smtp_password or not alert_email:
        logger.warning("SMTP credentials not configured. Skipping email notification.")
        return

    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"] = smtp_user
    msg["To"] = alert_email

    html = f"""
    <html><body>
    <h2 style="font-family:Arial">{subject}</h2>
    <p style="font-family:Arial">{body}</p>
    <hr/>
    <small style="color:grey">Crypto ETL Pipeline &mdash; {datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}</small>
    </body></html>
    """
    msg.attach(MIMEText(html, "html"))

    try:
        with smtplib.SMTP(smtp_host, smtp_port) as server:
            server.starttls()
            server.login(smtp_user, smtp_password)
            server.sendmail(smtp_user, alert_email, msg.as_string())
        logger.info(f"Alert email sent: {subject}")
    except Exception as e:
        logger.error(f"Failed to send email: {e}")


def send_failure_alert(error_message: str):
    subject = "🚨 Crypto ETL Pipeline FAILED"
    body = f"""
    <b>The ETL pipeline encountered an error and could not complete.</b><br><br>
    <b>Error:</b><br>
    <pre style="background:#f8f8f8;padding:10px">{error_message}</pre>
    <br>Please check the <code>pipeline.log</code> file for details.
    """
    logger.error(f"Pipeline failure alert triggered: {error_message}")
    _send_email(subject, body)


def send_success_alert():
    subject = "✅ Crypto ETL Pipeline Completed Successfully"
    body = "The ETL pipeline ran successfully and data has been loaded into PostgreSQL."
    logger.info("Pipeline success alert triggered.")
    _send_email(subject, body)
