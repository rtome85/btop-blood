"""Exercise the built monitor in a real PTY without third-party packages.

Assertions read a small emulated screen, so they are about what is visible rather than which
bytes the renderer happened to send.
"""
import codecs
import contextlib
import fcntl
import os
import pathlib
import pty
import re
import select
import shutil
import signal
import struct
import subprocess
import tempfile
import termios
import time
import unicodedata

BINARY = pathlib.Path(__file__).resolve().parents[1] / "btop-blood"
ENV = {**os.environ, "TERM": "xterm-256color", "COLORTERM": "truecolor"}
ENV.pop("NO_COLOR", None)
ENV.pop("BLOOD_TERM_GLYPHS", None)

# Keys that open each mode, and text that shows it is open.
MODES = {
    "picker": (b"i", "Auto (active"),
    "filter": (b"/", "type to filter"),
    "inspector": (b"\r", "Command line"),
    "help": (b"?", "keys & metrics"),
}

# Argument of the processes this test starts; it must never reach a snapshot.
SECRET = "918273"

SEQUENCE = re.compile(
    r"\x1b(?:\[([0-?]*)([ -/]*)([@-~])"  # CSI
    r"|\][^\x07\x1b]*(?:\x07|\x1b\\)"  # OSC
    r"|[P_^][^\x1b]*\x1b\\"  # DCS and friends
    r"|[^\[\]P_^])"
)


def cells(char):
    if unicodedata.combining(char):
        return 0
    return 2 if unicodedata.east_asian_width(char) in "WF" else 1


class Screen:
    """The subset of a terminal that the renderer uses. Anything else fails the test."""

    def __init__(self, rows, cols):
        self.pending = ""
        self.resize(rows, cols)

    def resize(self, rows, cols):
        self.rows, self.cols = rows, cols
        self.grid = [[" "] * cols for _ in range(rows)]
        self.row = self.col = 0

    def text(self):
        return "\n".join("".join(line) for line in self.grid)

    def feed(self, data):
        data = self.pending + data
        at = 0
        while at < len(data):
            char = data[at]
            if char == "\x1b":
                match = SEQUENCE.match(data, at)
                if not match:
                    break  # the rest has not arrived yet
                if match.group(3):
                    self.control(match.group(1), match.group(2), match.group(3))
                at = match.end()
                continue
            if char == "\r":
                self.col = 0
            elif char == "\n":
                self.row = min(self.rows - 1, self.row + 1)
            elif char == "\b":
                self.col = max(0, self.col - 1)
            elif char >= " ":
                self.put(char)
            else:
                raise AssertionError(f"screen emulator does not know control {char!r}")
            at += 1
        self.pending = data[at:]

    def put(self, char):
        width = cells(char)
        if width and self.row < self.rows and self.col + width <= self.cols:
            self.grid[self.row][self.col] = char
            if width == 2:
                self.grid[self.row][self.col + 1] = ""
            self.col += width

    def erase(self, start, end):
        for col in range(start, min(end, self.cols)):
            self.grid[self.row][col] = " "

    def control(self, params, middle, final):
        if params[:1] in ("?", ">", "=", "<") or middle:
            return  # modes and queries do not draw
        numbers = [int(n) if n else 0 for n in params.split(";")]
        count = max(1, numbers[0])
        if final in "Hf":
            column = numbers[1] if len(numbers) > 1 else 0
            self.row, self.col = min(self.rows, count) - 1, min(self.cols, max(1, column)) - 1
        elif final == "G":
            self.col = min(self.cols, count) - 1
        elif final == "d":
            self.row = min(self.rows, count) - 1
        elif final == "A":
            self.row = max(0, self.row - count)
        elif final == "B":
            self.row = min(self.rows - 1, self.row + count)
        elif final == "C":
            self.col = min(self.cols - 1, self.col + count)
        elif final == "D":
            self.col = max(0, self.col - count)
        elif final == "X":
            self.erase(self.col, self.col + count)
        elif final == "K" and numbers[0] == 0:
            self.erase(self.col, self.cols)
        elif final not in "mcur":
            raise AssertionError(f"screen emulator does not know CSI {params}{final}")


