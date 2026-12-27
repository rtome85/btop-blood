# btop / blood

A btop-inspired, read-only Linux system monitor written in Blood. Live CPU
history and per-core meters, AMD CPU sensors and GPU readings, memory and swap, the root
filesystem, one network interface, and a filterable process table with a read-only inspector, in a dark
palette with rounded panels.

The screen follows the `Classic+` design. Its build tasks and what is still open for
review are in [the task list](docs/tasks/todo.md).

## Run

Requires Linux with `/proc`, Blood 0.0.23, Clang 16+, and Make. Python 3 is
used only by the PTY test and benchmark. This workspace already has the compiler in
`.blood/`; for a fresh checkout, follow [Blood setup](#blood-setup) first.

```sh
make run
```

Or build and launch separately:

```sh
make
./btop-blood
```

Use a terminal of at least **80 × 24** cells. Resizing is automatic; smaller
windows show a resize prompt. From **120 × 36** every readout is shown; below that there
are fewer core meters, no User column and no network totals, and memory and disks share one
column. The layout is drawn for 144 × 44.

Colour follows the terminal: truecolor, 256, 16 or none (`NO_COLOR`). Selection and focus are
also marked without colour. For a terminal or font without box-drawing glyphs, set
`BLOOD_TERM_GLYPHS=ascii` (`TERM=dumb` does the same). For a plain, non-interactive 120 × 40 snapshot:

```sh
./btop-blood --once
```

`./btop-blood --help` prints the controls. The app samples once per second and
restores terminal settings on quit and termination signals.

## Keys

| Key | Action |
| --- | --- |
| `q`, Ctrl-C | Quit (only Ctrl-C while something is open) |
| Space | Pause or resume sampling |
| `1` / `2` / `3` / `4` | Focus CPU / memory / network / processes (double border) |
| `c` / `m` / `n` | Focus processes and sort by CPU / resident memory / name |
| ↑ / ↓, `k` / `j` | Move the process selection (process focus) |
| Enter | Inspect the selected process (process focus): ↑ / ↓ scroll, Enter or Esc close |
| `/` | Focus processes and filter them: type, Enter keep, Esc cancel, Ctrl-U clear |
| `i` | Focus network and choose the interface: ↑ / ↓, Enter apply, Esc cancel |
| `?` | Help: ↑ / ↓ scroll, `?` or Esc close |
| Esc | Clear the filter |

While the filter, inspector, picker or help is open, other keys do nothing
there (in the filter they are text); only Ctrl-C still quits.

## Metrics

- CPU uses deltas from `/proc/stat`, counting iowait as idle and excluding the
  duplicate guest counters. Cores are matched by kernel id. The graph covers the
  last 60 seconds, keeping peaks and leaving gaps where nothing was measured.
  Short windows show fewer per-core meters.
- `--` means a value is not known: warming up after start, resume or a counter
  reset, or not reported by the kernel. `STALE` marks a group whose last read
  failed; its old values stay on screen until a read succeeds. Pause freezes
  sampling while the clock and keys stay live.
- Process CPU uses one core as 100%, so multithreaded processes may exceed 100%.
  PID start times prevent spikes from PID reuse. Resident memory uses the OS
  page size. Exited, inaccessible, or malformed process entries are skipped, so
  the count is of processes sampled, not of threads, although the full layout labels it
  `tasks` as the design does. The user column
  (wider windows) is the effective user from `/etc/passwd`; other accounts show
  their UID and `--` means it could not be read. No NSS or network lookup.
- The highlight stays on the top row until you press ↑ or ↓. From then on it
  stays on that process, not its row: the list scrolls to keep it visible as the
  order changes, and takes the same row if the process exits. Processes without a
  CPU reading sort last.
- The filter matches program name, PID or user as literal text, ignoring case
  for ASCII letters only, up to 128 bytes. Arguments are not searched.
- The inspector reads `/proc/<pid>/cmdline` (first 8 KiB) only while open, and
  checks the process start time before and after, so a reused PID shows
  `Process exited` instead. Arguments are never stored, logged or included in
  `--once`. While paused its numbers stay frozen.
- Memory used is total minus `MemAvailable`; cache is `Cached + SReclaimable -
  Shmem` and overlaps the other figures. Values use binary units.
- Network shows one non-loopback interface, never a sum. Auto picks the up
  interface on the lowest-metric IPv4 default route, then IPv6, then the first up
  interface by name. It is a heuristic, not policy routing, and does not see
  through VPNs. Rates use actual elapsed monotonic time; totals are the
  interface's own counters. Switching interfaces or a counter reset starts again.
  A manual choice lasts for the session and shows `unavailable` if it goes away.
- Root capacity comes from `statvfs("/")`; used includes reserved blocks, so
  used and available can add up to less than the total. I/O counts only the one
  block device behind `/` (the mapper device for an encrypted root, the sole
  member for btrfs). Overlay, tmpfs, network and multi-device roots show
  `I/O N/A`. Small windows omit root capacity and traffic first.
- CPU clock is the mean of the online CPUs' CPUFreq readings; `~` marks one that
  includes the governor's requested frequency. Temperature is `k10temp`, labelled
  `Tdie` or `Tctl` as the driver reports it. Power is shown only on an APU, as
  `SoC`, because it covers the CPU and GPU together; there is no CPU-only figure.
- The GPU is one `amdgpu` device: the boot display, else the lowest PCI address.
  VRAM is the driver's reported figure, without shared (GTT) memory. Anything
  unreadable shows `N/A`; `?` says why. Other vendors are not read.
- Metrics reflect the available Linux `/proc` namespace. Containers may expose
  host-wide CPU/memory alongside a restricted process list. No data is sent
  anywhere, and the monitor never signals or modifies processes.

## Verify

```sh
make test
make check
```

`make test` runs both. Blood tests cover parsing, CPU accounting, PID reuse, memory, interface counters
and Auto selection, the interface picker, the libc boundary, root filesystem,
GPU and CPU sensor discovery, process users and selection, keyboard handling,
sorting, filtering, inspection, focus and mode routing, and rendering at several sizes and on a
machine without sensors. The Python PTY test reads an emulated screen: it filters, selects,
inspects, chooses an interface, pauses, resizes and quits, checks terminal restoration after
`q`, Ctrl-C and termination signals, and checks the command line and `--once`. `make check` runs
Blood check and lint.

Two benchmarks are separate from the tests:

```sh
make bench                             # parsing, sorting, drawing and encoding on fixed data
python3 tests/benchmark_monitor.py     # first paint, live ticks, key response and memory, 10 min
```

`--duration`, `--starts` and `--extra` (idle processes to add) shorten or load the second one. On
a Ryzen 7 8745HS with about 1000 processes it measured well inside the targets of 500 ms to
first paint, 200 ms per sample and 250 ms to answer a key.

The only dependency is Blood's first-party `terminal` package (plus its
transitive `ansi` and `ui.tokens` packages), pinned by `package.lock`.

