from importlib import import_module, util
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

modules = (
    "seed.kernel_paths",
    "seed.core.qbit_dialer",
    "seed.core.utils",
    "seed.core.handshake_manager",
)

for name in modules:
    import_module(name)
    print(f"IMPORT PASS: {name}")

from seed.core.handshake_manager import generate_track
from seed.core.qbit_dialer import qbit_dialer

track_id = generate_track(channel="CH-CI")
assert str(track_id).startswith("CH-CI-"), track_id
assert not qbit_dialer, "CI must not construct or attach a runtime dialer"
print(f"TRACK ID PASS: {track_id}")
print("DIALER PROXY PASS: no instance constructed")

if util.find_spec("SRegistry") is None:
    print("::warning::QbitDialer class import is blocked: authoritative SRegistry package is absent.")
else:
    from seed.core.qbit_dialer import QbitDialer
    assert QbitDialer is not None
    print("QBIT DIALER CLASS IMPORT PASS")
