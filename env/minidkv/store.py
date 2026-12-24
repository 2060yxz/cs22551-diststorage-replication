"""In-memory key-value state with versioned writes.

A write is applied only when its version is newer than the version already
stored for that key.  Versions are opaque to the store: it only compares them,
never interprets them.
"""


class Store:
    """Key -> (value, version), newest version wins."""

    def __init__(self):
        self._data = {}

    def apply(self, version, key, value):
        """Apply a write and report whether it became the visible version.

        A write whose version is not newer than the stored one is dropped and
        False is returned; the stored value stays untouched.
        """
        current = self._data.get(key)
        if current is None or version > current[1]:
            self._data[key] = (value, version)
            return True
        return False

    def get(self, key):
        """Return the visible value of `key`, or None when it is absent."""
        item = self._data.get(key)
        return None if item is None else item[0]

    def version(self, key):
        """Return the visible version of `key`, or None when it is absent."""
        item = self._data.get(key)
        return None if item is None else item[1]

    def keys(self):
        """Return the visible keys in ascending order."""
        return sorted(self._data)