## Blood setup

The local compiler and generated executable are excluded from Git. From the
repository root, download and inspect the official installer, then install
the pinned version locally:

```sh
curl -fL https://raw.githubusercontent.com/anomalyco/blood/HEAD/tools/install/install.sh -o /tmp/blood-install.sh
less /tmp/blood-install.sh
sh /tmp/blood-install.sh --version 0.0.23 --root "$PWD/.blood"
```

The installer verifies the release archive's SHA-256 checksum. The
[0.0.23 release](https://github.com/anomalyco/blood/releases/tag/v0.0.23)
lists supported hosts and downloads. To use the compiler directly:

```sh
export PATH="$PWD/.blood/bin:$PATH"
```

If Blood is already on your PATH, use `make BLOOD=blood run` instead.

The bundled [Blood skill](.blood/default/share/skill/SKILL.md) and its references
are available offline. Use `blood test` while editing; finish with `blood check`,
`blood lint`, and `blood build`. Blood keeps its compiler/package caches outside
the checkout; a fresh user cache requires network access to fetch the locked
terminal packages.

## Design proposals

These files are kept locally and are not in the repository, so the links work only in a
checkout that has them. The editable [Pen document](docs/btop-variants.pen) contains three directions based
on the btop reference. [Compare them in the PDF](design-previews/comparison.pdf).

| Variant | Direction | Preview |
| --- | --- | --- |
| Classic+ | Familiar btop layout, dense telemetry, aligned process columns | [PNG](design-previews/classic-plus.png) |
| Signal | Larger history graphs, hardware rail, top-process summary | [PNG](design-previews/signal.png) |
| Process Lab | Process workspace with a selected-process inspector | [PNG](design-previews/process-lab.png) |

These are static concepts with illustrative telemetry. Tree mode and the persistent inspector panel shown in
the designs are not planned for this version. The executable follows Classic+ and supports the
keys documented above.

## Limitations

This version omits other disks and GPUs (including Intel and NVIDIA), process trees, argument
search, and process control. It has no configuration file, themes or mouse support. The libc
layouts are checked for x86-64 glibc only, and sensors were tried on one AMD APU.
Blood is pre-alpha; compiler compatibility may change before 1.0.
