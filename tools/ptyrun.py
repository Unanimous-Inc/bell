"""Run a program in a pty of a fixed size, feed it keys on a timeline, and
keep the screen it showed at each step.

    ptyrun.py --cols 100 --rows 30 --out frames.json \
        --step 400 --step 'q' -- ./app

Each `--step` is milliseconds to wait and then a string to type (JSON-escaped
is fine: "\\u001b[B" is a down arrow). A step of the form `resize:100x30`
resizes the pty and sends SIGWINCH instead of typing.
"""
import argparse
import fcntl
import json
import os
import pty
import select
import signal
import struct
import sys
import termios
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from vt import Parser


def unescape(text):
    """\u001b, \x1b, \n, \t and \\ in a step, so a key sequence can be written
    the way it reads."""
    out = []
    i = 0
    while i < len(text):
        ch = text[i]
        if ch == "\\" and i + 1 < len(text):
            nxt = text[i + 1]
            if nxt == "u" and i + 5 < len(text) + 1:
                out.append(chr(int(text[i + 2:i + 6], 16)))
                i += 6
                continue
            if nxt == "x" and i + 3 < len(text) + 1:
                out.append(chr(int(text[i + 2:i + 4], 16)))
                i += 4
                continue
            mapping = {"n": "\n", "t": "\t", "r": "\r", "e": "\x1b", "\\": "\\", "0": "\x00"}
            if nxt in mapping:
                out.append(mapping[nxt])
                i += 2
                continue
        out.append(ch)
        i += 1
    return "".join(out)


def set_size(fd, cols, rows):
    fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", rows, cols, 0, 0))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cols", type=int, default=100)
    ap.add_argument("--rows", type=int, default=30)
    ap.add_argument("--out", default="frames.json")
    ap.add_argument("--raw", default="")
    ap.add_argument("--total", type=float, default=20.0, help="seconds before the harness ends the program")
    ap.add_argument("--step", action="append", default=[])
    ap.add_argument("--label", action="append", default=[])
    ap.add_argument("cmd", nargs=argparse.REMAINDER)
    args = ap.parse_args()

    cmd = args.cmd[1:] if args.cmd and args.cmd[0] == "--" else args.cmd
    if not cmd:
        print("no command", file=sys.stderr)
        return 2

    steps = []
    for spec in args.step:
        delay, _, text = spec.partition(":")
        steps.append((float(delay) / 1000.0, text))
    labels = args.label

    master, slave = pty.openpty()
    set_size(slave, args.cols, args.rows)
    pid = os.fork()
    if pid == 0:
        os.setsid()
        fcntl.ioctl(slave, termios.TIOCSCTTY, 0)
        os.dup2(slave, 0)
        os.dup2(slave, 1)
        os.dup2(slave, 2)
        os.close(master)
        if slave > 2:
            os.close(slave)
        env = dict(os.environ)
        env["TERM"] = env.get("CAPTURE_TERM", "xterm-256color")
        env.pop("NO_COLOR", None)
        os.execvpe(cmd[0], cmd, env)
        os._exit(127)

    os.close(slave)
    parser = Parser(args.cols, args.rows)
    raw = b""
    shots = []
    cols, rows = args.cols, args.rows
    start = time.time()
    deadline = start + args.total
    pending = list(steps)
    next_at = start + (pending[0][0] if pending else 0)
    step_index = 0
    exited = None
    while True:
        now = time.time()
        if now >= deadline:
            break
        if pending and now >= next_at:
            delay, text = pending.pop(0)
            if text.startswith("resize:"):
                dims = text[7:].split("x")
                cols, rows = int(dims[0]), int(dims[1])
                set_size(master, cols, rows)
                parser.screen.resize(cols, rows)
                os.kill(pid, signal.SIGWINCH)
            elif text.startswith("sig:"):
                os.kill(pid, getattr(signal, text[4:]))
            elif text:
                os.write(master, unescape(text).encode("utf-8"))
            label = labels[step_index] if step_index < len(labels) else (text if text else "step %d" % step_index)
            step_index += 1
            # let the program paint the frame this step caused
            settle_at = time.time() + 0.6
            while time.time() < settle_at:
                r, _, _ = select.select([master], [], [], 0.02)
                if r:
                    try:
                        data = os.read(master, 65536)
                    except OSError:
                        data = b""
                    if not data:
                        break
                    raw += data
                    parser.feed(data)
            shots.append(parser.screen.as_json(label))
            if pending:
                next_at = time.time() + pending[0][0]
            continue
        r, _, _ = select.select([master], [], [], 0.02)
        if r:
            try:
                data = os.read(master, 65536)
            except OSError:
                data = b""
            if not data:
                exited = True
            else:
                raw += data
                parser.feed(data)
        else:
            done, status = os.waitpid(pid, os.WNOHANG)
            if done == pid:
                exited = True
                # drain
                while True:
                    r, _, _ = select.select([master], [], [], 0.05)
                    if not r:
                        break
                    try:
                        data = os.read(master, 65536)
                    except OSError:
                        break
                    if not data:
                        break
                    raw += data
                    parser.feed(data)
                break

    shots.append(parser.screen.as_json("final"))
    try:
        os.kill(pid, signal.SIGKILL)
        os.waitpid(pid, 0)
    except OSError:
        pass
    os.close(master)

    with open(args.out, "w") as f:
        json.dump({"steps": shots, "cols": args.cols, "rows": args.rows}, f)
    if args.raw:
        with open(args.raw, "wb") as f:
            f.write(raw)
    print("frames=%d bytes=%d out=%s" % (len(shots), len(raw), args.out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
