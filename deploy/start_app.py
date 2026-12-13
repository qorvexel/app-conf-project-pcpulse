"""Start Uvicorn trusting only the current Compose proxy address."""

import ipaddress
import os
import socket
import sys


def main() -> None:
    proxy_ip = str(ipaddress.IPv4Address(socket.gethostbyname("proxy")))
    os.execv(
        sys.executable,
        [
            sys.executable,
            "-m",
            "uvicorn",
            "main:app",
            "--host",
            "0.0.0.0",
            "--port",
            "8000",
            "--no-access-log",
            "--proxy-headers",
            "--forwarded-allow-ips",
            proxy_ip,
        ],
    )


if __name__ == "__main__":
    main()
