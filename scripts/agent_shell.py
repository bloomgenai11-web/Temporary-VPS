#!/usr/bin/env python3
"""Talk to one vps-once shell. Standard library only.

Usage:
  python3 scripts/agent_shell.py https://NAME-3001.app.github.dev "uname -a"
"""

import base64
import json
import os
import socket
import ssl
import sys
import time
from urllib.parse import urlparse
from urllib.request import Request, urlopen


def health(base):
    req = Request(base.rstrip("/") + "/api/health")
    with urlopen(req, timeout=20) as res:
        return json.loads(res.read().decode())


def wait_ready(base, seconds=600):
    deadline = time.time() + seconds
    last = None
    while time.time() < deadline:
        try:
            data = health(base)
            last = data
            if data.get("ok"):
                return data
        except Exception as exc:
            last = str(exc)
        time.sleep(5)
    raise SystemExit("shell did not become ready: " + str(last))


def connect(base):
    parsed = urlparse(base)
    host = parsed.hostname
    port = 443 if parsed.scheme == "https" else 80
    raw = socket.create_connection((host, port), timeout=30)
    if parsed.scheme == "https":
        raw = ssl.create_default_context().wrap_socket(raw, server_hostname=host)
    key = base64.b64encode(os.urandom(16)).decode()
    req = (
        "GET /term HTTP/1.1\r\n"
        "Host: %s\r\n"
        "Upgrade: websocket\r\n"
        "Connection: Upgrade\r\n"
        "Sec-WebSocket-Key: %s\r\n"
        "Sec-WebSocket-Version: 13\r\n\r\n" % (host, key)
    )
    raw.sendall(req.encode())
    buf = b""
    while b"\r\n\r\n" not in buf:
        chunk = raw.recv(4096)
        if not chunk:
            raise SystemExit("websocket handshake failed")
        buf += chunk
    head = buf.split(b"\r\n\r\n", 1)[0].decode("latin1")
    if "101" not in head.split("\r\n", 1)[0]:
        raise SystemExit("websocket rejected: " + head.split("\r\n", 1)[0])
    return raw


def send_frame(sock, text):
    data = text.encode()
    mask = os.urandom(4)
    header = bytearray([0x81])
    n = len(data)
    if n < 126:
        header.append(0x80 | n)
    else:
        header.append(0x80 | 126)
        header.extend(n.to_bytes(2, "big"))
    header.extend(mask)
    sock.sendall(bytes(header) + bytes(b ^ mask[i % 4] for i, b in enumerate(data)))


def read_frames(sock, seconds):
    sock.settimeout(0.5)
    end = time.time() + seconds
    out = bytearray()
    buf = bytearray()
    while time.time() < end:
        try:
            chunk = sock.recv(65536)
        except socket.timeout:
            continue
        if not chunk:
            break
        buf.extend(chunk)
        while True:
            if len(buf) < 2:
                break
            opcode = buf[0] & 0x0F
            ln = buf[1] & 0x7F
            pos = 2
            if ln == 126:
                if len(buf) < 4:
                    break
                ln = int.from_bytes(buf[2:4], "big")
                pos = 4
            elif ln == 127:
                if len(buf) < 10:
                    break
                ln = int.from_bytes(buf[2:10], "big")
                pos = 10
            if len(buf) < pos + ln:
                break
            payload = bytes(buf[pos : pos + ln])
            del buf[: pos + ln]
            if opcode in (1, 2):
                out.extend(payload)
                end = time.time() + 1.5
            elif opcode == 8:
                return out
    return out


def main():
    if len(sys.argv) != 3:
        raise SystemExit("usage: agent_shell.py BASE_URL COMMAND")
    base, command = sys.argv[1], sys.argv[2]
    info = wait_ready(base)
    left = int(info.get("leftMs") or 0) // 1000
    sys.stderr.write("left %ss machine %s\n" % (left, info.get("machine")))
    sock = connect(base)
    read_frames(sock, 2)
    send_frame(sock, '{"t":"resize","cols":80,"rows":24}')
    marker = "__AGENT_%d__" % int(time.time())
    send_frame(sock, command.rstrip("\n") + "\nprintf '\\n%s\\n'\n" % marker)
    output = read_frames(sock, 30).decode("utf-8", "replace")
    if marker in output:
        output = output.split(marker, 1)[0]
    sys.stdout.write(output)
    sock.close()


if __name__ == "__main__":
    main()
