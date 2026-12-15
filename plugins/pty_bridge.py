import fcntl
import os
import pty
import select
import signal
import socket
import struct
import sys
import termios


def set_size(fd, cols, rows):
    winsize = struct.pack("HHHH", rows, cols, 0, 0)
    fcntl.ioctl(fd, termios.TIOCSWINSZ, winsize)


def main():
    srv = socket.socket()
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(("127.0.0.1", 0))
    srv.listen(1)
    srv.setblocking(False)
    sys.stdout.buffer.write(("PORT %s\n" % srv.getsockname()[1]).encode())
    sys.stdout.buffer.flush()

    pid, fd = pty.fork()
    if pid == 0:
        os.environ["TERM"] = "xterm-256color"
        os.environ["PS1"] = r"\u@machine:\w\$ "
        os.execvp("bash", ["bash", "-i"])
        os._exit(1)

    flags = fcntl.fcntl(sys.stdin.fileno(), fcntl.F_GETFL)
    fcntl.fcntl(sys.stdin.fileno(), fcntl.F_SETFL, flags | os.O_NONBLOCK)
    ctrl = None
    pending = b""
    while True:
        watch = [fd, sys.stdin, srv]
        if ctrl is not None:
            watch.append(ctrl)
        ready, _, _ = select.select(watch, [], [], 1.0)
        if srv in ready:
            if ctrl is not None:
                ctrl.close()
            try:
                ctrl, _ = srv.accept()
                ctrl.setblocking(False)
            except BlockingIOError:
                ctrl = None
        if ctrl is not None and ctrl in ready:
            try:
                chunk = ctrl.recv(256)
            except BlockingIOError:
                chunk = b""
            if not chunk:
                ctrl.close()
                ctrl = None
            else:
                pending += chunk
                while b"\n" in pending:
                    line, pending = pending.split(b"\n", 1)
                    parts = line.decode("utf-8", "ignore").split()
                    if len(parts) >= 2 and parts[0].isdigit() and parts[1].isdigit():
                        set_size(fd, int(parts[0]), int(parts[1]))
                        try:
                            os.kill(pid, signal.SIGWINCH)
                        except OSError:
                            pass
        if sys.stdin in ready:
            try:
                data = os.read(sys.stdin.fileno(), 8192)
            except OSError:
                break
            if not data:
                break
            os.write(fd, data)
        if fd in ready:
            try:
                data = os.read(fd, 8192)
            except OSError:
                break
            if not data:
                break
            os.write(sys.stdout.fileno(), data)
            sys.stdout.flush()


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