class Monitor:
    def __init__(self, rows=40, cols=120):
        self.master, self.slave = pty.openpty()
        self.original = termios.tcgetattr(self.slave)
        self.screen = Screen(rows, cols)
        self.decoder = codecs.getincrementaldecoder("utf-8")()
        self.transcript = bytearray()
        self.set_size(rows, cols)
        self.process = subprocess.Popen(
            [str(BINARY)], stdin=self.slave, stdout=self.slave, stderr=self.slave, env=ENV,
        )

    def set_size(self, rows, cols):
        fcntl.ioctl(self.slave, termios.TIOCSWINSZ, struct.pack("HHHH", rows, cols, 0, 0))

    def read(self, timeout):
        if not select.select([self.master], [], [], timeout)[0]:
            return False
        data = os.read(self.master, 65536)
        self.transcript.extend(data)
        self.screen.feed(self.decoder.decode(data))
        return bool(data)

    def wait(self, shown, what):
        deadline = time.monotonic() + 8
        while time.monotonic() < deadline:
            self.read(0.05)
            if shown(self.screen.text()):
                return
            if self.process.poll() is not None:
                break
        raise AssertionError(f"never showed {what}; exit={self.process.poll()}\n{self.screen.text()}")

    def see(self, fragment):
        self.wait(lambda text: fragment in text, repr(fragment))

    def gone(self, fragment):
        self.wait(lambda text: fragment not in text, f"a screen without {fragment!r}")

    def line(self, pattern):
        """Wait for one row matching `pattern`."""
        self.wait(lambda text: re.search(pattern, text, re.M), f"a row matching {pattern!r}")

    def key(self, data):
        os.write(self.master, data)

    def resize(self, rows, cols):
        self.set_size(rows, cols)
        self.screen.resize(rows, cols)
        os.kill(self.process.pid, signal.SIGWINCH)

    def alive(self, why):
        assert self.process.poll() is None, why

    def start(self):
        self.see("tasks")
        assert termios.tcgetattr(self.slave) != self.original, "monitor never entered raw mode"

    def finish(self):
        """Wait for exit, then check that everything the monitor changed was put back."""
        deadline = time.monotonic() + 8
        while self.process.poll() is None and time.monotonic() < deadline:
            self.read(0.05)
        status = self.process.wait(timeout=1)
        while self.read(0.1):
            pass
        assert termios.tcgetattr(self.slave) == self.original, "terminal mode was not restored"
        for on, off, what in (
            (b"\x1b[?1049h", b"\x1b[?1049l", "alternate screen"),
            (b"\x1b[?25l", b"\x1b[?25h", "cursor"),
            (b"\x1b[?2004h", b"\x1b[?2004l", "bracketed paste"),
        ):
            assert self.transcript.rfind(off) > self.transcript.rfind(on) >= 0, f"{what} not restored"
        return status

    def close(self):
        if self.process.poll() is None:
            self.process.kill()
            self.process.wait()
        for fd in (self.master, self.slave):
            if fd >= 0:
                os.close(fd)


@contextlib.contextmanager
def monitor(rows=40, cols=120):
    run = Monitor(rows, cols)
    try:
        run.start()
        yield run
    finally:
        run.close()


@contextlib.contextmanager
def sentinels():
    """Two processes with names of their own, so filtering and selection are predictable.

    Yields them and a function that starts another.
    """
    with tempfile.TemporaryDirectory() as directory:
        started = []

        def start(name):
            link = os.path.join(directory, name)
            os.symlink(shutil.which("sleep"), link)
            started.append(subprocess.Popen([link, SECRET]))
            return started[-1]

        try:
            yield start("btpsmk-a"), start("btpsmk-b"), start
        finally:
            for process in started:
                process.kill()
                process.wait()


