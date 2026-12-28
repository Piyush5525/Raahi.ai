"""No test may reach the internet: every address that is not this computer is refused before a packet leaves."""
import ipaddress
import socket

ask, connect = socket.getaddrinfo, socket.socket.connect
tried = []


class Outside(OSError):
    pass


def ours(host):
    host = host.decode() if isinstance(host, bytes) else host
    if host in (None, "", "localhost", socket.gethostname()):
        return True
    try:
        address = ipaddress.ip_address(host.split("%")[0])
    except ValueError:
        return False
    return address.is_loopback or address.is_private or address.is_unspecified


def refuse(host):
    tried.append(host)
    raise Outside(f"a test tried to reach {host}")


def getaddrinfo(host, *more, **named):
    return ask(host, *more, **named) if ours(host) else refuse(host)


def only_here(self, address):
    return connect(self, address) if not isinstance(address, tuple) or ours(address[0]) else refuse(address[0])


def on():
    socket.getaddrinfo, socket.socket.connect = getaddrinfo, only_here
