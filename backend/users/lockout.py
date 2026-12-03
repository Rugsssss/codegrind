from django.core.cache import cache


MAX_FAILURES = 5
WINDOW_SECONDS = 15 * 60

LOCKED_MESSAGE = (
    "Too many failed attempts. Please wait 15 minutes and try again."
)

def _key(scope, identifier):
    return f"lockout:{scope}:{str(identifier).lower()}"


def is_locked(scope, identifier):
    return cache.get(_key(scope, identifier), 0) >= MAX_FAILURES


def record_failure(scope, identifier):
    key = _key(scope, identifier)
    # The window starts at the first failure and isn't extended by later ones.
    cache.add(key, 0, WINDOW_SECONDS)
    try:
        cache.incr(key)
    except ValueError:  # expired between add() and incr()
        cache.set(key, 1, WINDOW_SECONDS)


def reset(scope, identifier):
    cache.delete(_key(scope, identifier))
