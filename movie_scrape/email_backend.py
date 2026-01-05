import socket
from django.core.mail.backends.smtp import EmailBackend
import smtplib

class ForcedIPv4SMTP(smtplib.SMTP):
    """
    SMTP subclass that forces AF_INET (IPv4)
    """
    def _get_socket(self, host, port, timeout):
        # Correctly force IPv4 (socket.AF_INET)
        # socket.create_connection doesn't take gaisocktype, so we do it manually or via getaddrinfo
        err = None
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
            raise OSError("getaddrinfo returns an empty list")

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
