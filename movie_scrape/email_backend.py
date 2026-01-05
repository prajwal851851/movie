import socket
from django.core.mail.backends.smtp import EmailBackend
import smtplib
import ssl

def force_ipv4_get_socket(self, host, port, timeout):
    """
    Force IPv4 connection for SMTP to bypass Render's IPv6 routing issues.
    """
    err = None
    try:
        # Explicitly search for IPv4 addresses only
        results = socket.getaddrinfo(host, port, socket.AF_INET, socket.SOCK_STREAM)
    except socket.gaierror as e:
        print(f"❌ DNS Resolution Error for {host}: {e}", flush=True)
        raise
        
    for res in results:
        af, socktype, proto, canonname, sa = res
        sock = None
        try:
            print(f"🔗 Attempting IPv4 connection to {sa[0]}:{sa[1]} (Timeout: {timeout}s)", flush=True)
            sock = socket.socket(af, socktype, proto)
            if timeout is not None:
                sock.settimeout(timeout)
            sock.connect(sa)
            print(f"✅ Low-level TCP connection established to {sa[0]}", flush=True)
            return sock
        except OSError as _:
            err = _
            print(f"⚠️ Connection attempt to {sa[0]} failed: {str(_)}", flush=True)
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
    The "Omega" Custom Email Backend:
    - Forces IPv4
    - Supports SSL (465) and TLS (587)
    - High-resilience timeouts (120s)
    - Detailed step-by-step logging
    """
    def open(self):
        if self.connection:
            return False
        try:
            connection_class = ForcedIPv4SMTP_SSL if self.use_ssl else ForcedIPv4SMTP
            
            # 120 second timeout for deep cloud network stability
            timeout = self.timeout if self.timeout else 120
            
            print(f"🚀 Opening SMTP connection to {self.host}:{self.port}...", flush=True)
            
            # We don't use host/port in constructor to gain more control
            self.connection = connection_class(timeout=timeout)
            
            # Manual connect
            self.connection.connect(self.host, self.port)
            print("✅ SMTP Greeting received from server", flush=True)
            
            if not self.use_ssl and self.use_tls:
                print("🔐 Starting TLS handshake (STARTTLS)...", flush=True)
                self.connection.starttls()
                print("✅ TLS encrypted connection ready", flush=True)
            
            if self.username and self.password:
                print(f"🔑 Authenticating user: {self.username}...", flush=True)
                self.connection.login(self.username, self.password)
                print("✅ Authentication successful!", flush=True)
            
            return True
        except Exception as e:
            print(f"❌ SMTP Backend Error: {str(e)}", flush=True)
            if not self.fail_silently:
                raise
            return False
