# ==========================================================
# SEED-AI LEARNING ENGINE (ORACLE LEARNING)
#
# File: oracle_learning.py
# Path: C:\SEED_ROOT\Oracle\oracle_learning.py
#
# ROLE
# ----
# Oracle Learning / lesson progression / guidance layer.
#
# ARCHITECTURE
# ------------
# OracleLearning
#       |
#       | observes lesson state
#       v
# Lesson / Progress State
#       |
#       | proposes learning action
#       v
# Oracle
#       |
#       v
# proposal / Qbit boundary
#       |
#       v
# HeartbeatEmitter
#       |
#       v
# QbitQueueLoop
#       |
#       v
# QbitDialer.create_task()
#       |
#       v
# normal Thought Loop
#
# IMPORTANT
# ---------
# OracleLearning does NOT:
#
# - create a Qbit
# - create a queue
# - create a heartbeat
# - create an EventBus
# - create a QbitDialer
# - directly execute commands
# - bypass QbitQueueLoop
# - bypass QbitDialer.create_task()
# - bypass submit_command()
#
# OracleLearning is a learning/proposal layer only.
#
# STATE
# -----
# OracleLearning uses the authoritative OracleState object from:
#
# Oracle.oracle_state
#
# It does NOT define a second OracleState.
# ==========================================================

from __future__ import annotations

import json
import logging
import time

from pathlib import Path
from typing import Any, Dict, List, Optional


# ==========================================================
# LOGGING
# ==========================================================

logger = logging.getLogger("ORACLE-LEARNING")

if not logger.handlers:
    handler = logging.StreamHandler()

    handler.setFormatter(
        logging.Formatter(
            "[ORACLE-LEARNING] %(asctime)s | "
            "%(levelname)s | %(message)s"
        )
    )

    logger.addHandler(handler)

logger.setLevel(logging.INFO)
logger.propagate = False


# ==========================================================
# PATHS
# ==========================================================

ORACLE_ROOT = Path(__file__).resolve().parent

ORACLE_LESSONS = (
    ORACLE_ROOT
    / "runtime"
    / "lessons"
)

ORACLE_LESSONS.mkdir(
    parents=True,
    exist_ok=True,
)


# ==========================================================
# LEARNING ENGINE
# ==========================================================

