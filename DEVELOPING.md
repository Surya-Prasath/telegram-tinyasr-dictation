# Developer guide

This guide is for human and AI contributors. Read `README.md` first for supported platforms and user-visible behavior. Preserve the separation between desktop integration, output delivery and speech recognition; do not present the Windows/macOS runtime build as a working desktop application.

## Architecture

1. `app/main.py` runs a persistent Linux daemon, owns the Unix socket and captures PCM via the desktop adapter. A second invocation sends the toggle request. It constructs an engine and a per-session output handler.
2. `app/config.py` validates the active profile and preferences. Configuration is read at daemon startup. The X11 hotkey helper owns the configured shortcut only while the daemon is running.
3. `app/platforms/linux_x11.py` contains current capture, notification, X11 typing and clipboard operations; `hotkey.py` handles X11 shortcut registration. Unix IPC and daemon locking remain Linux-specific. Windows needs equivalents before the app can run there.
4. `engine/tinyasr/backend.py` wraps TinyASR C API v10 using `ctypes`: load, optional language detection, session push/finish and cleanup. Recognition takes mono 16 kHz float32 PCM. The model is loaded once; sessions are created per dictation.
5. `app/output.py` handles committed text: `stream`, `complete`, or `clipboard`. Partial recognition events are not typed. Text follows current focus; there is no focus safety guard.

Models and native binaries are intentionally ignored by Git. `config.json` is tracked and describes the expected local paths. Only TinyASR is implemented; adding another engine requires an adapter and integration, not merely a configuration change.

## Tests

Run from the project root:

```sh
python3 -m unittest discover -s tests -v
python3 -m compileall -q app engine tests
python3 tests/check_engine.py /path/to/16khz-mono-float32.f32
```

The first two need no model or native library. The last requires the configured runtime and model and performs actual transcription. `tests/ci_smoke.py /path/to/library` downloads pinned, SHA-256-checked English test assets and tests real recognition; it requires network access. Unit tests don't exercise actual microphone, GUI focus, keyboard input or shortcut registration—test those manually on each supported desktop.

`python3 app/check.py` checks active-profile compatibility without recording; `--online` additionally checks upstream model hashes and compares the current upstream engine revision to the CI pin. It does not establish the provenance of an installed library, prove accuracy, compare inactive profiles, or automatically install updates. Maintain `PINNED_ENGINE` in `app/check.py` when updating the CI engine pin.

## Build and update the engine

The CI-pinned upstream revision is `c2e03f26442ab2e4b9e14c3919a85eede2f86d84`. With Git and a recent stable Rust toolchain (edition 2024 support), on Linux:

```sh
git clone --no-checkout https://github.com/dkaraush/tinyasr.git tinyasr-upstream
git -C tinyasr-upstream sparse-checkout init --no-cone
git -C tinyasr-upstream sparse-checkout set src include Cargo.toml LICENSE
git -C tinyasr-upstream checkout c2e03f26442ab2e4b9e14c3919a85eede2f86d84
cd tinyasr-upstream
python3 -c 'from pathlib import Path; p = Path("Cargo.toml"); s = p.read_text(); assert "crate-type = [\"rlib\", \"staticlib\"]" in s; p.write_text(s.replace("crate-type = [\"rlib\", \"staticlib\"]", "crate-type = [\"rlib\", \"staticlib\", \"cdylib\"]"))'
cargo build --release --features c-api --lib
```

Copy the generated `target/release/libtinyasr.so` to this project's `engine/tinyasr/libtinyasr.so`. Build for the target architecture. Check the upstream license and model compatibility. The adapter rejects APIs other than v10. Updating the pinned revision can require adapter changes, new tests, and updated model compatibility checks. Don't silently replace a user's runtime or models.

## CI and platform work

`.github/workflows/build.yml` runs platform-independent tests, builds the pinned native runtime and performs English transcription on Linux, Windows and macOS runners. Artifacts contain native libraries and license only—not the desktop app, installers or models. Workflow syntax and Linux behavior were checked locally; GitHub runners still need an actual execution to establish their results. Keep checksums, upstream revision and test data aligned when updating.

For Windows support, first replace or abstract the Unix-only `fcntl`, Unix socket and GNOME setup, then implement and test microphone, hotkey, text injection, clipboard, notifications and startup integration. Avoid hardcoded Linux commands in shared layers. macOS requires analogous platform work and permissions. Add automated tests where possible and record manual desktop testing; a successful native engine build does not prove desktop functionality.

Notification duration policy is shared in `app/notifications.py`: stop warnings target one second, ordinary status 1.2 seconds and errors four seconds. A future Windows adapter must implement delivery and replacement of stale notifications, use this policy where the OS permits it, and be tested on Windows. Windows notification APIs may enforce their own display durations; do not claim exact timing until verified. No Windows notification adapter currently exists.

### Windows verification

The pinned runtime has been cross-compiled for `x86_64-pc-windows-gnu`, with a linker warning, but inference has not yet been validated on Windows. The GNU cross-build differs from GitHub's Windows MSVC build. Test on actual Windows before claiming support.