def interfaces():
    return sorted(name for name in os.listdir("/sys/class/net") if name != "lo")


def journey():
    """Filter, select, inspect, close, choose an interface, pause, resume, resize and quit."""
    selected = r"› +{}  +btpsmk-{} "
    with sentinels() as (first, second, start), monitor() as run:
        run.key(b"n")
        run.see("sort: name")

        run.key(b"/")
        run.see("type to filter")
        run.key(b"qzjk?m")  # command keys are text here
        run.see("qzjk?m")
        run.see("No matching processes")
        run.alive("q quit from inside the filter editor")
        run.key(b"\x1b")
        run.gone("type to filter")
        run.see("filter: all")

        run.key(b"/")
        run.see("type to filter")
        run.key(b"btpsmk")
        run.see("2/")
        run.key(b"\r")
        run.see("Esc clears filter")
        run.line(selected.format(first.pid, "a"))
        run.see("1 of 2")
        run.key(b"j")
        run.line(selected.format(second.pid, "b"))
        run.see("2 of 2")

        run.key(b"\r")
        run.see("Command line")
        run.line(rf"PID +{second.pid}\b")
        run.line(r"Program +btpsmk-b")
        run.see(SECRET)
        run.key(b"q")  # consumed by the popup
        run.key(b"\x1b")
        run.gone("Command line")
        run.alive("q quit from inside the inspector")
        run.gone(SECRET)
        run.line(selected.format(second.pid, "b"))

        nics = interfaces()
        run.key(b"i")
        run.see("Auto (active")
        run.key(b"q")  # consumed by the picker
        if nics:
            run.key(b"j\r")
            run.gone("Auto (active")
            run.see("manual · link")
            run.see(f"3 net · {nics[0]}")
        else:
            print("SKIPPED: no non-loopback interface to choose")
            run.key(b"\x1b")
            run.gone("Auto (active")
        run.alive("q quit from inside the picker")
        run.see("╔═ 3 net")  # the picker leaves focus on the network panel
        run.key(b"4")
        run.see("╔═ 4 proc")

        run.key(b" ")
        run.see("● PAUSED")
        third = start("btpsmk-c")
        waited = time.monotonic() + 2.5  # two sampling ticks
        while time.monotonic() < waited:
            run.read(0.05)
        assert "btpsmk-c" not in run.screen.text(), "the list changed while paused"
        run.see("2 of 2")
        run.key(b" ")
        run.see("● LIVE")
        run.see("btpsmk-c")
        run.line(selected.format(second.pid, "b"))
        third.kill()
        third.wait()
        run.gone("btpsmk-c")

        run.resize(23, 79)
        run.see("Resize to at least")
        run.resize(24, 80)
        run.see("2 of 2")
        run.line(rf"› *{second.pid} +btpsmk-b")
        run.resize(40, 120)
        run.line(selected.format(second.pid, "b"))
        run.see("filter: btpsmk")

        # No row action reaches the table from another panel.
        run.key(b"1\rk")
        run.see("╔═ 1 cpu")
        run.see("2 of 2")
        assert "Command line" not in run.screen.text(), "Enter inspected from the CPU panel"
        run.key(b"4")
        run.see("╔═ 4 proc")
        run.line(selected.format(second.pid, "b"))

        run.key(b"\r")
        run.see("Command line")
        second.kill()
        second.wait()
        run.see("Process exited")
        run.gone(SECRET)
        run.key(b"\r")
        run.gone("Process exited")
        run.line(selected.format(first.pid, "a"))

        run.key(b"\x1b")
        run.see("filter: all")
        run.key(b"q")
        assert run.finish() == 0, "q should exit cleanly"