class OracleLearning:

    def __init__(
        self,
        oracle: Any = None,
    ) -> None:

        self.orc = oracle

        self._ensure_state_integrity()

        logger.info(
            "[LEARNING] Oracle Learning Engine initialized"
        )

    # ======================================================
    # ORACLE ATTACHMENT
    # ======================================================

    def attach(
        self,
        oracle: Any,
    ) -> bool:

        if oracle is None:
            return False

        self.orc = oracle

        self._ensure_state_integrity()

        logger.info(
            "[LEARNING] Attached to authoritative Oracle"
        )

        return True

    # ======================================================
    # STATE
    # ======================================================

    def _get_state(
        self,
    ) -> Any:

        if self.orc is None:
            return None

        return getattr(
            self.orc,
            "state",
            None,
        )

    def _ensure_state_integrity(
        self,
    ) -> None:

        state = self._get_state()

        if state is None:
            return

        if not hasattr(
            state,
            "lessons_completed",
        ):
            state.lessons_completed = []

        if not hasattr(
            state,
            "lesson_progress",
        ):
            state.lesson_progress = {}

        if not hasattr(
            state,
            "modules_loaded",
        ):
            state.modules_loaded = []

        if not hasattr(
            state,
            "scheduler_queue",
        ):
            state.scheduler_queue = []

        if not hasattr(
            state,
            "learning_history",
        ):
            state.learning_history = []

        self._save_state()

    def _save_state(
        self,
    ) -> None:

        state = self._get_state()

        if state is None:
            return

        try:

            save = getattr(
                state,
                "save",
                None,
            )

            if callable(save):
                save()

        except Exception as exc:

            logger.warning(
                "[LEARNING] State save failed: %s",
                exc,
            )

    # ======================================================
    # LESSON LOADING
    # ======================================================

    def load_lessons(
        self,
    ) -> List[Dict[str, Any]]:

        lessons: List[Dict[str, Any]] = []

        for lesson_file in sorted(
            ORACLE_LESSONS.glob(
                "lesson_*.json"
            )
        ):

            try:

                with lesson_file.open(
                    "r",
                    encoding="utf-8",
                ) as handle:

                    lesson = json.load(handle)

                if isinstance(
                    lesson,
                    dict,
                ):

                    lessons.append(
                        lesson
                    )

            except Exception as exc:

                logger.warning(
                    "[LEARNING] Failed to load %s: %s",
                    lesson_file.name,
                    exc,
                )

        return lessons

    # ======================================================
    # LESSON STATUS
    # ======================================================

    def is_completed(
        self,
        lesson_id: Any,
    ) -> bool:

        state = self._get_state()

        if state is None:
            return False

        return lesson_id in getattr(
            state,
            "lessons_completed",
            [],
        )

    # ======================================================
    # AUTO TEACH
    # ======================================================

    def auto_teach(
        self,
    ) -> Optional[Any]:

        state = self._get_state()

        if state is None:

            logger.debug(
                "[LEARNING] Waiting for Oracle state"
            )

            return None

        lessons = self.load_lessons()

        for lesson in lessons:

            lesson_id = lesson.get(
                "id"
            )

            title = lesson.get(
                "title",
                "Untitled",
            )

            if lesson_id is None:
                continue

            if self.is_completed(
                lesson_id
            ):
                continue

            progress = state.lesson_progress.get(
                lesson_id
            )

            if isinstance(
                progress,
                dict,
            ):

                if progress.get(
                    "status"
                ) == "in-progress":

                    continue

            state.lesson_progress[
                lesson_id
            ] = {
                "status": "in-progress",
                "title": title,
                "started": time.time(),
            }

            self._record_learning_event(
                "LESSON_STARTED",
                {
                    "lesson_id": lesson_id,
                    "title": title,
                },
            )

            self._save_state()

            logger.info(
                "[LEARNING] Lesson selected | id=%s | title=%s",
                lesson_id,
                title,
            )

            self._propose_learning_action(
                lesson
            )

            return lesson_id

        return None

    # ======================================================
    # COMPLETE LESSON
    # ======================================================

    def complete_lesson(
        self,
        lesson_id: Any,
    ) -> bool:

        state = self._get_state()

        if state is None:
            return False

        completed = getattr(
            state,
            "lessons_completed",
            None,
        )

        if completed is None:

            state.lessons_completed = []

            completed = (
                state.lessons_completed
            )

        if lesson_id in completed:
            return False

        completed.append(
            lesson_id
        )

        state.lesson_progress[
            lesson_id
        ] = {
            "status": "completed",
            "completed": time.time(),
        }

        self._record_learning_event(
            "LESSON_COMPLETED",
            {
                "lesson_id": lesson_id,
            },
        )

        self._save_state()

        logger.info(
            "[LEARNING] Lesson completed | id=%s",
            lesson_id,
        )

        return True

    # ======================================================
    # LEARNING PROPOSAL
    # ======================================================

    def _propose_learning_action(
        self,
        lesson: Dict[str, Any],
    ) -> Optional[Any]:

        if self.orc is None:
            return None

        lesson_id = lesson.get(
            "id"
        )

        title = lesson.get(
            "title",
            "Untitled",
        )

        proposal = {
            "type": "LEARNING_REQUEST",
            "request": "teach_lesson",
            "lesson_id": lesson_id,
            "title": title,
            "source": "oracle_learning",
            "timestamp": time.time(),
        }

        proposer = getattr(
            self.orc,
            "propose_learning",
            None,
        )

        if callable(proposer):

            try:

                return proposer(
                    proposal
                )

            except Exception as exc:

                logger.warning(
                    "[LEARNING] Oracle learning proposal failed: %s",
                    exc,
                )

                return None

        proposer = getattr(
            self.orc,
            "propose",
            None,
        )

        if callable(proposer):

            try:

                return proposer(
                    proposal
                )

            except Exception as exc:

                logger.warning(
                    "[LEARNING] Oracle proposal failed: %s",
                    exc,
                )

                return None

        logger.debug(
            "[LEARNING] Proposal deferred; "
            "Oracle proposal boundary unavailable"
        )

        return None

    # ======================================================
    # MODULE PROPOSAL
    # ======================================================

    def auto_propose_module(
        self,
        lesson_id: Any,
    ) -> Optional[Any]:

        if self.orc is None:
            return None

        module_tag = (
            f"lesson_{lesson_id}_module"
        )

        state = self._get_state()

        if state is None:
            return None

        for path in getattr(
            state,
            "modules_loaded",
            [],
        ):

            if module_tag in str(path):
                return None

        module_name = (
            f"{module_tag}_{int(time.time())}"
        )

        proposal = {
            "type": "MODULE_PROPOSAL",
            "lesson_id": lesson_id,
            "module_name": module_name,
            "source": "oracle_learning",
            "timestamp": time.time(),
        }

        proposer = getattr(
            self.orc,
            "propose_module",
            None,
        )

        if not callable(
            proposer
        ):

            logger.debug(
                "[LEARNING] Module proposal deferred | "
                "Oracle module proposal boundary unavailable"
            )

            return None

        try:

            result = proposer(
                module_name,
                proposal,
            )

            logger.info(
                "[LEARNING] Module proposal submitted | %s",
                module_name,
            )

            return result

        except Exception as exc:

            logger.warning(
                "[LEARNING] Module proposal failed | %s | %s",
                module_name,
                exc,
            )

            return None

    # ======================================================
    # LEARNING HISTORY
    # ======================================================

    def _record_learning_event(
        self,
        event_type: str,
        data: Dict[str, Any],
    ) -> None:

        state = self._get_state()

        if state is None:
            return

        history = getattr(
            state,
            "learning_history",
            None,
        )

        if history is None:

            state.learning_history = []

            history = (
                state.learning_history
            )

        history.append(
            {
                "event": event_type,
                "time": time.time(),
                "data": data,
            }
        )

        if len(history) > 500:
            del history[:-500]

    # ======================================================
    # SCHEDULER
    # ======================================================

    def _run_scheduler(
        self,
    ) -> int:

        state = self._get_state()

        if state is None:
            return 0

        queue = getattr(
            state,
            "scheduler_queue",
            [],
        )

        if not isinstance(
            queue,
            list,
        ):
            return 0

        processed = 0

        for task in list(queue):

            if not isinstance(
                task,
                dict,
            ):
                continue

            name = task.get(
                "name",
                "unnamed",
            )

            proposer = getattr(
                self.orc,
                "propose_scheduler_task",
                None,
            )

            if not callable(
                proposer
            ):

                logger.debug(
                    "[LEARNING] Scheduler task deferred | %s",
                    name,
                )

                continue

            try:

                proposer(
                    task
                )

                if task in queue:
                    queue.remove(
                        task
                    )

                processed += 1

                logger.info(
                    "[LEARNING] Scheduler proposal submitted | %s",
                    name,
                )

            except Exception as exc:

                logger.error(
                    "[LEARNING] Scheduler proposal failed | "
                    "%s | %s",
                    name,
                    exc,
                )

        if processed:
            self._save_state()

        return processed

    # ======================================================
    # PUBLIC CYCLE
    # ======================================================

    def run_cycle(
        self,
    ) -> Dict[str, Any]:

        result = {
            "timestamp": time.time(),
            "lesson_selected": None,
            "scheduler_processed": 0,
        }

        logger.debug(
            "[LEARNING] Running learning cycle"
        )

        try:

            result[
                "lesson_selected"
            ] = self.auto_teach()

        except Exception:

            logger.exception(
                "[LEARNING] Lesson cycle failed"
            )

        try:

            result[
                "scheduler_processed"
            ] = self._run_scheduler()

        except Exception:

            logger.exception(
                "[LEARNING] Scheduler cycle failed"
            )

        return result


# ==========================================================
# OPTIONAL FACTORY
# ==========================================================

def create_learning_engine(
    oracle: Any = None,
) -> OracleLearning:

    return OracleLearning(
        oracle=oracle
    )


# ==========================================================
# PUBLIC API
# ==========================================================

__all__ = [
    "OracleLearning",
    "create_learning_engine",
]