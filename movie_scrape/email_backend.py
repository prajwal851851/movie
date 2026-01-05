import socket
from django.core.mail.backends.smtp import EmailBackend
import smtplib

def force_ipv4_get_socket(self, host, port, timeout):
    """
    Common method to force IPv4 connection for both SMTP and SMTP_SSL
    """
    err = None
    # Force AF_INET for IPv4
    for res in socket.getaddrinfo(host, port, socket.AF_INET, socket.SOCK_STREAM):
        af, socktype, proto, canonname, sa = res
        sock = None
        try:
            sock = socket.socket(af, socktype, proto)
            if timeout is not None:
                sock.settimeout(timeout)
            sock.connect(sa)
            return sock
        except OSError as _:
            err = _
            if sock is not None:
                sock.close()
    if err is not None:
        raise err
    else:
        raise OSError("getaddrinfo returned no results for IPv4")

class ForcedIPv4SMTP(smtplib.SMTP):
    _get_socket = force_ipv4_get_socket

class ForcedIPv4SMTP_SSL(smtplib.SMTP_SSL):
    _get_socket = force_ipv4_get_socket

class IPv4EmailBackend(EmailBackend):
    """
    Enhanced Custom Email Backend that forces IPv4 and supports both 
    standard SMTP (587) and SMTP_SSL (465).
    """
    def open(self):
        if self.connection:
            return False
        try:
            # Dynamically select the forced-IPv4 class based on SSL setting
            if self.use_ssl:
                self.connection_class = ForcedIPv4SMTP_SSL
            else:
                self.connection_class = ForcedIPv4SMTP
            
            # Initialize connection with a reasonable timeout
            connection_params = {'timeout': self.timeout} if self.timeout else {}
            self.connection = self.connection_class(self.host, self.port, **connection_params)
            
            # Handle STARTTLS for port 587
            if not self.use_ssl and self.use_tls:
                self.connection.starttls()
            
            # Login
            if self.username and self.password:
                self.connection.login(self.username, self.password)
            return True
        except Exception:
            if not self.fail_silently:
                raise
            return False
