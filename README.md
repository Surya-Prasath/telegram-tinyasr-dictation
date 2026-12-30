# Telegram TinyASR Dictation

An experimental desktop dictation app using TinyASR. Press **Ctrl+Space** to start speaking, then press it again to stop. Audio is processed locally; by default, recognized segments are typed into the focused field.

An independent project using [TinyASR](https://github.com/dkaraush/tinyasr) and Telegram's published models; it is not an official Telegram application.

**Current support:** Linux/X11 only. Windows is planned, macOS is optional; neither desktop app is implemented yet. The project is a prototype, not a ready-made installer. See [Developer guide](DEVELOPING.md) for architecture, testing, and CI.

## Quick start: existing installation

On the machine where the service and shortcut are already configured:

1. Focus a text field and press **Ctrl+Space**.
2. Speak; committed segments appear as they are recognized.
3. Press **Ctrl+Space** again to stop. The final segment may take a moment.

If another app such as Handy uses the same shortcut, close it or change one of the shortcuts. Text goes to the currently focused window—even a password field. Stop dictation before switching to a sensitive field.

## Setup on Linux/X11

You need Python 3, `parec` (PulseAudio or PipeWire compatibility), `notify-send`, `xdotool` for typing, and `xclip` for clipboard mode. Install these through your distribution's package manager. An X11 desktop session is required.

The optional status indicator needs GTK 3, Python GObject and Ayatana AppIndicator introspection (`gir1.2-ayatanaappindicator3-0.1` on Ubuntu), plus a desktop that displays AppIndicators. Its menu shows starting, ready, listening or finishing. Dictation still runs if the indicator is unavailable; without it and with notifications disabled there is no visual recording indicator.

The repository excludes downloaded model files and native libraries, so a fresh checkout **cannot run immediately**. Obtain a compatible API-v10 `libtinyasr.so` for your Linux architecture by building the pinned upstream revision described in [DEVELOPING.md](DEVELOPING.md), or download the corresponding GitHub Actions runtime artifact if one is available. Place it at `engine/tinyasr/libtinyasr.so`.

Download `en-ru-uk.tzf.gz`, `silero_vad.onnx.gz`, and (only for automatic language detection) `tinylid.bin.gz` from [Telegram's TinyASR models](https://huggingface.co/TelegramMessenger/TinyASR/tree/main/models) into `models/`. Model and runtime versions must be compatible. Then from the project directory:

```sh
python3 app/main.py --daemon
```

Wait for the ready notification. In a second terminal, run `python3 app/main.py` to toggle recording. To use a shortcut, add a custom desktop shortcut pointing to `/usr/bin/python3 /absolute/path/to/project/app/main.py` (adjust the Python path if needed). To launch the daemon automatically, use your OS's startup applications settings. Restart the daemon after changing settings.

## Project layout

- `app/main.py`: microphone capture, toggle and notifications; `app/output.py`: text delivery.
- `engine/tinyasr/backend.py`: adapter for TinyASR C API version 10.
- `engine/tinyasr/libtinyasr.so`: native runtime, built for Linux x86-64; `LICENSE` is its Apache 2.0 license.
- `models/`: compressed recognition and voice-activity models (also Apache 2.0 under the upstream license).
- `config.json`: named language/model profiles, selected profile and output mode. Paths are relative to this directory; absolute paths also work.

Wayland text injection is not supported. Native runtime libraries are architecture-specific.

## Cross-platform builds

`.github/workflows/build.yml` runs unit tests, builds the TinyASR C API shared library and transcribes a pinned English sample on GitHub's Linux, Windows and macOS runners on pushes and pull requests. Test models and audio are downloaded from pinned revisions and checked with SHA-256. It uploads **native runtime libraries only**, not finished application installers or models. The workflow runs after this project is pushed to a GitHub repository with Actions enabled; it has not yet been verified on GitHub. The workflow passes actionlint, and the Linux build, unit tests and actual sample transcription have been verified locally. CI requires access to GitHub and Hugging Face; download outages or upstream changes can still fail builds.

The desktop application currently works only on Linux/X11. Its Linux-specific microphone, typing, clipboard and notification operations are isolated in `app/platforms/linux_x11.py`; shortcut registration remains desktop-managed. A Windows implementation still needs its own microphone, keyboard input, clipboard, notification, shortcut, process communication and startup integration, plus end-to-end testing. macOS needs equivalent integration and permissions. CI building the engine does not make those desktop integrations work. No Windows or macOS application artifact is currently claimed as usable.

## Configuration

Edit `config.json` with a text editor. Preserve valid JSON (double quotes and no trailing commas). Changes take effect when the daemon is restarted; the desktop manages the shortcut separately.

### Output modes

Set `output_mode` in `config.json` and restart the daemon:

- `stream` (default): type finalized segments as they are recognized, without changing the clipboard.
- `clipboard`: copy the complete transcript after stopping; paste it yourself.
- `complete`: type the complete transcript once after stopping, without changing the clipboard.

All modes process speech while you speak; finishing may take additional time. The streaming mode types only committed segments, not partial words. Both typing modes type into whichever window is focused at the time, including password fields. Stop dictation before switching to a sensitive field. Notifications and input may fail on unsupported desktop configurations.

### Other preferences

Edit `config.json` and restart the daemon to apply:

- `microphone`: `default` uses the system default input; otherwise use a PulseAudio/PipeWire source name shown by `pactl list short sources`. Avoid monitor sources unless intended. Currently Linux only.
- `notifications`: `all`, `errors`, or `off`. `off` also hides error notifications. If the optional indicator is unavailable, there is no visual recording indicator.
- `punctuation`: `model` keeps TinyASR's automatic punctuation (default); `remove` strips all Unicode punctuation from the recognized text, including apostrophes, hyphens and punctuation in numbers. This is post-processing, not a model-level setting.
- `shortcut`: a GNOME accelerator such as `<Control>space`. Changing this value alone does not change the desktop shortcut. On GNOME, run `python3 app/configure_shortcut.py` to update an existing shortcut for this project. It checks common GNOME bindings but cannot detect every application-level conflict; check GNOME Settings and other applications. Alternatively set the shortcut in GNOME Settings manually. Other desktops require their own shortcut setup.

Startup remains managed by the operating system, independently of these settings.

## Other languages and updates

The active profile defaults to `english`. To add another language, download its compatible `.tzf.gz` file from [TelegramMessenger/TinyASR](https://huggingface.co/TelegramMessenger/TinyASR/tree/main/models), put it in `models/`, and add a profile to `config.json`. For example, add this alongside `english` under `profiles`:

```json
"hindi": {
  "engine": "tinyasr",
  "library": "engine/tinyasr/libtinyasr.so",
  "model": "models/hi-mr-ur.tzf.gz",
  "vad": "models/silero_vad.onnx.gz",
  "language": "hi",
  "threads": 4,
  "beam": 4
}
```

Then set `active_profile` to `hindi` and restart the daemon. Japanese follows the same pattern with the appropriate upstream model and language code. Each chosen model must support its configured language code. Only the English-capable speech model is included; other models must be downloaded separately. `en-ru-uk` also supports Russian and Ukrainian, so separate profiles can share its model file. Models and runtime must be compatible; the runtime checks model format on load.

### Fixed or automatic language selection

Each profile can set `language_mode` to `fixed` (the default) or `auto`. Fixed uses its `language` code. Automatic uses `detection_model` (TinyLID), `detection_candidates` (codes supported by the selected speech model), and `detection_seconds` (1–10 seconds of initial audio, default 3). The bundled English profile lists `en`, `ru`, and `uk` because the installed speech model supports all three.

Automatic detection buffers the initial audio before selecting one language for that entire dictation. This adds startup latency, and short, noisy, silent or mixed-language speech may be misidentified. Detection chooses the best listed candidate even if another language is spoken; it doesn't select a different speech model or switch languages mid-session. To change model or candidate set, select a different profile and restart the daemon. If no speech is detected, no transcript is produced. TinyLID adds about 3.7 MiB compressed.

For engine updates, see [DEVELOPING.md](DEVELOPING.md). Changing the engine name in configuration does not add support for another engine.

### Check compatibility and updates

Before using changed models or an engine, run from the project directory:

```sh
python3 app/check.py          # offline: load configured engine and model
python3 app/check.py --online # also compare upstream versions and model checksums
```

The offline check validates the active profile, loads the engine, speech model and VAD, and creates recognition sessions for the configured language or auto-detection candidates. In automatic mode it also loads TinyLID. The online check compares the CI engine revision to upstream and compares the active model files to upstream files of the same name. A difference means **review and test**, not necessarily that an update is safe or required; the CI pin may not identify your installed library. Checks apply only to the active profile. Custom or uncompressed files may not be comparable, and network failures are reported separately. No files are changed automatically.

For stronger verification, also run the sample transcription check described below and test your microphone and typing. A successful load cannot guarantee accuracy or desktop integration. Back up current assets before replacing them, and restart the daemon after a verified update.

## Troubleshooting

- **Shortcut does nothing:** confirm the daemon is running and ready; check for shortcut conflicts and your desktop's keyboard settings. `python3 app/main.py` can toggle it manually.
- **No speech:** check microphone permissions and the selected source with `pactl list short sources`; try the system default. Detection needs enough clear speech.
- **No text in the intended app:** focus the destination field before committed text appears. For clipboard mode, paste manually.
- **Model or library missing:** fresh checkouts exclude these files; follow the setup section. Check `config.json` paths and model compatibility.
- **Settings didn't apply:** restart the daemon. Shortcut changes also need to be applied in the desktop settings.

## Verify with a 16 kHz mono float32 sample

```sh
python3 tests/check_engine.py /path/to/audio.f32
```

This exercises streaming recognition without opening a microphone or typing into any window. Check transcription accuracy separately with your own voice.
