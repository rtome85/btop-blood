# Implementation Plan: Classic+ V1

Status: approved by the user on 2026-12-26; Tasks 1–18G merged (18A–18G: design fidelity, added at
the user's request). Tasks 19–21 work merged (PR #10); Tasks 19 and 21 keep unticked checks, and
Checkpoints F and G await the user's review (last updated 2026-12-27).
Created 2026-12-26.

Source spec: [Classic+ V1](../classic-plus/SPEC.md).
Task list target: [docs/tasks/todo.md](todo.md), the sole execution checklist.
Baseline: `a80d7bd`. The user reviewed and approved this plan and task list.

## Overview

Evolve the working Blood monitor into `01 Classic+` through small, runnable
increments. Preserve the existing native terminal engine and flat project,
surface real measurements and missing-data states first, then add process
workflows and the final full/compact composition. Every feature slice includes
its collector/state changes, a usable readout or interaction, and focused tests;
the last phase verifies integration rather than connecting previously isolated
layers for the first time.

Scope remains AMD-first, read-only, one selectable active interface by default,
an Enter inspection popup, and 80×24 support. Tree mode and other layouts remain
deferred. No compiler upgrade, new dependency or runtime subprocess is planned.

## Existing implementation and gaps

| Area | Reuse | Change required |
| --- | --- | --- |
| `main.blood` | `State`, `refresh`, `handle`, one `terminal.Host`, deadline-aware decoding, CLI paths and deferred cleanup | Recoverable group errors, timestamps, modal input/focus, selection and hardware state |
| `metrics.blood` | Numeric helpers, `/proc` readers, PID/start-time pairing and sort patterns | Strict reads/parsers, actual core ids, optional values, per-NIC counters, user/detail records |
| `draw.blood` | Grid drawing, formatting, graph/meter primitives and clipped text | Shared layout rectangles, Classic+ palette, fixed-time graphs, true selection, modal surfaces |
| `monitor_tests.blood` | Nine regression concerns and headless grid fixture | More source, timing, browser and geometry fixtures; update intentionally changed behavior |
| `tests/pty_smoke.py` | Real PTY, resize, raw-mode restoration and plain snapshot assertions | Actual mode transitions, visible outcomes, cursor/alternate-screen evidence and adverse exits |
| Build/package files | Existing Make commands and pinned terminal packages | Only required libc symbols and source-file prerequisites |

No `tasks/plan.md` or `tasks/todo.md` existed when planning began. No incomplete
plan has been overwritten.

## Architecture decisions

### Keep the current ownership model

The main loop remains synchronous initially. `terminal.Host` owns the terminal;
providers prepare data, and drawing performs no filesystem reads or history
mutation. There is no event bus, background daemon, provider registry or new TUI
framework. Profile before considering concurrency; missing performance targets
does not authorize an unreviewed threading redesign.

`State` continues to own the current system snapshot and two bounded histories.
Add the actual browser/mode/hardware state as each feature lands. Do not retain
borrowed process rows, event-buffer spans or views across refresh/decode calls.

### Minimal concrete data changes

These are intended shapes, not code to paste or a generic abstraction layer:

| Owner | Intended representation |
| --- | --- |
| System telemetry | Extend `Cpu` with actual core identity; keep aggregate ticks/delta and online population explicit. Numeric optional readings plus a small valid/warming/unavailable/stale state retain group timestamp/reason. |
| Memory/load | Add numeric free/cache fields and three load values to the existing snapshot; retain bytes until formatting. Missing optional fields are not zero. |
| Network | Per-interface records with name/optional ifindex, link state, counters and rates; an Auto/manual choice keyed by identity; no hidden aggregate. |
| Histories | Two `Vec` series of timestamp plus optional numeric value: aggregate CPU and selected RX. Limit each to 180 entries; `None` represents a gap. A pure bucketing helper uses the latest 60 elapsed seconds and maximum valid value per cell bucket. |
| Process browser | Extend `Process` with effective UID/display user, optional PPID/threads/lifetime and CPU validity. A `(pid, start_ticks)` key, matching row indices and selected key/rank replace scroll-only state. Rebuild indices when source rows/query/sort change, never keep them across an unchecked snapshot replacement. |
| Input | One mode enum, extended only as modes ship: normal, help, interface picker, filter, inspector. Dispatch modal input before normal shortcuts. Each modal owns its draft/scroll/return focus. |
| Hardware | A prepared hardware snapshot and cached source identities/paths in application state; each numeric field has availability and any required source/scope label. |
| Layout | One pure rectangle/column calculation shared by drawing, hit-free keyboard viewport logic and popup bounds. `process_capacity` delegates to this geometry instead of a separate height formula. |

Keep `metrics.blood` for system/process logic and `draw.blood` for presentation.
Introduce only two focused production files when needed:

- `platform.blood`: private native ABI shapes and the `statvfs`/`sysconf`
  boundary; existing `Pages.getpagesize` can remain until a move is justified.
- `hardware.blood`: AMD discovery, sensor conversion, root-device attribution
  and prepared hardware data, keeping these separate from core accounting.

Corresponding `platform_tests.blood`/`hardware_tests.blood` provide focused test
targets. The Makefile must notice each new production source as soon as added.
Do not add files simply to mirror the specification's module ids.

### Verify the native boundary before relying on it

The installed Blood signature index contains bounded file-descriptor reads and
`Fs.read_link`, but no indexed `statvfs` or `sysconf` helper. Its FFI guide
supports `@repr(C)` structs passed by pointer and exact symbol allowlisting.
Use those existing mechanisms, not a new dependency or `df` subprocess.

Task 4 verifies the target headers' struct size/alignment/offsets and
`_SC_CLK_TCK` against a tiny, temporary C header probe before any production
native call. Preserve reproducible commands/results in the ignored validation
record and executable layout/conversion assertions in `platform_tests.blood`.
The probe is development-only; the application remains Blood plus libc. Do not
guess a C layout or copy an unchecked numeric enum constant. An unsupported ABI
is a documented stop for that binding, not permission to call it unsafely.

### Bound pseudo-file reads without trusting file size

Use `Fs.open`, `Fs.read_some_max`, and guaranteed close to read at most limit+1
bytes, rejecting truncation before parsing. Do not assume procfs/sysfs `st_size`
is the available content length or that a generic regular-file helper has the
right pseudo-file behavior. Keep the helper near existing readers; it is not a
new filesystem service.

Retain the spec's scalar 4 KiB, mountinfo 1 MiB, cmdline 8 KiB and query 128-byte
limits. Use explicit reasonable bounds for proc status/stat, routes and passwd
with rejection tests, and record them next to the readers. Display malformed
optional text safely without discarding unrelated valid numeric data.

### Ship slices through the existing screen

Before final layout work, each new measurement appears safely in the current
panel or a compact readout. A reduced terminal can omit optional data according
to the spec. Do not temporarily add fake values, inactive controls or production
test flags. Existing consumers/tests migrate in the same task as a shape change.

Task 4 is the one preparatory exception: its platform boundary is exercised by
native/self-check tests while the current app stays unchanged. Task 7 makes
root capacity visible. This small, early prerequisite reduces the highest ABI
risk without a broad foundation rewrite.

## Dependency graph

```mermaid
flowchart TD
  T1[1 CPU integrity] --> T2[2 Memory readouts]
  T1 --> T3[3 Sampling lifecycle/history]
  T2 --> T3
  T3 --> T4[4 Verified platform boundary]
  T3 --> T5[5 Active-interface telemetry]
  T5 --> T6[6 Interface picker]
  T4 --> T7[7 Root capacity]
  T6 --> T7
  T7 --> T8[8 Root device I/O]
  T7 --> T9[9 AMD GPU strip]
  T9 --> T10[10 CPU sensors]
  T4 --> T11[11 Enriched process rows]
  T6 --> T11
  T11 --> T12[12 Stable selection]
  T12 --> T13[13 Filter editor]
  T13 --> T14[14 Inspection popup]
  T4 --> T14
  T6 --> T15[15 Focus/help routing]
  T14 --> T15
  T8 --> T16[16 Classic+ layout]
  T10 --> T16
  T15 --> T16
  T16 --> T17[17 History presentation]
  T17 --> T18[18 Terminal fallbacks]
  T18 --> T18X[18A–18E Pen fidelity]
  T18X --> T19[19 Runtime regression path]
  T19 --> T20[20 Target validation/performance]
  T20 --> T21[21 Documentation/acceptance audit]
```

The numbered execution order in `todo.md` is the default even when the graph
permits earlier independent work. Checkpoints after every three tasks validate
the combined app before the next group. A module dependency means its consumed
contract must be verified before use; it does not demand that all UI styling be
postponed until every provider is complete.

## Task list index

Detailed acceptance and verification checklists live only in `todo.md`.

| Group | Tasks | Working result at checkpoint |
| --- | --- | --- |
| Core samples | [1](todo.md#task-1-cpu-sample-integrity), [2](todo.md#task-2-memory-readouts), [3](todo.md#task-3-sampling-lifecycle) | Truthful core values, recovery, pause and timestamped history |
| Boundaries/network | [4](todo.md#task-4-verified-platform-boundary), [5](todo.md#task-5-active-interface-telemetry), [6](todo.md#task-6-interface-picker) | ABI evidence and a usable selectable interface |
| Root/GPU | [7](todo.md#task-7-root-capacity), [8](todo.md#task-8-root-device-io), [9](todo.md#task-9-amd-gpu-strip) | Root capacity/I/O and AMD GPU data or honest N/A |
| Sensors/processes | [10](todo.md#task-10-cpu-sensors), [11](todo.md#task-11-enriched-process-rows), [12](todo.md#task-12-stable-selection) | Scoped sensors and stable, useful process rows |
| Browser controls | [13](todo.md#task-13-filter-editor), [14](todo.md#task-14-inspection-popup), [15](todo.md#task-15-focushelp-routing) | Find/select/inspect workflow and isolated input modes |
| Presentation | [16](todo.md#task-16-classic-layout), [17](todo.md#task-17-history-presentation), [18](todo.md#task-18-terminal-fallbacks) | Full/compact Classic+ and capability-safe rendering |
| Pen fidelity | [18A](todo.md#task-18a-pen-colours-and-weights), [18B](todo.md#task-18b-pen-frame-rows-header-footer), [18C](todo.md#task-18c-pen-cpu-panel), [18D](todo.md#task-18d-pen-memory-and-network-panels), [18E](todo.md#task-18e-pen-process-panel), [18F](todo.md#task-18f-pen-stroke-thickness), [18G](todo.md#task-18g-btop-style-dot-graphs) | Full profile matches the `.pen` frame in cells |
| Final verification | [19](todo.md#task-19-runtime-regression-path), [20](todo.md#task-20-target-validationperformance), [21](todo.md#task-21-documentationacceptance-audit) | Runtime evidence, performance results, current docs and complete traceability |

## Verification commands and standing Definition of Done

Run all commands from the repository root. In this restricted workspace set
`BLOOD_PKG_CACHE=/tmp/btop-blood-pkgs` and
`XDG_CACHE_HOME=/tmp/btop-blood-cache` for Blood/Make commands. Do not bake these
paths into the application or Makefile.

- Focused existing suite: `.blood/bin/blood test monitor_tests.blood`.
- Added suites, after their creation: `.blood/bin/blood test platform_tests.blood`
  and `.blood/bin/blood test hardware_tests.blood`.
- Full regression: `make test`; it includes `python3 tests/pty_smoke.py`.
- Finish gate: `make check` and `.blood/bin/blood build -o ./btop-blood`.
- Runtime: `./btop-blood --once`, `./btop-blood --help`, and `make run` in a PTY.

For every task: add a meaningful failing regression for new nontrivial behavior,
keep existing concerns covered, run focused verification and a fresh build, and
exercise the changed runtime path. Checkpoints add the full test/check/build
gate and human review. Document observable behavior as it lands in help/hints;
Task 21 reconciles the complete README.

Tests/checks are future implementation work, not reported as passing by this
planning turn. A task is complete only when its acceptance, verification and
standing quality checks pass. Keep failure handling, sanitization, accessibility,
calibration and normal terminal restoration intact. No secrets, debug traces,
duplicated accounting, dead adapters or unrelated refactors. Optional failures
are visible in the UI; no telemetry/logging service is needed.

Use task-level commits only when authorized; never leave an unbuildable slice
as a claimed milestone. Revert an isolated feature commit to return to the last
working checkpoint if needed; there is no data migration or destructive action
to reverse. Do not merge, push or release without user instruction.

## Risks and mitigations

| Risk | Impact | Mitigation / owner |
| --- | --- | --- |
| Blood pre-alpha ownership/effect limits | High | Keep current patterns, test native boundaries early, migrate every caller, avoid a generic provider framework; Tasks 1/4 |
| Wrong native struct or clock calibration | High | Header probe, persistent assertions, explicit unavailable/error path; Task 4 blocks capacity/lifetime consumers |
| Missing AMD readings or shared APU power | Medium | Field-level validity, identity discovery, Tctl/SoC labels, no root/vendor-tool fallback; Tasks 9/10 |
| btrfs/overlay/device-mapper attribution | High | Read mount identity/source, verify single-device btrfs mapping, never sum parent/child; N/A for ambiguous roots; Task 8 |
| Auto routes differ from policy routing | Medium | Document heuristic, validate IPv4/IPv6 candidates, allow manual pinning; Tasks 5/6 |
| PID reuse/detail-read races | High | Key selection and popup to `(pid,start_ticks)`, verify before/after command reads, keep exited popup identity; Tasks 11–14 |
| Modal key leakage | High | Modal-first handler, Ctrl-C only global inside editors/pickers, explicit tests using command letters as text; Tasks 6/13–15 |
| Compact UI cannot carry all reference labels | Medium | Deterministic omission order and shared geometry, four minimum process rows, width/capability matrix; Tasks 16/18 |
| New kernel reads exceed response targets | Medium | Cache discovery/passwd/clock facts, avoid args for every row and repeated clones; measure before redesigning; Task 20 |
| Ignored specs/designs absent from another checkout | Medium | Preserve user's ignore policy; supply local artifacts when handing off. Plan/task files do not make those assets tracked. |

## Parallelization opportunities

After the core contracts stabilize, hardware and process work are logically
independent. In this small repo both still edit `main.blood`, `draw.blood` and
shared tests, so execute them sequentially by default. Pure fixture authoring
or hardware-source analysis could be parallelized with explicit file ownership
if the user later requests it. No agents or parallel edits are authorized here.

## Open questions and review

No product choice is blocking planning. Native API/ABI fit, real sensor support,
and measured timing are explicit tasks with stop/evidence conditions. If a
dependency or support promise needs changing, revise the spec before coding.

The user approved `plan.md` and `todo.md` together on 2026-12-26. Tasks 1–18G are
merged and 19–21 are on their branch; progress is tracked in `todo.md`. `/docs/` and `/design-previews/`
remain ignored; the
`docs/tasks/` files are versioned separately from those local reference artifacts.
