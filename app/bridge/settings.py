"""Numbers the bridge works to, each one overridable by a setting.

Each limit keeps its default as a constant in its own module; `number` reads
the setting when it is used (not at import, since `app/.env` is loaded after
the modules), so a test can still change the constant. The table of
settings is in docs/reference.md.
"""

import os
import sys

_warned: set[str] = set()


def number(name: str, default, low=None):
    """The setting `name` as a number of the default's type, or the default
    when it is unset, empty or not a number (said once on stderr). `low`, if
    given, is the smallest value allowed."""
    raw = os.environ.get(name, "").strip()
    if not raw:
        return default
    try:
        value = float(raw)
        value = int(value) if isinstance(default, int) else value
    except ValueError:
        if name not in _warned:
            _warned.add(name)
            print(f"{name}={raw!r} is not a number; using {default}", file=sys.stderr)
        return default
    return max(low, value) if low is not None else value
