# Telegram TinyASR Dictation

Local speech-to-text dictation powered by [TinyASR](https://github.com/dkaraush/tinyasr). Press **Ctrl+Space** to start and stop. This is an independent project, not an official Telegram app.

**Status:** experimental Linux/X11 desktop app. Windows support is planned, not implemented. The native engine builds for multiple platforms in CI, but those builds are not desktop installers.

## Use

Focus a text field, press **Ctrl+Space**, speak, then press it again to stop. The app types into the window active when dictation starts. If the active window changes, listening stops automatically; text not already inserted is discarded and the clipboard is unchanged. **A browser tab switch within the same window is not detected**, and the app cannot verify that a text field remains focused; keystrokes may trigger shortcuts or enter sensitive fields. Stop dictation before switching tabs or focusing a non-text field. Close other apps using the same shortcut.

## Linux setup

Install Python 3, Python Xlib (`python3-xlib` on Ubuntu), `parec`, `gdbus`, `xdotool` and `xclip`. The optional panel indicator needs Python GObject, GTK 3, Ayatana AppIndicator introspection and desktop support for AppIndicators.

Model and native library files are excluded from Git. Build the API-v10 runtime following [DEVELOPING.md](DEVELOPING.md), or obtain a compatible CI runtime artifact, and place it at `engine/tinyasr/libtinyasr.so`. Download `en-ru-uk.tzf.gz` and `silero_vad.onnx.gz` from [Telegram's models](https://huggingface.co/TelegramMessenger/TinyASR/tree/main/models) into `models/`. Automatic language detection also needs `tinylid.bin.gz`.

Start the service from the project directory:

```sh
python3 app/main.py --daemon
```

Wait for the ready notification. The running app registers the shortcut itself and releases it when it exits; remove any old desktop shortcut for this app to avoid a conflict. `python3 app/main.py` in another terminal also toggles manually. Startup is managed by the OS.

## Settings

Edit `config.json`, then restart the service:

- `output_mode`: `stream` (default), `clipboard`, or `complete` (type once after stopping).
- `microphone`: `default` or a source name from `pactl list short sources`.
- `punctuation`: `model` (default) or `remove` (strips all punctuation, including apostrophes).
- `notifications`: `all`, `errors`, or `off`. Without an indicator or notifications there is no recording signal.
- `shortcut`: X11 accelerator such as `<Control>space`. The app grabs it while running and releases it on exit. Restart the service after changing it; conflicting global shortcuts prevent registration.
- `active_profile`: choose a profile under `profiles`. Each profile selects its engine, model, language, threads and beam. Only TinyASR is implemented.

For fixed language, set `language_mode` to `fixed` and choose the model's `language` code. For `auto`, configure `detection_model`, `detection_candidates`, and `detection_seconds` (1–10). Detection adds startup delay and chooses one language for the entire dictation, only from the selected model's candidates. Download other language models separately. Restart after changing profiles.

## Checks and troubleshooting

```sh
python3 app/check.py          # manually check installed compatibility
python3 app/check.py --online # also compare upstream updates
python3 -m unittest discover -s tests -v
```

Checks do not run automatically or update files. A passing compatibility check does not guarantee recognition accuracy or desktop integration.

If the shortcut does nothing, check that the service is running and no other application owns the shortcut. If speech isn't recognized, check the microphone source and permissions. If text doesn't appear, check the focused field or paste manually in clipboard mode. The panel indicator requires a compatible desktop.

See [DEVELOPING.md](DEVELOPING.md) for architecture, engine builds, CI, platform limitations and testing. Application code is licensed under [Apache 2.0](LICENSE); the upstream engine and models have their own license and attribution requirements.
