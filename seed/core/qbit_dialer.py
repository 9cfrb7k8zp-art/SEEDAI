# Compatibility imports for the authoritative runtime-owned QbitDialer.
# This module never constructs or starts a dialer instance.

class _RuntimeQbitDialerProxy:
    def _resolve(self):
        import seed.core as core
        lock = getattr(core, "_runtime_lock", None)
        if lock is None:
            return getattr(core, "_qbit_dialer", None)
        with lock:
            return getattr(core, "_qbit_dialer", None)

    def __bool__(self):
        return self._resolve() is not None

    def __getattr__(self, name):
        target = self._resolve()
        if target is None:
            raise AttributeError(
                "The authoritative QbitDialer has not been attached to seed.core"
            )
        return getattr(target, name)

    def __repr__(self):
        target = self._resolve()
        return f"<QbitDialerProxy attached={target is not None}>"


qbit_dialer = _RuntimeQbitDialerProxy()


def __getattr__(name):
    if name == "QbitDialer":
        from importlib import import_module
        module = import_module("seed.core.dialers.qbit_dialer")
        return getattr(module, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


__all__ = ["QbitDialer", "qbit_dialer"]
