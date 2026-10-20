import errno
import socket
import sys

from _banner import banner

banner()

sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
sock.settimeout(3)
try:
    sock.connect(("1.1.1.1", 53))
except OSError as exc:
    print(f"connect to 1.1.1.1:53 failed: {type(exc).__name__} {errno.errorcode.get(exc.errno, exc.errno)}")
else:
    print("connect to 1.1.1.1:53 succeeded")
    sys.exit(1)
finally:
    sock.close()

try:
    socket.getaddrinfo("example.com", 80)
except OSError as exc:
    print(f"lookup of example.com failed: {type(exc).__name__}")
else:
    print("lookup of example.com succeeded")
    sys.exit(1)
