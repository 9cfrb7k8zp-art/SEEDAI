from pathlib import Path
import ast

root = Path(__file__).resolve().parents[1]
sys_path = str(root)
import sys
sys.path.insert(0, sys_path)

modules = (
    "seed.kernel_paths",
    "seed.core.qbit_dialer",
    "seed.core.utils",
    "seed.core.handshake_manager",
)
from importlib import import_module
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

qbit_source = (root / "seed/core/dialers/qbit_dialer.py").read_text(encoding="utf-8-sig")
qbit_ast = ast.parse(qbit_source)
assert any(isinstance(node, ast.ClassDef) and node.name == "QbitDialer" for node in qbit_ast.body)
assert any(isinstance(node, ast.FunctionDef) and node.name == "attach_oracle" for node in qbit_ast.body)
assert not any(isinstance(node, ast.ImportFrom) and node.module == "Oracle.oracle_tools" for node in qbit_ast.body)
print("QBIT DIALER STATIC CONTRACT PASS: class present; Oracle import deferred")

registry_source = (root / "SRegistry/__init__.py").read_text(encoding="utf-8-sig")
registry_ast = ast.parse(registry_source)
registry_functions = {node.name for node in registry_ast.body if isinstance(node, ast.FunctionDef)}
assert {"register_module", "register_node", "register_service", "bootstrap"}.issubset(registry_functions)
assert "SEED_KERNEL_REGISTRY" in registry_source
print("SREGISTRY API STATIC CONTRACT PASS")
