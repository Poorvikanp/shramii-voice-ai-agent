import socket
import ssl

host = "ac-ivi8teu-shard-00-00.090t4b5.mongodb.net"
ip = "159.41.197.4"

context = ssl.create_default_context()

try:
    print("Connecting through IPv4...")

    with socket.create_connection((ip, 27017), timeout=10) as sock:
        with context.wrap_socket(
            sock,
            server_hostname=host
        ) as tls:
            print("TLS successful!")
            print("TLS version:", tls.version())

except Exception as e:
    print("IPv4 TLS failed:", repr(e))