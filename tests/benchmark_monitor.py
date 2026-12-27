"""Time the built monitor in a real 144x44 PTY: first paint, each live tick, key response, memory.

A tick is seen from outside: it is a frame that took many reads to make. It is timed from the
last moment the monitor's read-syscall count had not yet moved to the arrival of the frame's
last byte, so a late observer lengthens a tick and never shortens it. Nothing is added to the
monitor to measure it.
"""
import argparse
import os
import random
import re
import subprocess
import sys
import time

sys.dont_write_bytecode = True
from pty_smoke import Monitor  # noqa: E402

ROWS, COLS = 44, 144
# Milliseconds, from the Classic+ interface spec.
BUDGETS = {"first paint": 500, "sample and paint": 200, "input": 250}
# A tick reads several files for every process; a redraw after a key reads almost nothing.
TICK_READS = 100


def reads(pid):
    with open(f"/proc/{pid}/io") as source:
        for line in source:
            if line.startswith("syscr:"):
                return int(line.split()[1])
    raise AssertionError("no read count")


def resident(pid):
    with open(f"/proc/{pid}/status") as source:
        for line in source:
            if line.startswith("VmRSS:"):
                return int(line.split()[1])
    raise AssertionError("no resident size")


def percentile(values, share):
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, max(0, round(share * len(ordered) + 0.5) - 1))]


class Ticks:
    """Times ticks from the monitor's read count and the arrival of its output."""

    def __init__(self, now, count):
        self.mark = count  # reads made up to the end of the last frame
        self.idle = now  # latest time the count was still at the mark
        self.frame = None  # (arrival of the latest byte, reads by then)
        self.sampling = False

    def see(self, now, count, output):
        """Return (whether a tick has just started, milliseconds of a tick that just ended)."""
        taken = None
        if self.frame and not output and now - self.frame[0] > 0.003:
            arrived, made = self.frame
            if made - self.mark > TICK_READS:
                taken = (arrived - self.idle) * 1000
            self.mark, self.idle, self.frame, self.sampling = made, arrived, None, False
        if output:
            self.frame = (now, count)
        elif count == self.mark and not self.frame:
            self.idle = now
        started = not self.sampling and not self.frame and count - self.mark > TICK_READS
        self.sampling = self.sampling or started
        return started, taken


def first_paints(count):
    taken = []
    for _ in range(count):
        started = time.monotonic()
        run = Monitor(ROWS, COLS)
        try:
            while "● LIVE" not in run.screen.text():  # the footer, on the last row
                run.read(0.001)
                assert time.monotonic() - started < 8, "no first paint"
            painted = time.monotonic()
            while run.read(0.003):
                painted = time.monotonic()
            taken.append((painted - started) * 1000)
            run.key(b"q")
            assert run.finish() == 0
        finally:
            run.close()
    return taken


def observe(duration):
    """Run for `duration` seconds, sending a focus key every few seconds."""
    ticks, keys, boundary_keys, memory, tasks = [], [], [], [], []
    run = Monitor(ROWS, COLS)
    try:
        run.start()
        pid = run.process.pid
        began = time.monotonic()
        watch = Ticks(began, reads(pid))
        pending = None  # (sent at, text that answers it, list to add to)
        next_key, next_memory, sent = began + 2, began, 0
        while (now := time.monotonic()) - began < duration:
            assert run.process.poll() is None, "the monitor exited"
            output = run.read(0.0005)
            now = time.monotonic()
            started, taken = watch.see(now, reads(pid), output)
            if taken is not None:
                ticks.append(taken)
                found = re.search(r"(\d+) tasks", run.screen.text())
                if found:
                    tasks.append(int(found.group(1)))
            if pending and pending[1] in run.screen.text():
                pending[2].append((now - pending[0]) * 1000)
                pending = None
                next_key = now + 1.5 + random.random()
            # Every second key waits for a tick to start, the worst moment to arrive.
            elif not pending and now >= next_key and (sent % 2 == 0 or started):
                memory_focused = "╔═ 2 mem" in run.screen.text()
                pane, title = (b"4", "╔═ 4 proc") if memory_focused else (b"2", "╔═ 2 mem")
                pending = (time.monotonic(), title, boundary_keys if sent % 2 else keys)
                run.key(pane)
                sent += 1
            if now >= next_memory:
                memory.append((now - began, resident(pid)))
                next_memory += 1
        run.key(b"q")
        assert run.finish() == 0
    finally:
        run.close()
    return ticks, keys, boundary_keys, memory, tasks


def report(name, values, budget):
    if not values:
        print(f"{name:28} n=   0  not measured; run longer")
        return False
    worst = percentile(values, 0.95)
    print(f"{name:28} n={len(values):4}  p50={percentile(values, 0.5):7.1f}  p95={worst:7.1f}  "
          f"max={max(values):7.1f} ms  budget {budget} ms  {'PASS' if worst <= budget else 'FAIL'}")
    return worst <= budget


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--duration", type=float, default=600, help="seconds to run (default 600)")
    parser.add_argument("--starts", type=int, default=20, help="launches timed for first paint")
    parser.add_argument("--extra", type=int, default=0, help="idle processes to add to the workload")
    options = parser.parse_args()
    sleepers = []
    try:
        for _ in range(options.extra):
            sleepers.append(subprocess.Popen(["sleep", str(int(options.duration) + 300)]))
        paints = first_paints(options.starts)
        ticks, keys, boundary_keys, memory, tasks = observe(options.duration)
    finally:
        for process in sleepers:
            process.kill()
        for process in sleepers:
            process.wait()

    sampled = f"{min(tasks)}-{max(tasks)}" if tasks else "unknown"
    print(f"{COLS}x{ROWS} PTY, {options.duration:.0f} s, {options.extra} added processes, "
          f"{sampled} processes sampled")
    passed = [
        report("first paint (warm cache)", paints, BUDGETS["first paint"]),
        report("live sample and paint", ticks, BUDGETS["sample and paint"]),
        report("key, any moment", keys, BUDGETS["input"]),
        report("key, as a tick starts", boundary_keys, BUDGETS["input"]),
    ]
    # One row a minute shows whether resident memory settles; histories are full at 180 s.
    print("resident KiB at seconds:", "  ".join(f"{int(at)}:{kib}" for at, kib in memory[::60] + memory[-1:]))
    later = [kib for at, kib in memory if at >= min(240, options.duration / 2)]
    if later:
        print(f"resident KiB after warm-up: min={min(later)} max={max(later)} "
              f"first={later[0]} last={later[-1]}")
    else:
        print("resident KiB after warm-up: not measured; run longer")
    return 0 if all(passed) else 1


if __name__ == "__main__":
    sys.exit(main())
