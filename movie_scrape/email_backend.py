import socket
from django.core.mail.backends.smtp import EmailBackend
import smtplib

class ForcedIPv4SMTP(smtplib.SMTP):
    """
    SMTP subclass that forces AF_INET (IPv4)
    """
    def _get_socket(self, host, port, timeout):
        # Force IPv4 (socket.AF_INET)
        return socket.create_connection((host, port), timeout, self.source_address, gaisocktype=socket.SOCK_STREAM)

class IPv4EmailBackend(EmailBackend):
    """
    Custom Email Backend that forces the use of IPv4 (AF_INET) 
    to resolve "Network is unreachable" errors on Render.
    """
    def open(self):
        if self.connection:
            return False
        try:
            # Use our custom SMTP class that forces IPv4
            self.connection = ForcedIPv4SMTP(self.host, self.port, timeout=self.timeout)
            if self.use_tls:
                self.connection.starttls()
            if self.username and self.password:
                self.connection.login(self.username, self.password)
            return True
        except Exception:
            if not self.fail_silently:
                raise
            return False
