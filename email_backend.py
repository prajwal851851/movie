import resend
from django.core.mail.backends.base import BaseEmailBackend
from django.conf import settings
import logging

logger = logging.getLogger(__name__)

class ResendEmailBackend(BaseEmailBackend):
    """
    Custom Email Backend that sending emails via Resend's HTTP API.
    This bypasses Render's SMTP port blocks.
    """
    def __init__(self, fail_silently=False, **kwargs):
        super().__init__(fail_silently=fail_silently)
        resend.api_key = getattr(settings, 'RESEND_API_KEY', None)

    def send_messages(self, email_messages):
        if not email_messages:
            return 0

        sent_count = 0
        for message in email_messages:
            try:
                # IMPORTANT: Resend free tier requires the 'from' email to be 
                # 'onboarding@resend.dev' unless a custom domain is verified.
                # We use settings.DEFAULT_FROM_EMAIL which should be set to that.
                
                params = {
                    "from": message.from_email,
                    "to": message.to,
                    "subject": message.subject,
                    "html": message.body if message.content_subtype == 'html' else None,
                    "text": message.body if message.content_subtype != 'html' else None,
                }
                
                # If it's a multipart message (HTML + Plain text)
                if hasattr(message, 'alternatives') and message.alternatives:
                    for content, mimetype in message.alternatives:
                        if mimetype == 'text/html':
                            params["html"] = content

                r = resend.Emails.send(params)
                print(f"✅ Resend API Response: {r}", flush=True)
                sent_count += 1
            except Exception as e:
                print(f"❌ Resend API Error: {str(e)}", flush=True)
                if not self.fail_silently:
                    raise
        return sent_count
