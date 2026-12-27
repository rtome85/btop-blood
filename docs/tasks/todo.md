# Classic+ V1 — Implementation Tasks

Status: Tasks 1–18G merged, with Checkpoints A–E; Tasks 19–21 work merged in
[PR #10](https://github.com/rtome85/btop-blood/pull/10) except the checks left
unticked. Checkpoints F and G await the user's review (last updated 2026-12-27).
Read with [the plan](plan.md).
Source: [Classic+ spec](../classic-plus/SPEC.md) and its four module specs.
Baseline: `a80d7bd`. Dates/status describe planning, not completed implementation.

This is the sole execution checklist. Check a task only after its acceptance,
verification and the plan's standing Definition of Done pass. Use the external
cache environment from `plan.md` when running commands in this workspace.
All commands below are run from the repository root; new test targets become
available in the task that creates them. File counts cover the planned change,
not routine checklist updates. No implementation is part of this planning turn.

## Task 1: CPU sample integrity

**Description:** Upgrade the existing CPU sample path to carry actual core ids,
strictly parsed counters and explicit validity while still displaying it in the
current monitor. Introduce only the bounded read/status primitives needed here.

**Acceptance criteria:**
- [x] Aggregate/core identity survives missing or reordered `cpuN` rows; guest exclusion, iowait, reset, invalid interval, overflow and hotplug behavior meet ST-01.
- [x] Bounded pseudo-file reads do not depend on reported file size; malformed/truncated counters fail explicitly, with closed descriptors and a testable startup error path.
- [x] Existing drawing/process callers and fixtures compile against the changed representation; warming CPU reads `--`, never an invented zero.

**Verification:**
- [x] `.blood/bin/blood test monitor_tests.blood` covers zero-length metadata, truncation, reordered ids and core replacement.
- [x] `.blood/bin/blood build -o ./btop-blood` succeeds.
- [x] `./btop-blood --once` and `make run` show actual ids/values or the correct warmup state.

**Dependencies:** None.
**Files likely touched:** `metrics.blood`, `main.blood`, `draw.blood`, `monitor_tests.blood`.
**Estimated scope:** Medium, 4 files. **Spec:** ST-01; foundational ST-06.

## Task 2: Memory readouts

**Description:** Prepare numeric memory/cache/free/swap/load values and make them
visible in the existing panels without waiting for the final Classic+ layout.

**Acceptance criteria:**
- [x] The ST-02 fixture computes used/cache correctly; optional missing fields, invalid totals and disabled swap are distinguishable.
- [x] Snapshot values retain byte units and three numeric load averages; optional metadata/label errors cannot invalidate unrelated measurements.
- [x] Available panel space displays the new readouts without overwriting borders; small windows omit secondary values safely.

**Verification:**
- [x] `.blood/bin/blood test monitor_tests.blood` covers the specified memory arithmetic, malformed fields, overflow and missing inputs.
- [x] `.blood/bin/blood build -o ./btop-blood` succeeds.
- [x] `./btop-blood --once` shows consistent RAM/swap/load values; inspect disabled-swap rendering with a fixture.

**Dependencies:** Task 1.
**Files likely touched:** `metrics.blood`, `main.blood`, `draw.blood`, `monitor_tests.blood`.
**Estimated scope:** Medium, 4 files. **Spec:** ST-02, ST-06.

## Task 3: Sampling lifecycle

**Description:** Make CPU history use real elapsed time and make pause/failure/
recovery truthful end to end through the current graph and status rail.

**Acceptance criteria:**
- [x] Timestamped CPU history retains ≤180 entries, buckets the latest 60 elapsed seconds by maximum, and preserves startup/invalid gaps rather than zero filling (ST-05).
- [x] Pause freezes periodic collection/history while clock/input/resize remain responsive; resume resets baselines and produces explicit warmup.
- [x] Required startup failure exits clearly; transient required-group failure retains a marked stale value and gap, retries/recoveries reset affected deltas, and optional failures do not quit (ST-06).

**Verification:**
- [x] `.blood/bin/blood test monitor_tests.blood` tests irregular timestamps, narrow/wide buckets, gaps, no append on redraw, and failed-read recovery.
- [x] `.blood/bin/blood build -o ./btop-blood` succeeds.
- [x] In `make run`, pause/resume and resize around a tick; verify the clock continues and rates do not average the pause.

**Dependencies:** Tasks 1, 2.
**Files likely touched:** `metrics.blood`, `main.blood`, `draw.blood`, `monitor_tests.blood`.
**Estimated scope:** Medium, 4 files. **Spec:** ST-05, ST-06; initial UI-03.

## Checkpoint A: Core measurements — after Tasks 1–3

- [x] `make test`, `make check`, and `.blood/bin/blood build -o ./btop-blood` pass with existing regression concerns preserved.
- [x] The current app has truthful CPU/memory, fixed-time CPU history, pause and failure states; `--once` remains plain text.
- [x] Record results and present the combined behavior for human review; resolve failures or scope changes before the next group.

Results 2026-12-26: `make test` (24 Blood tests, PTY smoke), `make check` and a
fresh build pass. In a 120×40 tmux session the clock ran through pause, resume
showed `--` then values, the graph kept the pause gap, and 80×24 rendered.
Stale/recovery and disabled swap were checked with fixtures only. Merged into
`main` in [PR #1](https://github.com/rtome85/btop-blood/pull/1).

## Task 4: Verified platform boundary

**Description:** Establish the small libc boundary for filesystem statistics and
process clock calibration before application features depend on it. This is a
bounded prerequisite, not a platform abstraction rewrite.

**Acceptance criteria:**
- [x] A temporary C probe built against target system headers verifies `statvfs` size/alignment/field offsets and `_SC_CLK_TCK`; reproducible commands/results are recorded before native calls are trusted.
- [x] `platform.blood` uses the documented Blood C ABI and exact allowed symbols; tests check raw/conversion behavior, actual clock calibration and failure handling without guessing layout or 100 Hz.
- [x] `platform_tests.blood` and build prerequisites are wired in; no dependency/CLI/terminal ownership change or production C probe is introduced, and the old app still builds.

**Verification:**
- [x] `.blood/bin/blood test platform_tests.blood` passes against probe/header evidence; a mismatch stops consumers instead of bypassing checks.
- [x] `make check` and `.blood/bin/blood build -o ./btop-blood` succeed.
- [x] Record the exact temporary probe build/run command and target ABI in `docs/classic-plus/validation.md`; no privilege escalation is needed.

**Dependencies:** Task 3 (stable numeric/validity contracts).
**Files likely touched:** `platform.blood`, `platform_tests.blood`, `package.blood`, `Makefile`, `docs/classic-plus/validation.md`.
**Estimated scope:** Medium, 5 files. **Spec:** HW-04, PB-01; native-boundary prerequisite.

## Task 5: Active-interface telemetry

**Description:** Replace summed network counters with a visible Auto-selected
interface and an independent selected-RX timeline, using the existing panel.

**Acceptance criteria:**
- [x] Independent NIC records and elapsed-time rates pass ST-03, including the 3072-byte/1.5-second example, first observation and reset cases.
- [x] Auto selects eligible IPv4/IPv6 defaults or the deterministic up-interface fallback, with explicit no-interface state and validated route records (ST-04).
- [x] The panel labels the actual identity/rates/totals; Auto changes reset RX history/baselines, histories remain bounded and no aggregate fallback occurs.

**Verification:**
- [x] `.blood/bin/blood test monitor_tests.blood` covers two NICs, route ties/down links, IPv6-only fallback, identity replacement and gaps.
- [x] `.blood/bin/blood build -o ./btop-blood` succeeds.
- [x] `./btop-blood --once` shows one real interface or a clear unavailable state, never an unlabeled aggregate.

**Dependencies:** Task 3.
**Files likely touched:** `metrics.blood`, `main.blood`, `draw.blood`, `monitor_tests.blood`.
**Estimated scope:** Medium, 4 files. **Spec:** ST-03, ST-04, ST-05.

## Task 6: Interface picker

**Description:** Add the first explicit modal input path: `i` opens an interface
picker, applies a manual pin or restores Auto, and returns to a usable monitor.

**Acceptance criteria:**
- [x] Auto/current identity/link states are visible; Up/Down navigates, Enter applies, and Esc cancels without changing the prior choice.
- [x] Manual removal remains pinned/unavailable, returning to Auto re-evaluates, and a changing/empty candidate list keeps a safe draft highlight; history resets only when required.
- [x] Modal-first routing prevents background commands/navigation; Ctrl-C remains global and the footer explains how to close the picker.

**Verification:**
- [x] `.blood/bin/blood test monitor_tests.blood` exercises apply/cancel, removal, empty lists and background-key isolation.
- [x] `.blood/bin/blood build -o ./btop-blood` and `python3 tests/pty_smoke.py` succeed.
- [x] In `make run`, open `i`, choose a real candidate, cancel a later change, and restore Auto without changing network settings.

**Dependencies:** Task 5.
**Files likely touched:** `main.blood`, `draw.blood`, `monitor_tests.blood`, `tests/pty_smoke.py`.
**Estimated scope:** Medium, 4 files. **Spec:** ST-04; picker part of UI-04/UI-06.

## Checkpoint B: Native boundary and network — after Tasks 4–6

- [x] Full test/check/build gate passes; ABI evidence is available and no native-layout uncertainty is hidden.
- [x] Auto → manual → cancel → removed-interface fixture → Auto works, preserving source identity and honest history.
- [x] Record results and present the combined behavior for review; do not make unsupported ABI or route assumptions to proceed.

Results 2026-12-26: `make test` (42 Blood tests, PTY smoke including the picker),
`make check` and a fresh build pass. ABI evidence is in
`docs/classic-plus/validation.md` (local, x86-64 glibc only; field offsets checked
by value comparison because Blood has no `offset_of`). In a 120×40 tmux session
Auto showed the default-route interface, a manual pin, Esc cancel and return to
Auto worked, the picker fit 80×24, Ctrl-C exited from it and the host's default
route was unchanged. Interface removal and IPv6-only routing were checked with
fixtures only. The RX history is collected but not plotted until Task 17. Merged
into `main` in [PR #2](https://github.com/rtome85/btop-blood/pull/2).

Both minor PR review findings were fixed in
[PR #3](https://github.com/rtome85/btop-blood/pull/3): the resize prompt names
Ctrl-C while the picker is open, and interface or route rows that are not valid
UTF-8 are dropped instead of decoded lossily.

## Task 7: Root capacity

**Description:** Use the verified native boundary to add root filesystem capacity
to the existing memory panel. Introduce the small hardware collector file and
its independent tests when this visible measurement needs them.

**Acceptance criteria:**
- [x] Root total/used/available and meter match HW-04, with checked products, valid counts and independent unavailable behavior.
- [x] Prepared hardware values feed `main.blood` and `draw.blood`; painting performs no source reads, and filesystem failure cannot stop core monitoring.
- [x] Hardware tests and source prerequisites are wired in; capacity appears in full/current space and is safely condensed or omitted at minimum size.

**Verification:**
- [x] `.blood/bin/blood test hardware_tests.blood` covers the fragment fixture, permission failure, zero total and overflow.
- [x] `.blood/bin/blood build -o ./btop-blood` succeeds and rebuilds after changing the new production source.
- [x] `./btop-blood --once` shows root used/total consistent with a normal-user filesystem-stat reading; do not compare incompatible percentage formulas blindly.

**Dependencies:** Tasks 4, 6 (Checkpoint B).
**Files likely touched:** `hardware.blood`, `hardware_tests.blood`, `main.blood`, `draw.blood`, `Makefile`.
**Estimated scope:** Medium, 5 files. **Spec:** HW-04.

## Task 8: Root device I/O

**Description:** Attribute root filesystem traffic to its actual logical block
source and show rates beside root capacity, retaining N/A for ambiguous sources.

**Acceptance criteria:**
- [x] Mountinfo parsing handles optional fields, escapes and visible root selection; supported single-device btrfs resolves its block source rather than guessing by label.
- [x] One attributed device supplies rates in 512-byte-sector units over actual elapsed time; reset/source replacement warms up again and parent/child devices are never summed.
- [x] Overlay/tmpfs/network/ambiguous multi-device roots preserve capacity and explicitly mark root I/O unavailable, with the device/reason exposed appropriately.

**Verification:**
- [x] `.blood/bin/blood test hardware_tests.blood` covers root mapping, partition/mapper pairs, btrfs, ambiguity and HW-05's 2048-sector example.
- [x] `.blood/bin/blood build -o ./btop-blood` succeeds.
- [x] In `make run`, compare the labelled root source to readable mount/block metadata; lack of attribution is recorded, not replaced with machine-wide I/O.

**Dependencies:** Task 7.
**Files likely touched:** `hardware.blood`, `hardware_tests.blood`, `main.blood`, `draw.blood`.
**Estimated scope:** Medium, 4 files. **Spec:** HW-05.

## Task 9: AMD GPU strip

**Description:** Discover one AMDGPU device by identity and add real utilization,
reported VRAM and temperature to the existing CPU area.

**Acceptance criteria:**
- [x] Boot-VGA/canonical-PCI selection, card1/nonzero-hwmon discovery, re-enumeration and source disappearance meet HW-01 without hardcoded model/path ids.
- [x] Busy, VRAM and temperature validate independently; true zero busy remains 0%, absent/invalid/denied fields are N/A and no GTT/controller-activity substitution occurs.
- [x] Cached discovery observes the specified slow cadence and bounded reads; a missing/non-AMD GPU leaves the rest of the app usable and clearly labelled.

**Verification:**
- [x] `.blood/bin/blood test hardware_tests.blood` covers HW-01/HW-03 plus multiple cards, independent source failures and rediscovery timing.
- [x] `.blood/bin/blood build -o ./btop-blood` succeeds.
- [x] `./btop-blood --once` and `make run` show the discovered device or explicit N/A; verify readable source values without vendor tools/root.

**Dependencies:** Task 7; execute after Task 8 in the default order.
**Files likely touched:** `hardware.blood`, `hardware_tests.blood`, `main.blood`, `draw.blood`.
**Estimated scope:** Medium, 4 files. **Spec:** HW-01, HW-03; partial HW-02/HW-06.

## Checkpoint C: Root and GPU measurements — after Tasks 7–9

- [x] `make test`, `make check`, and a fresh build pass on fixtures without requiring a physical AMD card.
- [x] The current screen presents root capacity/I/O and GPU data with truthful identity, units and optional-data failures.
- [x] Record available host readings and the unsupported-root/no-GPU cases for review before adding more source classes.

Results 2026-12-26: `make test` (64 Blood tests, PTY smoke), `make check` and a
fresh build pass; the hardware tests use in-memory fixtures, apart from one
`statvfs("/")` check, and need no AMD card. On the primary machine as a normal
user, root capacity matched `stat -f`, root I/O on `dm-0` (single-device btrfs)
followed a 300 MiB test write, and GPU busy, VRAM and temperature matched sysfs.
Unsupported roots and missing, non-AMD, removed or faulted GPUs were checked with
fixtures only; a denied source only through its error mapping. Details are in
`docs/classic-plus/validation.md` (local). Root capacity and I/O are omitted below 29
rows, including at 80×24. Merged into `main` in
[PR #4](https://github.com/rtome85/btop-blood/pull/4).

## Task 10: CPU sensors

**Description:** Add the approved AMD CPU frequency/temperature and scoped power
readouts using the same discovered hardware data path.

**Acceptance criteria:**
- [x] Online per-CPU frequency uses the specified preferred/fallback sources, one contribution per CPU, correct unit conversion and estimated/coverage metadata.
- [x] k10temp discovery preserves Tdie/Tctl labels; AMD APU power is labelled SoC, and absent CPU-only watts remain N/A rather than inferred or double-counted.
- [x] Bad/oversized/faulted/unreadable scalar data cannot produce valid zero or pollute another sensor; readout space and short reasons remain safe.

**Verification:**
- [x] `.blood/bin/blood test hardware_tests.blood` covers HW-02's conversions, source preference, partial coverage and sensor-fault cases.
- [x] `.blood/bin/blood build -o ./btop-blood` succeeds.
- [x] Review `make run` on the normal-user AMD machine and record the precise labels and missing fields for later HW-06 validation.

**Dependencies:** Task 9 (shared discovery identity contract).
**Files likely touched:** `hardware.blood`, `hardware_tests.blood`, `main.blood`, `draw.blood`.
**Estimated scope:** Medium, 4 files. **Spec:** HW-02; partial HW-06.

## Task 11: Enriched process rows

**Description:** Supply the process data needed by Classic+ while keeping rows
useful when optional UID/status data is unavailable.

**Acceptance criteria:**
- [x] Validated `(pid,start_ticks)` rows include optional effective UID/user, PPID, threads and correctly calibrated lifetime; local passwd fallback is numeric and never invokes network/NSS lookup.
- [x] Process CPU uses verified aggregate delta/online population, multiplies before rounding, allows >100%, and becomes warming on PID reuse, hotplug or invalid intervals; RSS uses the real page size.
- [x] The current table displays User where space permits and distinguishes unknown values; row counts mean sampled processes, and read/exit races cannot stop the monitor.

**Verification:**
- [x] `.blood/bin/blood test monitor_tests.blood` covers PB-01, non-100 Hz lifetime, hostile/truncated stat/status, negative RSS, missing users and disappeared processes.
- [x] `.blood/bin/blood build -o ./btop-blood` succeeds.
- [x] `./btop-blood --once` shows consistent CPU/RSS/user semantics without command arguments or invented identities.

**Dependencies:** Tasks 1–4, 6; execute after Task 10 in the default order.
**Files likely touched:** `metrics.blood`, `main.blood`, `draw.blood`, `monitor_tests.blood`.
**Estimated scope:** Medium, 4 files. **Spec:** PB-01; process-count part of UI-01.

## Task 12: Stable selection

**Description:** Replace scroll-only state with an actual selected process and
viewport that stays attached to its identity across live reordering.

**Acceptance criteria:**
- [x] CPU/memory/name sorting, unknown-value placement and numeric PID ties are deterministic; selection stays with its identity rather than a row index.
- [x] Up/Down/j/k moves one selection without wrap and scrolls only to keep it visible; repeated Down at the final page then Up moves immediately.
- [x] Refresh/list shrink/exit/resize chooses the specified neighboring rank or clears an empty list; selected highlight and range/count are accurate.

**Verification:**
- [x] `.blood/bin/blood test monitor_tests.blood` covers reorder, PID replacement, empty/shrinking lists, last-page navigation and resized capacity.
- [x] `.blood/bin/blood build -o ./btop-blood` succeeds.
- [x] In `make run`, watch the selected identity while changing c/m/n and navigating beyond one page.

**Dependencies:** Task 11.
**Files likely touched:** `metrics.blood`, `main.blood`, `draw.blood`, `monitor_tests.blood`.
**Estimated scope:** Medium, 4 files. **Spec:** PB-02, PB-04.

## Checkpoint D: Sensors and useful process rows — after Tasks 10–12

- [x] Full test/check/build gate passes; CPU/SoC/Tctl/source labels match verified data scope.
- [x] Process identities, sorts, visible selection and viewport work through reordering/exit without losing ordinary terminal controls.
- [x] Present the working monitor and record remaining unavailable sensors; do not expand vendor support to conceal N/A.

Results 2026-12-26: `make test` (79 Blood tests, PTY smoke), `make check` and a
fresh build pass. On the primary machine as a normal user, `Tctl` and SoC power
matched their sysfs sources. CPU clock is always marked estimated there
(`cpuinfo_cur_freq` does not exist), there is no `Tdie` and no CPU-only watts. In
a private tmux session the selection stayed on one process through `c`/`m`/`n`
and paging, and moved to a neighbouring row when it exited. Sensor faults,
discrete-GPU power and a missing `k10temp` were checked with fixtures only.

Changed after review on 2026-12-26: the spec's first-row selection made an
untouched list follow that process away from the top consumers (seen at rows
411–417 of 581). The highlight now stays on the top row until Up or Down is
pressed, and holds the selected identity from then on. Merged into `main` in
[PR #5](https://github.com/rtome85/btop-blood/pull/5).

## Task 13: Filter editor

**Description:** Make `/` a live literal process filter with safe text editing,
commit/cancel behavior and explicit no-match feedback.

**Acceptance criteria:**
- [x] Program/PID/user matching follows the specified ASCII case behavior and 128-byte UTF-8 limit, with no regex or argument search; preview and counts are correct.
- [x] Enter commits, Esc restores the prior query/selection, normal Esc clears, and Backspace/Ctrl-U/paste respect character boundaries and input sanitization.
- [x] Command letters, spaces and `?` remain editor text; Ctrl-C is global, sampling stays live, and zero matches has no selected row or Enter action.

**Verification:**
- [x] `.blood/bin/blood test monitor_tests.blood` covers PB-03, UTF-8 limits, cancellation, command-letter text and the no-match path.
- [x] `.blood/bin/blood build -o ./btop-blood` and `python3 tests/pty_smoke.py` succeed with an editor sequence added to the existing harness.
- [x] In `make run`, filter by user/PID/name, cancel an edit, commit a no-match query and clear it without triggering a normal shortcut.

**Dependencies:** Tasks 6, 12.
**Files likely touched:** `metrics.blood`, `main.blood`, `draw.blood`, `monitor_tests.blood`, `tests/pty_smoke.py`.
**Estimated scope:** Medium, 5 files. **Spec:** PB-03; filter part of UI-04.

## Task 14: Inspection popup

**Description:** Open a read-only popup for the selected process using bounded,
identity-checked on-demand detail reads.

**Acceptance criteria:**
- [x] Enter presents the specified fields; before/after start-time checks bind details to one identity, and exit/reuse displays Process exited without retargeting the popup.
- [x] Cmdline handles NULs, empty/denied/invalid input and the 8 KiB truncation limit safely; arguments are never logged, executed, persisted, read from environ or included in snapshots.
- [x] Popup-local scrolling/Enter/Esc and return focus work; paused numeric values remain frozen while explicit identity/text reads are allowed, and a narrow viewport clips/wraps safely.

**Verification:**
- [x] `.blood/bin/blood test monitor_tests.blood` covers PB-05/PB-06, identity changes around the read and paused-open behavior.
- [x] `.blood/bin/blood build -o ./btop-blood` succeeds.
- [x] In `make run`, inspect/scroll/close a known process, then inspect an exit fixture; no signal or priority action is offered.

**Dependencies:** Tasks 4, 11–13.
**Files likely touched:** `metrics.blood`, `main.blood`, `draw.blood`, `monitor_tests.blood`.
**Estimated scope:** Medium, 4 files. **Spec:** PB-05, PB-06; inspector part of UI-04/UI-06.

## Task 15: Focus/help routing

**Description:** Complete the explicit keyboard state machine and context-aware
command rail across the process editor, picker, inspector and help.

**Acceptance criteria:**
- [x] 1/2/3/4 focus the specified pane; normal process navigation only acts with process focus, and sort/filter/picker actions select the required focus.
- [x] All modes obey the spec's key table, release-event rule, Ctrl-C exit, local navigation and close/return-focus semantics without nested modals or background actions.
- [x] Help, footer and `--help` document actual commands/units, selected-interface behavior and scoped/unavailable sensors; flat is status text, not an inactive tree toggle.

**Verification:**
- [x] `.blood/bin/blood test monitor_tests.blood` includes a mode/key transition matrix and deterministic focus restoration assertions.
- [x] `.blood/bin/blood build -o ./btop-blood` and `python3 tests/pty_smoke.py` succeed with visible state checks.
- [x] `./btop-blood --help` and `make run` agree; inspect help in both full and minimum-size views.

**Dependencies:** Tasks 6, 13, 14.
**Files likely touched:** `main.blood`, `draw.blood`, `monitor_tests.blood`, `tests/pty_smoke.py`.
**Estimated scope:** Medium, 4 files. **Spec:** UI-04; mode isolation for PB-06.

## Checkpoint E: Process investigation — after Tasks 13–15

- [x] Full test/check/build gate passes; filter → select → inspect → close restores the intended pane/query/selection.
- [x] Picker/help/editor/inspector consume their own navigation and Ctrl-C restores the terminal from each mode.
- [x] Present the complete interaction path for review before changing final layout geometry.

Results 2026-12-26: `make test` (98 Blood tests, PTY smoke), `make check` and a
fresh build pass. In a private tmux session on the primary machine: name and
user filters, cancel, no-match, clear and bracketed paste behaved; the popup
wrapped and scrolled a long command line and showed `Process exited` after its
test process ended; filter, select, inspect and close kept the query and
selection; help and focus were checked at 80×24 and a full size. Denied
command lines and PID reuse were checked with fixtures only. The path is ready
for review before Task 16 changes layout geometry.

Behavior to note: `q` no longer quits from help (`?`/Esc close it), and at 80×24
help scrolls, so the sensor source lines are below the first screen. Merged into
`main` in [PR #6](https://github.com/rtome85/btop-blood/pull/6).

## Task 16: Classic+ layout

**Description:** Put the already integrated data/workflows into the approved
Classic+ composition using one shared integer-cell geometry calculation.

**Acceptance criteria:**
- [x] At 144×44, palette roles, CPU/GPU top, memory/disks middle-left, network bottom-left, right process workspace, header and footer match the specified allocation.
- [x] Full/compact thresholds and omission priorities meet UI-02; 80×24 retains four process rows, required values and quit/help, while below-minimum shows only the safe resize view.
- [x] Drawing and keyboard viewport/popup code use the same rectangles/columns/capacity; numeric digits/units and selected identity survive resizing and long labels.

**Verification:**
- [x] `.blood/bin/blood test monitor_tests.blood` asserts geometry/borders/numeric suffixes at 144×44, 120×36, 120×40, 100×30, 80×24 and 160×50 plus threshold edges.
- [x] `.blood/bin/blood build -o ./btop-blood` succeeds.
- [x] Compare `make run` against the local Classic+ PNG and capture full/compact evidence; runtime values remain real.

**Dependencies:** Tasks 8, 10, 15.
**Files likely touched:** `draw.blood`, `main.blood`, `monitor_tests.blood`.
**Estimated scope:** Medium, 3 files. **Spec:** UI-01, UI-02; part of UI-05.

## Task 17: History presentation

**Description:** Finish Classic+'s CPU area trace and RX plot on top of the
already verified timestamped series and shared bucketing semantics.

**Acceptance criteria:**
- [x] CPU retains 0–100%; RX uses the specified power-of-two ceiling with 1 KiB/s minimum, clear RX attribution and valid scale/time labels.
- [x] Cell/braille traces and quiet fill preserve visible peaks/gaps at varied widths, with no interpolation through failure/pause/startup intervals.
- [x] Warmup/N/A/STALE/PAUSED and true zero remain distinct in panels and overall status; upload stays a numeric readout rather than an unlabelled second trace.

**Verification:**
- [x] `.blood/bin/blood test monitor_tests.blood` tests all-zero and high RX, irregular samples, a known spike/gap, edge columns and pause/resume rendering.
- [x] `.blood/bin/blood build -o ./btop-blood` succeeds.
- [x] Review full/compact `make run` traces and confirm `--once` remains readable without ANSI or synthetic historical data.

**Dependencies:** Tasks 3, 5, 16.
**Files likely touched:** `metrics.blood`, `draw.blood`, `monitor_tests.blood`.
**Estimated scope:** Medium, 3 files. **Spec:** ST-05, UI-03.

## Task 18: Terminal fallbacks

**Description:** Make the final layout and modal surfaces safe across color,
glyph and text-width capabilities and disruptive resizes.

**Acceptance criteria:**
- [x] Truecolor/256/16/mono and ASCII fallback fixtures retain readable panels, meters and selection without installing fonts or relying on color alone.
- [x] UTF-8, wide/combining and escaped labels fit by display cells; final numeric/unit suffixes and border cells are preserved.
- [x] An active query/popup/picker/help survives shrinking below minimum and returning; no hidden modal is accepted/cancelled or painted partially in the resize prompt.

**Verification:**
- [x] `.blood/bin/blood test monitor_tests.blood` covers UI-05's capabilities, hostile names, popup bounds and resize-state retention.
- [x] `.blood/bin/blood build -o ./btop-blood` and `python3 tests/pty_smoke.py` succeed with a modal resize sequence.
- [x] Manually review the normal terminal and supported no-color/ASCII environments; record any engine-limited behavior rather than patching vendor code.

**Dependencies:** Tasks 15–17.
**Files likely touched:** `draw.blood`, `main.blood`, `monitor_tests.blood`, `tests/pty_smoke.py`.
**Estimated scope:** Medium, 4 files. **Spec:** UI-02, UI-05.

## Task 18A: Pen colours and weights

**Description:** Match the `.pen` frame `01 Classic+` (`E461CK`) colours and bold text.

**Acceptance criteria:**
- [x] Selected row, table heading, area fills and footer rule use the frame's colours, alpha blended over the ground.
- [x] Panel titles and memory Total/Used are bold; 16-colour and ASCII fallbacks still hold.

**Verification:**
- [x] `make test`, `make check` and `git diff --check` pass.

**Dependencies:** 18.
**Files likely touched:** `draw.blood`.
**Spec:** UI-01, UI-02.

## Task 18B: Pen frame: rows, header, footer

**Description:** Move the full profile to the frame's cell rows.

**Acceptance criteria:**
- [x] At 144×44: header row 1; CPU rows 3–16; memory rows 17–29; network rows 30–40; processes rows 17–40.
- [x] Header tabs at column 21, machine at 76, clock at 119; footer is a rule and one row with status at the right.
- [x] The compact profile's geometry is unchanged.

**Verification:**
- [x] `make test`, `make check` and `git diff --check` pass.

**Dependencies:** 18A.
**Files likely touched:** `draw.blood`, `monitor_tests.blood`.
**Spec:** UI-01, UI-02.

## Task 18C: Pen CPU panel

**Description:** Match the history plot, core grid and GPU strip.

**Acceptance criteria:**
- [x] History is 60×8 cells from row 6 with faint gridlines; core meters are 7 cells in four columns; GPU divider row 13, readings row 14.
- [x] All 16 cores still show at 120×36.

**Verification:**
- [x] `make test`, `make check` and `git diff --check` pass.

**Dependencies:** 18B.
**Files likely touched:** `draw.blood`, `monitor_tests.blood`.
**Spec:** UI-01, UI-02.

## Task 18D: Pen memory and network panels

**Description:** Match row spacing, columns and gridlines.

**Acceptance criteria:**
- [x] Memory values, divider and disk column sit at the frame's columns, spaced where the panel is tall enough; no root `avail` line.
- [x] Network plot is 26×7 cells with gridlines and values at column 37; no numeric suffix is clipped at 120×36.

**Verification:**
- [x] `make test`, `make check` and `git diff --check` pass.

**Dependencies:** 18B.
**Files likely touched:** `draw.blood`, `monitor_tests.blood`, `hardware_tests.blood`.
**Spec:** UI-01, UI-02.

## Task 18E: Pen process panel

**Description:** Match control line, columns and the range line.

**Acceptance criteria:**
- [x] Program/User/S/CPU columns start or end at the frame's columns; controls read `/ filter: all`, `sort: …`, `tree: off`, `N tasks`.
- [x] Range, rank and key hints sit inside the panel above the bottom border.

**Verification:**
- [x] `make test`, `make check` and `git diff --check` pass.
- [x] Capture 144×44 and fallback screens from a private tmux session and record remaining differences in `docs/classic-plus/validation.md`.

**Dependencies:** 18C, 18D.
**Files likely touched:** `draw.blood`, tests, `README.md`.
**Spec:** UI-01, UI-02.

## Task 18F: Pen stroke thickness

Meters and traces still read unlike the frame in a real terminal: hairline meters
and solid block graph edges.

**Acceptance criteria:**
- [x] Meter bars are solid and centred in their row where the terminal draws sextants; elsewhere a lower half block.
- [x] CPU and RX traces are a thin, joined, stepped line over a faint fill; gaps stay empty and a zero stays on the baseline.
- [x] ASCII, no colour and 16 colours keep the line and the meter level readable.

**Verification:**
- [x] `make test`, `make check` and `git diff --check` pass.
- [x] Recapture the screenshots and record the limits in `docs/classic-plus/validation.md`.

**Dependencies:** 18E.
**Files likely touched:** `draw.blood`, tests.
**Spec:** UI-01, UI-03.

## Task 18G: btop-style dot graphs

At the user's request the thin line of 18F gives way to btop's graph style, in
the design frame and in the app.

**Acceptance criteria:**
- [x] CPU and RX graphs are braille dot columns, coloured by height; gaps stay empty and a zero keeps one row of dots.
- [x] The `.pen` Classic+ frame and its exported preview show the same style.
- [x] ASCII, no colour and 16 colours keep the shape readable.

**Verification:**
- [x] `make test`, `make check` and `git diff --check` pass.
- [x] Recapture the screenshots and update the spec and validation notes.

**Dependencies:** 18F.
**Files likely touched:** `draw.blood`, tests, `docs/btop-variants.pen` (local).
**Spec:** UI-01, UI-03.

## Checkpoint F: Full Classic+ screen — after Tasks 16–18G

- [x] Full test/check/build gate passes; reference/full/compact/below-minimum screenshots and geometry assertions agree.
- [x] The complete process/network interaction path works after resize and in fallback fixtures, with no false readouts or lost selection.
- [ ] Present visual evidence for review; resolve material Classic+ deviations before final runtime/performance acceptance.

Results 2026-12-26: `make test` (113 Blood tests, PTY smoke with each mode held
across a shrink), `make check` and a fresh build pass. Screenshots at 144×44,
120×36, 100×30, 80×24, 79×23, ASCII, 256, 16 and no colour are in
`docs/classic-plus/checkpoint-f/` (local), rendered from the cells of a private
tmux session, not photographed from a terminal window. In the same way, filter,
select, shrink, restore, inspect, pin an interface and pause kept the selection.
Interface removal, stale groups and hostile labels were checked with fixtures
only. Deviations from the reference PNG are listed in
`docs/classic-plus/validation.md` (local) and await review.

After the pen fidelity pass (18A–18E), 2026-12-26: `make test` (116 Blood tests,
PTY smoke), `make check` and a fresh build pass, and the screenshots are
recaptured. The remaining differences from the `.pen` frame are listed in
`docs/classic-plus/validation.md` (local) and await review.

Tasks 16–18G merged into `main` in
[PR #8](https://github.com/rtome85/btop-blood/pull/8). Review
follow-ups merged in [PR #9](https://github.com/rtome85/btop-blood/pull/9); `make test`
(118 Blood tests, PTY smoke) and `make check` passed before that merge.

## Task 19: Runtime regression path

**Description:** Strengthen actual PTY and CLI checks so feature integration,
cleanup and visible outcomes are verified rather than merely sending keys.

**Acceptance criteria:**
- [x] A visible filter → selection → inspection → close → interface choice → pause/resume → resize → quit path is asserted; hardware-absence variants also have deterministic headless coverage without new production test flags.
- [x] q/Ctrl-C/SIGTERM, modal Ctrl-C, error/terminal-loss paths restore modes/cursor/alternate screen as supported; help/invalid-argument/non-TTY exits remain useful.
- [x] `--once` is exactly the declared plain 120×40 snapshot behavior with default selection/sort, actual comparison timing, honest missing values and no ANSI/cmdline leak.

**Verification:**
- [x] `make test` includes stronger `tests/pty_smoke.py` assertions and targeted runtime regressions.
- [x] `make check` and `.blood/bin/blood build -o ./btop-blood` succeed.
- [ ] Run the PTY path on the primary user terminal; record skips caused by genuinely missing hardware separately from passes.

**Dependencies:** Task 18.
**Files likely touched:** `tests/pty_smoke.py`, `main.blood`, `monitor_tests.blood`, `draw.blood`.
**Estimated scope:** Medium, 4 files. **Spec:** UI-06, PB-06; integration of ST-06.

Results 2026-12-26: `make test` (119 Blood tests, PTY smoke), `make check` and a
fresh build pass. The PTY test now reads an emulated screen and asserts what is
visible; no application code needed changing. Terminal loss exits 1; the lost
terminal's modes cannot be inspected. After startup a failed read goes stale
instead of exiting, so terminal loss is the only runtime error exit. The run in
the user's own terminal emulator is still open.

## Task 20: Target validation/performance

**Description:** Collect reproducible normal-user AMD, visual and performance
evidence before claiming the spec's physical-machine criteria are met.

**Acceptance criteria:**
- [x] HW-06 records kernel/source identities, comparable raw readings, correct labels, available/denied/missing values and root attribution on the primary machine, with no sudo/vendor tools.
- [x] Record first-paint, sample/paint p95 and input latency at 144×44 against the 500/200/250 ms targets; benchmark a stable 1000-row fixture and report actual live process count without presenting synthetic parser timing as real filesystem collection.
- [x] A ten-minute stable-workload run shows bounded histories/UI retention and investigated memory growth; visual full/compact evidence and any failed/blocked checks are recorded, not marked passed without evidence.

**Verification:**
- [x] Create focused `bench_classic_*` functions without service needs; run `.blood/bin/blood bench -k classic --samples 100 --json` for reproducible pure parse/sort/layout/encode evidence, alongside live PTY timing.
- [x] Add/run `python3 tests/benchmark_monitor.py --duration 600` for first-paint/input/RSS observation, plus `make test` and a fresh executable build.
- [x] Review `docs/classic-plus/validation.md`; keep workload, warm/cold distinction, hardware, sample count and limitations explicit. A missed budget requires a scoped fix/retest or user-reviewed spec change, not automatic concurrency.

**Dependencies:** Task 19.
**Files likely touched:** `benchmarks.blood`, `tests/benchmark_monitor.py`, `Makefile`, `docs/classic-plus/validation.md`.
**Estimated scope:** Medium, 4 files. **Spec:** HW-06, UI-07; sustained ST-05.

Results 2026-12-26: at 967–994 processes over 600 s, sample and paint p95 was
23.1 ms, first paint p95 26.4 ms and key response p95 at most 20.6 ms; resident
memory stayed at 4260 KiB from 180 s. Screens were captured from a PTY, not the
desktop terminal. Details are in `docs/classic-plus/validation.md` (local).

## Task 21: Documentation/acceptance audit

**Description:** Reconcile the shipped behavior, evidence and user documentation
after runtime/performance checks, then present the completed feature for review.

**Acceptance criteria:**
- [x] README setup/keys/metrics/limits match the real Classic+ app and no longer describe implemented features as mock-only; help/CLI consistency is verified, not assumed.
- [ ] Every one of the 26 source criteria below has test or recorded manual evidence; no task/checkpoint is marked done with an unresolved failure or an unavailable test environment masquerading as a pass.
- [x] Validation and spec index accurately record implementation/review status, retain explicit deferred scope, preserve ignored local docs/assets, and identify any remaining hardware limitations.

**Verification:**
- [x] `make test`, `make check`, `.blood/bin/blood build -o ./btop-blood`, and `git diff --check` pass for the final code state.
- [x] Compare `./btop-blood --help`, `./btop-blood --once` and the real interactive workflow with README; all described controls work.
- [x] Present the acceptance/evidence audit for human review; no push, merge, release or change to ignore rules is implied.

**Dependencies:** Task 20.
**Files likely touched:** `README.md`, `docs/classic-plus/SPEC.md`, `docs/classic-plus/capability-map.md`, `docs/classic-plus/validation.md`.
**Estimated scope:** Medium, 4 files. **Spec:** UI-08; complete acceptance audit.

Results 2026-12-26: 25 of the 26 criteria have test or recorded evidence; UI-07
is partial because the app has not been reviewed in the desktop terminal, so the
second criterion stays open. The audit table is in
`docs/classic-plus/validation.md` (local). `make test` (120 Blood tests, PTY
smoke), `make check` and a fresh build pass. The audit added one help line naming
the root readings that the smallest windows drop.

## Checkpoint G: Complete — after Tasks 19–21

- [ ] Final full test/check/build gate and all 26 acceptance criteria are evidenced, including primary-machine/manual checks.
- [ ] Normal terminal ownership, plain snapshot, full/compact visuals, resource bounds, source truthfulness and documentation meet the standing Definition of Done.
- [ ] Human has reviewed the completed result and any limitations; no automatic commit/push/release is performed without authorization.

## Acceptance traceability

Each row names the task that establishes or completes the criterion. Checkpoint
and Task 21 audit evidence must point to the eventual tests/validation sections.

| Criterion | Tasks |
| --- | --- |
| ST-01 | 1, 11 |
| ST-02 | 2 |
| ST-03 | 5 |
| ST-04 | 5, 6 |
| ST-05 | 3, 5, 17, 20 |
| ST-06 | 1–3, 19 |
| HW-01 | 9 |
| HW-02 | 9, 10 |
| HW-03 | 9 |
| HW-04 | 4, 7 |
| HW-05 | 8 |
| HW-06 | 9, 10, 20 |
| PB-01 | 4, 11 |
| PB-02 | 12 |
| PB-03 | 13 |
| PB-04 | 12, 16 |
| PB-05 | 14 |
| PB-06 | 14, 15, 19 |
| UI-01 | 16 |
| UI-02 | 16, 18 |
| UI-03 | 3, 17 |
| UI-04 | 6, 13–15 |
| UI-05 | 16, 18 |
| UI-06 | 6, 14, 19 |
| UI-07 | 20 |
| UI-08 | 15, 21 |

## Approval gate

- [x] Human reviewed and approved this plan and task list on 2026-12-26, before Task 1 began.

This completes the shared Plan/Tasks gate from `spec-driven-development`.
Implementation progress remains unchecked; the approval commit changes no code.
