# Changelog

## v21 — 2026-12-14

### New features
- **video_path output (STRING)**: the absolute resolved path of the selected source file is now available as the eighth output. Use it to wire the original video into nodes that read files directly (e.g. Save Mp4 Magik). Appended last so existing workflows with seven outputs continue to work unchanged.
- **Folder-aware upload (P9)**: when a folder restriction is set and the folder is inside ComfyUI's `input/`, uploads now land inside that folder instead of always going to `input/` root. The server re-checks containment with `realpath` and falls back to root for anything outside `input/`.

### Improvements
- **P1 — input-listing cache**: `_list_input_videos()` now caches its result for 2 seconds, avoiding a full tree walk on every graph refresh or repeated validation. The dropdown stays responsive even with large input folders.
- **P2 — single extension source**: `server_routes.py` now imports `VIDEO_EXTS` from `_video_helpers.py` instead of maintaining a duplicate set. A new test (`ext_sync_test.mjs`) asserts the JS regex in `index.js` matches the Python set.
- **P3 / bug B1 — folder-browser graph change**: selecting a folder in the Browse dialog now calls `notifyGraphChanged()`, so the workflow is correctly marked modified and the pick survives a reload. Previously the change was silently lost.
- **P4 — VFR surfacing**: the source-info panel now shows "(VFR estimate)" next to the frame count when the container does not report an exact frame count (variable-frame-rate sources). The backend (`_video_info.py`) adds a `vfr` flag to the probe result.
- **P5 — audio thread refactor**: `_run_audio_process` replaces the busy-poll loop (~900 wakeups over 180 s) with a worker thread + `threading.Event`. Cancellation semantics are unchanged: `_interrupt_check()` still fires promptly and MemoryError/interrupts propagate.
- **P6 — first-selection consolidation**: the duplicate `_magikFirstSelection` implementation in `large_navigation.mjs` is now guarded by `if (!node._magikFirstSelection)` so it only installs when `controls.mjs` has not run yet. No behavior change; removes the dead code path.
- **I2 — cache version bump**: counter and large-navigation modules bumped to v21 to force a clean reload after the changes above.

### Tests
- All 10 existing tests pass (3 Python, 7 JavaScript).
- New: `tests/ext_sync_test.mjs` — asserts Python `VIDEO_EXTS` and JS `VIDEO_FILE_RE` stay in sync.
- `backend_loop_test.py` updated to expect the new eighth output (`video_path`).
- `navigation_upgrade.test.mjs` updated for v21 cache version.

### Compatibility
- Workflows saved with seven outputs load unchanged; the eighth output simply appears unconnected.
- No new dependencies.
- Python 3.10+, ComfyUI 0.47.1+.