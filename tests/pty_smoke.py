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


# Keys that open each mode, and text that shows it is open.
MODES = {
    "picker": (b"i", b"Enter apply"),
    "filter": (b"/", b"Enter apply"),
    "inspector": (b"\r", b"Command line"),
    "help": (b"?", b"keys & metrics"),
}


def exercise(exit_key, mode=None):
    master, slave = pty.openpty()
    original = termios.tcgetattr(slave)
    fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", 40, 120, 0, 0))
    process = subprocess.Popen(
        [str(BINARY)], stdin=slave, stdout=slave, stderr=slave,
        env={**os.environ, "TERM": "xterm-256color", "COLORTERM": "truecolor"},
    )
    transcript = bytearray()

    def resize(rows, cols):
        transcript.clear()
        fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", rows, cols, 0, 0))
        os.kill(process.pid, signal.SIGWINCH)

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
            resize(18, 60)
            until(b"Resize")
            resize(40, 120)
            until(b"processes")
            # An open mode is hidden by the resize prompt and comes back with it.
            for keys, shown in MODES.values():
                os.write(master, keys)
                until(shown)
                resize(18, 60)
                until(b"Resize")
                os.write(master, b"\r")  # neither applies nor closes while hidden
                time.sleep(0.2)
                resize(40, 120)
                until(shown)
                os.write(master, b"\x1b")
                time.sleep(0.3)
                transcript.clear()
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
            transcript.clear()  # the process panel already has a double border
            os.write(master, b"1")
            until("╔═".encode())
            os.write(master, b"4\r")
            until(b"Command line")
            os.write(master, b"q")  # consumed by the popup, must not quit
            os.write(master, b"\x1b")
            time.sleep(0.3)
            assert process.poll() is None, "q quit from inside the inspector"
            os.write(master, b" mnjkc ")
        if mode:
            keys, shown = MODES[mode]
            os.write(master, keys)
            until(shown)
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
    for mode in MODES:
        exercise(b"\x03", mode)
    snapshot = subprocess.run([str(BINARY), "--once"], capture_output=True, timeout=8, check=True)
    assert b"processes" in snapshot.stdout and b"2 mem" in snapshot.stdout
    assert b"\x1b" not in snapshot.stdout, "plain snapshot contains escape sequences"
    no_tty = subprocess.run([str(BINARY)], capture_output=True, timeout=8)
    assert no_tty.returncode == 1 and b"interactive terminal required" in no_tty.stderr
    print("PTY smoke passed: resize, pause, help, picker, filter, inspector, focus, sorting, q, Ctrl-C from every mode, SIGTERM, terminal restoration")
