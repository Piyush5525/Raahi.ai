"""The optional "same Wi-Fi" mode: api_run.py --same-wifi. Off unless asked for at each start.

The backend then also answers on this computer's own address in the local network, never on every address and never on
a public one. Browsers are let in only from the addresses in RAAHI_FRONTEND_ORIGINS. A program that is not a browser
can send any origin it likes, so the login stays the real lock.
"""
import ipaddress
import json
import socket

LOCAL = [ipaddress.ip_network(n) for n in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")]


def address(wanted=None):
    """This computer's address in the local network, or the one asked for. SystemExit if it is not a private one."""
    found = wanted
    if not found:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            try:
                s.connect(("192.0.2.1", 9))  # sends nothing: it only asks Windows which way it would go
                found = s.getsockname()[0]
            except OSError:
                raise SystemExit("No network found. Connect to the Wi-Fi first.") from None
    try:
        good = any(ipaddress.ip_address(found) in n for n in LOCAL)
    except ValueError:
        good = False
    if not good:
        raise SystemExit(f"{found} is not an address in a home or office network, so the same Wi-Fi mode was not started. "
                         "With a VPN on, turn it off, or give the Wi-Fi address with --wifi-address.")
    return found


def listen(hosts, port):
    """One open socket for each address."""
    out = []
    for host in hosts:
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            s.bind((host, port))
        except OSError as error:
            for other in (*out, s):
                other.close()
            raise SystemExit(f"cannot use {host}:{port} ({error.strerror}). Is the backend already running?") from None
        out.append(s)
    return out


class OnlyOrigins:
    """Refuses a browser page from any other address, for calls and for live updates."""

    def __init__(self, app, origins):
        self.app, self.origins = app, {o.lower() for o in origins}

    async def __call__(self, scope, receive, send):
        if scope["type"] in ("http", "websocket"):
            origin = next((v.decode("latin-1") for k, v in scope["headers"] if k == b"origin"), None)
            if origin is not None and origin.lower() not in self.origins:
                if scope["type"] == "websocket":
                    await receive()
                    return await send({"type": "websocket.close", "code": 1008})
                body = json.dumps({"detail": "this address is not in RAAHI_FRONTEND_ORIGINS"}).encode()
                await send({"type": "http.response.start", "status": 403, "headers": [(b"content-type", b"application/json"),
                                                                                       (b"content-length", str(len(body)).encode())]})
                return await send({"type": "http.response.body", "body": body})
        await self.app(scope, receive, send)
