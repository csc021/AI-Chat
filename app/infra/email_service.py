import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

from app.config import SMTP_AUTH_CODE, SMTP_HOST, SMTP_PORT, SMTP_USE_SSL, SMTP_USER


def send_verification_email(to_email: str, code: str) -> bool:
    """发送找回密码验证码；未配置 SMTP 授权码时返回 False 走开发降级。"""
    if not SMTP_AUTH_CODE or not to_email or "@" not in to_email:
        return False

    message = MIMEMultipart("alternative")
    message["Subject"] = "镜 - 找回密码验证码"
    message["From"] = SMTP_USER
    message["To"] = to_email

    html = f"""
    <html>
      <body>
        <h2>镜</h2>
        <p>你的找回密码验证码是：</p>
        <p style="font-size:28px;font-weight:bold;letter-spacing:4px;">{code}</p>
        <p>验证码 5 分钟内有效。若非本人操作，请忽略此邮件。</p>
      </body>
    </html>
    """
    message.attach(MIMEText(html, "html", "utf-8"))

    if SMTP_USE_SSL or SMTP_PORT == 465:
        with smtplib.SMTP_SSL(SMTP_HOST, SMTP_PORT, timeout=15) as server:
            server.login(SMTP_USER, SMTP_AUTH_CODE)
            server.sendmail(SMTP_USER, [to_email], message.as_string())
    else:
        with smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=15) as server:
            server.ehlo()
            server.starttls()
            server.ehlo()
            server.login(SMTP_USER, SMTP_AUTH_CODE)
            server.sendmail(SMTP_USER, [to_email], message.as_string())
    return True
