"""Exercise the built monitor in a real PTY without third-party packages."""
import fcntl
import os
import pathlib
import pty
import select
import signal
import struct
import subprocess
import termios
import time

BINARY = pathlib.Path(__file__).resolve().parents[1] / "btop-blood"


def exercise(exit_key, picking=False, filtering=False):
    master, slave = pty.openpty()
    original = termios.tcgetattr(slave)
    fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", 40, 120, 0, 0))
    process = subprocess.Popen(
        [str(BINARY)], stdin=slave, stdout=slave, stderr=slave,
        env={**os.environ, "TERM": "xterm-256color", "COLORTERM": "truecolor"},
    )
    transcript = bytearray()

    def until(fragment):
        deadline = time.monotonic() + 8
        while time.monotonic() < deadline:
            if select.select([master], [], [], 0.1)[0]:
                transcript.extend(os.read(master, 65536))
            if fragment in transcript:
                return
            if process.poll() is not None:
                break
        raise AssertionError(f"missing {fragment!r}; exit={process.poll()}; tail={transcript[-1000:]!r}")

    try:
        until(b"processes")
        assert termios.tcgetattr(slave) != original, "monitor never entered raw mode"
        if exit_key == b"q":
            os.write(master, b" ")
            until(b"PAUSED")
            os.write(master, b"?")
            until(b"keys & metrics")
            os.write(master, b"\x1b")
            time.sleep(0.3)  # let the decoder expire the lone Escape
            os.write(master, b"i")
            until(b"Enter apply")
            until(b"Auto (active")
            os.write(master, b"q")  # consumed by the picker, must not quit
            os.write(master, b"\x1b")
            time.sleep(0.3)
            assert process.poll() is None, "q quit from inside the picker"
            fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", 18, 60, 0, 0))
            os.kill(process.pid, signal.SIGWINCH)
            until(b"Resize")
            transcript.clear()
            fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", 40, 120, 0, 0))
            os.kill(process.pid, signal.SIGWINCH)
            until(b"processes")
            os.write(master, b"/")
            until(b"Enter apply")
            os.write(master, b"qzjk?m")  # command keys are filter text here
            until(b"qzjk?m")
            until(b"No matching processes")
            assert process.poll() is None, "q quit from inside the filter editor"
            os.write(master, b"\r")
            until(b"Esc clears")
            os.write(master, b"\x1b")
            time.sleep(0.3)
            os.write(master, b" mnjkc ")
        if picking:
            os.write(master, b"i")
            until(b"Enter apply")
        if filtering:
            os.write(master, b"/")
            until(b"Enter apply")
        if exit_key == b"SIGTERM":
            os.kill(process.pid, signal.SIGTERM)
        else:
            os.write(master, exit_key)
        status = process.wait(timeout=8)
        if exit_key != b"SIGTERM":
            assert status == 0, f"exit={status}"
        else:
            assert status != 0, "SIGTERM should terminate the monitor"
        assert termios.tcgetattr(slave) == original, "terminal mode was not restored"
    finally:
        if process.poll() is None:
            process.kill()
            process.wait()
        os.close(master)
        os.close(slave)


if __name__ == "__main__":
    for key in (b"q", b"\x03", b"SIGTERM"):
        exercise(key)
    exercise(b"\x03", picking=True)
    exercise(b"\x03", filtering=True)
    snapshot = subprocess.run([str(BINARY), "--once"], capture_output=True, timeout=8, check=True)
    assert b"processes" in snapshot.stdout and b"memory" in snapshot.stdout
    assert b"\x1b" not in snapshot.stdout, "plain snapshot contains escape sequences"
    no_tty = subprocess.run([str(BINARY)], capture_output=True, timeout=8)
    assert no_tty.returncode == 1 and b"interactive terminal required" in no_tty.stderr
    print("PTY smoke passed: resize, pause, help, picker, filter, sorting, q, Ctrl-C, SIGTERM, terminal restoration")
