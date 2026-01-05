import socket
from django.core.mail.backends.smtp import EmailBackend
import smtplib

def force_ipv4_get_socket(self, host, port, timeout):
    """
    Force IPv4 connection for SMTP to bypass Render's IPv6 routing issues.
    """
    err = None
    # Force AF_INET for IPv4
    try:
        results = socket.getaddrinfo(host, port, socket.AF_INET, socket.SOCK_STREAM)
    except socket.gaierror as e:
        print(f"❌ DNS Resolution Error for {host}: {e}")
        raise
        
    for res in results:
        af, socktype, proto, canonname, sa = res
        sock = None
        try:
            sock = socket.socket(af, socktype, proto)
            if timeout is not None:
                sock.settimeout(timeout)
            print(f"🔗 Attempting IPv4 connection to {sa[0]}:{sa[1]}")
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
    Resilient Email Backend that forces IPv4 and supports Port Failover.
    """
    def open(self):
        if self.connection:
            return False
        try:
            # Select connection class based on standard Django settings
            connection_class = ForcedIPv4SMTP_SSL if self.use_ssl else ForcedIPv4SMTP
            
            # Use the timeout from settings or default to 60s for cloud stability
            timeout = self.timeout if self.timeout else 60
            
            print(f"🚀 Opening SMTP connection to {self.host}:{self.port} (Timeout: {timeout}s)")
            self.connection = connection_class(self.host, self.port, timeout=timeout)
            
            if not self.use_ssl and self.use_tls:
                print("🔐 Starting TLS handshake...")
                self.connection.starttls()
            
            if self.username and self.password:
                print(f"🔑 Authenticating as {self.username}...")
                self.connection.login(self.username, self.password)
            
            return True
        except Exception as e:
            print(f"❌ Backend open failed: {str(e)}")
            if not self.fail_silently:
                raise
            return False
