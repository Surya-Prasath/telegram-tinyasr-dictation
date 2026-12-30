"""Platform-independent notification policy, in milliseconds."""


def duration_ms(title):
    title = title.lower()
    if 'stopped' in title:
        return 1000
    if 'error' in title:
        return 4000
    return 1200
