"""Load and validate the selected recognition profile."""
import json
from pathlib import Path


def load_config(path):
    path = Path(path)
    config = json.loads(path.read_text())
    if not isinstance(config.get('microphone', 'default'), str) or not config.get('microphone', 'default').strip():
        raise ValueError('microphone must be a non-empty source name or default')
    if not isinstance(config.get('shortcut', '<Control>space'), str) or not config.get('shortcut', '<Control>space').strip():
        raise ValueError('shortcut must be a non-empty GNOME accelerator')
    if config.get('punctuation', 'model') not in ('model', 'remove'):
        raise ValueError('punctuation must be model or remove')
    if config.get('notifications', 'all') not in ('all', 'errors', 'off'):
        raise ValueError('notifications must be all, errors, or off')
    name = config.get('active_profile')
    profiles = config.get('profiles', {})
    if not isinstance(name, str) or name not in profiles:
        raise ValueError(f'Unknown active_profile {name!r}; choose one of: {", ".join(profiles)}')
    profile = profiles[name]
    if profile.get('engine') != 'tinyasr':
        raise ValueError(f'Unsupported engine in profile {name!r}: {profile.get("engine")!r}')
    for key in ('library', 'model', 'vad', 'language'):
        if not isinstance(profile.get(key), str) or not profile[key].strip():
            raise ValueError(f'Profile {name!r} requires a non-empty {key}')
    base = path.parent
    for key in ('library', 'model', 'vad'):
        file = base / profile[key]
        if not file.is_file():
            raise ValueError(f'Profile {name!r}: {key} file not found: {file}')
    for key, minimum in (('threads', 1), ('beam', 1)):
        if type(profile.get(key)) is not int or profile[key] < minimum:
            raise ValueError(f'Profile {name!r}: {key} must be an integer >= {minimum}')
    mode = profile.get('language_mode', 'fixed')
    if mode not in ('fixed', 'auto'):
        raise ValueError(f'Profile {name!r}: language_mode must be fixed or auto')
    if mode == 'auto':
        candidates = profile.get('detection_candidates')
        if not isinstance(candidates, list) or not candidates or any(not isinstance(x, str) or not x.strip() or ',' in x for x in candidates):
            raise ValueError('detection_candidates must be a non-empty list of language codes')
        if not isinstance(profile.get('detection_model'), str) or not (base / profile['detection_model']).is_file():
            raise ValueError('detection_model file not found')
        seconds = profile.get('detection_seconds', 3)
        if type(seconds) not in (int, float) or not 1 <= seconds <= 10:
            raise ValueError('detection_seconds must be between 1 and 10')
    return config, profile
