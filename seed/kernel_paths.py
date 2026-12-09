# ==========================================================
# FILE: kernel_paths.py
# PATH: SEED_ROOT/seed/kernel_paths.py
# SINGLE SOURCE OF TRUTH FOR KERNEL PATHS
# ==========================================================

from pathlib import Path
import json
import logging

logger = logging.getLogger("SEED_INIT")

# --------------------------
# Directories
# --------------------------
SEED_ROOT = Path(__file__).parent.parent
SEED_DIR = SEED_ROOT / "seed"

RUNTIME_DIR = SEED_DIR / "runtime"
RUNTIME_DIR.mkdir(parents=True, exist_ok=True)

# --------------------------
# Runtime state file
# --------------------------
RUNTIME_STATE_FILE = RUNTIME_DIR / "seed_runtime_state.json"

# Create the file if missing
if not RUNTIME_STATE_FILE.exists():
    try:
        with open(RUNTIME_STATE_FILE, "w", encoding="utf-8") as f:
            json.dump({}, f)  # initialize empty JSON
        logger.info(f"[SEED_INIT] Created missing runtime state file: {RUNTIME_STATE_FILE}")
    except Exception as e:
        logger.error(f"[SEED_INIT] Failed to create runtime state file: {e}")

# --------------------------
# Example info log for SEED tree
# --------------------------
logger.info("[SEED_INIT] # [SEED-TREE] Node registered: seed.core (kernel-core)")