def modes_across_resize():
    """The resize prompt hides an open mode, which neither applies nor closes meanwhile."""
    for keys, shown in MODES.values():
        with monitor() as run:
            run.key(keys)
            run.see(shown)
            run.resize(18, 60)
            run.see("Resize to at least")
            run.key(b"\r")
            time.sleep(0.2)
            run.resize(40, 120)
            run.see(shown)
            run.key(b"\x03")
            assert run.finish() == 0


def exits():
    for keys in (b"q", b"\x03"):
        with monitor() as run:
            run.key(keys)
            assert run.finish() == 0, f"{keys!r} should exit cleanly"
    for keys, shown in MODES.values():
        with monitor() as run:
            run.key(keys)
            run.see(shown)
            run.key(b"\x03")
            assert run.finish() == 0, f"Ctrl-C should quit from {shown}"
    for number in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
        with monitor() as run:
            os.kill(run.process.pid, number)
            assert run.finish() != 0, f"{number.name} should terminate the monitor"


def terminal_loss():
    """With the other side of the terminal gone, the monitor leaves instead of spinning."""
    with monitor() as run:
        os.close(run.master)
        run.master = -1
        # A vanished terminal cannot be inspected, so only the exit is checked.
        assert run.process.wait(timeout=8) == 1, f"exit={run.process.returncode}"


def command_line():
    def run(*args):
        return subprocess.run([str(BINARY), *args], capture_output=True, timeout=8, env=ENV)

    help_text = run("--help")
    assert help_text.returncode == 0 and b"--once" in help_text.stderr and b"q quit" in help_text.stderr
    for args in (["--tree"], ["--once", "--help"]):
        refused = run(*args)
        assert refused.returncode == 1 and b"expected no arguments" in refused.stderr, args
        assert refused.stdout == b""
    no_tty = run()
    assert no_tty.returncode == 1 and b"interactive terminal required" in no_tty.stderr
    assert b"--once" in no_tty.stderr


def quiet_stretch(process):
    """The longest time between two moves of the process's read count, while it runs."""
    longest, count, moved = 0.0, None, None
    deadline = time.monotonic() + 8
    while process.poll() is None:
        assert time.monotonic() < deadline, "--once did not finish"
        try:
            with open(f"/proc/{process.pid}/io") as source:
                latest = next(line for line in source if line.startswith("syscr:"))
        except OSError:
            break  # it has just exited
        now = time.monotonic()
        if latest != count:
            if count is not None:
                longest = max(longest, now - moved)
            count, moved = latest, now
        time.sleep(0.001)
    return longest


def snapshot():
    with sentinels():
        process = subprocess.Popen(
            [str(BINARY), "--once"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=ENV,
        )
        try:
            # Both samples read many files; only the wait between them reads nothing for long.
            waited = quiet_stretch(process)
            output, errors = process.communicate(timeout=8)
        finally:
            process.kill()
    assert process.returncode == 0, f"--once failed: {errors!r}"
    assert waited >= 0.2, f"--once did not wait between its samples ({waited:.3f}s)"
    assert errors == b"" and b"\x1b" not in output, "plain snapshot contains escape sequences"
    text = output.decode()
    lines = text.split("\n")
    assert len(lines) == 41 and lines[-1] == "", f"snapshot is {len(lines) - 1} rows, not 40"
    for line in lines[:-1]:
        assert sum(cells(char) for char in line) == 120, f"row is not 120 cells: {line!r}"
    for fragment in ("tasks", "2 mem", "sort: cpu", "filter: all", "● LIVE"):
        assert fragment in text, f"snapshot lacks {fragment!r}"
    # A second sample gives a CPU reading; no arguments or modes appear.
    assert re.search(r"TOTAL +\d+\.\d%", text), "snapshot has no CPU reading"
    for fragment in (SECRET, "Command line", "PAUSED", "keys & metrics"):
        assert fragment not in text, f"snapshot shows {fragment!r}"


if __name__ == "__main__":
    for check in (journey, modes_across_resize, exits, terminal_loss, command_line, snapshot):
        check()
        print(f"ok {check.__name__}")
    print("PTY smoke passed")
