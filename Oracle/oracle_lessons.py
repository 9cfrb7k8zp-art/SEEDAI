# ==========================================================
# SEED-AI Learning Engine (Oracle Learning)
# File: oracle_lessons.py
# Path: C:\SEED_ROOT\Oracle\oracle_lessons.py
#
# VERSION: 3.0.0
#
# ROLE
# ----
# Oracle Learning / Lesson FSM / Cognitive Observation Layer
#
# ARCHITECTURE
# ------------
#
# Qbit
#   |
#   v
# QbitQueueLoop
#   |
#   v
# QbitDialer RECEIVE
#   |
#   v
# ComputeBrain
#   |
#   v
# ThoughtPacket
#   |
#   +----------------------+
#   |                      |
#   v                      v
# TransformerBrain      Oracle Learning
#   |                      |
#   v                      +--> Registry
# proposal                  +--> EventBus
#   |                       +--> TrackSystem
#   v                       +--> Quantum Math
# QbitDialer               +--> Lessons FSM
#   |                       |
# submit_command()          |
#   |                       |
#   v                       v
# execution/result ------> Oracle Learning
#
# OWNERSHIP — LOCKED
# ------------------
#
# OLessons:
#   - stores lessons
#   - evaluates lesson criteria
#   - advances lesson state
#   - unlocks dependent lessons
#   - records observations
#   - classifies ThoughtPackets
#   - preserves Qbit/task/track lineage
#   - discovers existing system handles through Registry
#   - builds learning/proposal contexts
#   - exposes Oracle as "$oracle" to compatible math engines
#   - provides learning feedback to the existing cognition path
#
# OLessons DOES NOT:
#   - create Qbits
#   - create queues
#   - create HeartbeatEmitter instances
#   - create EventBus instances
#   - create QbitDialer instances
#   - execute commands
#   - call submit_command()
#   - bypass QbitQueueLoop
#   - bypass ComputeBrain
#   - bypass TransformerBrain
#   - become command authority
#   - become boot manager
#
# IMPORTANT
# ---------
#
# ThoughtPacket processing is OBSERVATION / LEARNING.
#
# If a ThoughtPacket represents a command:
#
#     OLessons -> proposal/context
#              -> TransformerBrain
#              -> QbitDialer
#              -> submit_command()
#
# OLessons never executes the command itself.
#
# ==========================================================

from __future__ import annotations

import json
import logging
import time

from datetime import datetime, timezone
from pathlib import Path
from typing import (
    Any,
    Callable,
    Dict,
    Iterable,
    List,
    Optional,
)


# ==========================================================
# PATHS
# ==========================================================

ROOT = Path(__file__).resolve().parent

LESSONS_FILE = (
    ROOT
    / "runtime"
    / "lessons.json"
)

TEMP_FILE = (
    ROOT
    / "runtime"
    / "lessons.json.tmp"
)


# ==========================================================
# LOGGING
# ==========================================================

logger = logging.getLogger(
    "ORACLE.LEARNING"
)

if not logger.handlers:

    handler = logging.StreamHandler()

    handler.setFormatter(
        logging.Formatter(
            "[ORACLE-LEARNING] "
            "%(asctime)s | "
            "%(levelname)s | "
            "%(message)s"
        )
    )

    logger.addHandler(handler)

logger.setLevel(logging.INFO)
logger.propagate = False


# ==========================================================
# FSM STATES
# ==========================================================

LESSON_LOCKED = "locked"
LESSON_ACTIVE = "active"
LESSON_COMPLETED = "completed"
LESSON_FAILED = "failed"
LESSON_PAUSED = "paused"


# ==========================================================
# BASIC SEED COMMAND REFERENCE
#
# These are REFERENCES only.
#
# They do NOT create handlers and do NOT authorize execution.
# Actual authority remains QbitDialer.submit_command().
# ==========================================================

REFERENCE_COMMANDS = (
    "COGNITION_STATUS",
    "DEFER",
    "GET_STATE",
    "HEARTBEAT_STATUS",
    "MEASURE",
    "PAUSE_BACKGROUND",
    "PRIORITIZE",
    "QUEUE_STATUS",
    "RESUME",
    "SEND",
    "SNAPSHOT",
    "STATUS",
    "THROTTLE",
    "RUN",
    "STOP",
    "PAUSE",
    "DELETE",
    "REWIND",
    "ERROR",
    "INPUT",
    "OUTPUT",
    "SEARCH",
    "UPDATE_SYSTEMS",
    "RESEARCH",
    "ACTIVATE_VOICE",
    "ADAPT",
    "DEVICE_MANAGER",
    "USER_INPUT",
    "QBIT",
    "AUDIO",
    "VIDEO",
    "SEEDAI_SYSTEM_COMMANDS",
)


# ==========================================================
# HELPERS
# ==========================================================

def _utc_now() -> str:

    return datetime.now(
        timezone.utc
    ).isoformat()


def _safe_json(value: Any) -> Any:

    if value is None:
        return None

    if isinstance(
        value,
        (
            str,
            int,
            float,
            bool,
        ),
    ):
        return value

    if isinstance(value, Path):
        return str(value)

    if isinstance(value, dict):

        return {
            str(key): _safe_json(val)
            for key, val in value.items()
        }

    if isinstance(
        value,
        (list, tuple, set),
    ):

        return [
            _safe_json(item)
            for item in value
        ]

    try:
        return repr(value)

    except Exception:
        return str(
            type(value).__name__
        )


def _criteria_descriptor(
    criteria: Any,
) -> Any:

    if criteria is None:
        return None

    if isinstance(criteria, dict):
        return _safe_json(criteria)

    if isinstance(criteria, str):
        return criteria

    if callable(criteria):

        return {
            "type": "callable",
            "name": getattr(
                criteria,
                "__name__",
                type(criteria).__name__,
            ),
            "runtime_only": True,
        }

    return _safe_json(criteria)


# ==========================================================
# ORACLE LESSON ENGINE
# ==========================================================

class OLessons:

    VERSION = "3.0.0"

    def __init__(
        self,
        decoder: Any = None,
        oracle_core: Any = None,
        registry: Any = None,
        dialer: Any = None,
        event_bus: Any = None,
        track_system: Any = None,
        qbit: Any = None,
        qbit_queue: Any = None,
        heartbeat: Any = None,
        compute_brain: Any = None,
        transformer_brain: Any = None,
        quantum_math: Any = None,
    ) -> None:

        self.decoder = decoder
        self.oracle_core = oracle_core

        # --------------------------------------------------
        # Existing authoritative system handles.
        # --------------------------------------------------

        self.registry = registry
        self.dialer = dialer
        self.event_bus = event_bus
        self.track_system = track_system
        self.qbit = qbit
        self.qbit_queue = qbit_queue
        self.heartbeat = heartbeat
        self.compute_brain = compute_brain
        self.transformer_brain = transformer_brain
        self.quantum_math = quantum_math

        # --------------------------------------------------
        # Persistent lesson graph.
        # --------------------------------------------------

        self.lessons: Dict[
            str,
            Dict[str, Any],
        ] = {}

        # --------------------------------------------------
        # Runtime criteria.
        # --------------------------------------------------

        self._criteria_handlers: Dict[
            str,
            Callable[[Any], bool],
        ] = {}

        # --------------------------------------------------
        # Runtime observation history.
        # --------------------------------------------------

        self.observation_log: List[
            Dict[str, Any]
        ] = []

        self.proposal_log: List[
            Dict[str, Any]
        ] = []

        # --------------------------------------------------
        # Learning metadata.
        # --------------------------------------------------

        self.learning_metadata = {

            "engine": "OLessons",

            "version": self.VERSION,

            "role": (
                "oracle-learning"
            ),

            "authority": (
                "observation-only"
            ),

            "created": _utc_now(),

            "updated": _utc_now(),
        }

        self.load()

        self._discover_systems()

        logger.info(
            "[OLessons] Learning engine initialized"
        )


    # ======================================================
    # SYSTEM ATTACHMENT
    # ======================================================

    def attach(
        self,
        decoder: Any = None,
        oracle_core: Any = None,
        registry: Any = None,
        dialer: Any = None,
        event_bus: Any = None,
        track_system: Any = None,
        qbit: Any = None,
        qbit_queue: Any = None,
        heartbeat: Any = None,
        compute_brain: Any = None,
        transformer_brain: Any = None,
        quantum_math: Any = None,
    ) -> bool:

        values = {
            "decoder": decoder,
            "oracle_core": oracle_core,
            "registry": registry,
            "dialer": dialer,
            "event_bus": event_bus,
            "track_system": track_system,
            "qbit": qbit,
            "qbit_queue": qbit_queue,
            "heartbeat": heartbeat,
            "compute_brain": compute_brain,
            "transformer_brain": transformer_brain,
            "quantum_math": quantum_math,
        }

        for name, value in values.items():

            if value is not None:
                setattr(
                    self,
                    name,
                    value,
                )

        self._discover_systems()

        logger.info(
            "[OLessons] System dependencies attached"
        )

        return True


    # ======================================================
    # REGISTRY HANDLE DISCOVERY
    # ======================================================

    def _discover_systems(self) -> None:

        self._discover_from_registry()

        core = (
            self.oracle_core
            or self.decoder
        )

        if core is None:
            return

        if self.registry is None:

            self.registry = self._find_attribute(
                core,
                (
                    "registry",
                    "system_registry",
                    "module_registry",
                ),
            )

        if self.dialer is None:

            self.dialer = self._find_attribute(
                core,
                (
                    "qbit_dialer",
                    "dialer",
                    "command_dialer",
                ),
            )

        if self.event_bus is None:

            self.event_bus = self._find_attribute(
                core,
                (
                    "event_bus",
                    "events",
                ),
            )

        if self.track_system is None:

            self.track_system = self._find_attribute(
                core,
                (
                    "track_system",
                    "tracks",
                ),
            )

        if self.qbit is None:

            self.qbit = self._find_attribute(
                core,
                (
                    "qbit",
                    "current_qbit",
                ),
            )

        if self.qbit_queue is None:

            self.qbit_queue = self._find_attribute(
                core,
                (
                    "qbit_queue",
                    "qbit_queue_loop",
                    "queue_loop",
                ),
            )

        if self.heartbeat is None:

            self.heartbeat = self._find_attribute(
                core,
                (
                    "heartbeat_emitter",
                    "heartbeatemitter",
                    "heartbeat",
                ),
            )

        if self.compute_brain is None:

            self.compute_brain = self._find_attribute(
                core,
                (
                    "compute_brain",
                    "computebrain",
                ),
            )

        if self.transformer_brain is None:

            self.transformer_brain = self._find_attribute(
                core,
                (
                    "transformer_brain",
                    "transformerbrain",
                ),
            )

        if self.quantum_math is None:

            self.quantum_math = self._find_attribute(
                core,
                (
                    "quantum_math",
                    "quantum_math_engine",
                    "math_engine",
                    "quantum_engine",
                ),
            )


    def _discover_from_registry(self) -> None:

        registry = self.registry

        if registry is None:
            return

        aliases = {

            "dialer": (
                "qbit_dialer",
                "dialer",
                "command_dialer",
            ),

            "event_bus": (
                "event_bus",
                "events",
            ),

            "track_system": (
                "track_system",
                "tracks",
            ),

            "qbit": (
                "qbit",
                "current_qbit",
            ),

            "qbit_queue": (
                "qbit_queue",
                "qbit_queue_loop",
                "queue_loop",
            ),

            "heartbeat": (
                "heartbeat_emitter",
                "heartbeatemitter",
                "heartbeat",
            ),

            "compute_brain": (
                "compute_brain",
                "computebrain",
            ),

            "transformer_brain": (
                "transformer_brain",
                "transformerbrain",
            ),

            "quantum_math": (
                "quantum_math",
                "quantum_math_engine",
                "math_engine",
                "quantum_engine",
            ),
        }

        for target, names in aliases.items():

            if getattr(
                self,
                target,
                None,
            ) is not None:
                continue

            value = self._registry_lookup(
                registry,
                names,
            )

            if value is not None:

                setattr(
                    self,
                    target,
                    value,
                )

                logger.info(
                    "[OLessons] Registry handle attached | %s | %s",
                    target,
                    type(value).__name__,
                )


    @staticmethod
    def _registry_lookup(
        registry: Any,
        names: Iterable[str],
    ) -> Any:

        # ----------------------------------------------
        # get(...)
        # ----------------------------------------------

        getter = getattr(
            registry,
            "get",
            None,
        )

        if callable(getter):

            for name in names:

                try:

                    value = getter(name)

                    if value is not None:
                        return value

                except Exception:
                    pass

        # ----------------------------------------------
        # resolve(...)
        # ----------------------------------------------

        resolver = getattr(
            registry,
            "resolve",
            None,
        )

        if callable(resolver):

            for name in names:

                try:

                    value = resolver(name)

                    if value is not None:
                        return value

                except Exception:
                    pass

        # ----------------------------------------------
        # lookup(...)
        # ----------------------------------------------

        lookup = getattr(
            registry,
            "lookup",
            None,
        )

        if callable(lookup):

            for name in names:

                try:

                    value = lookup(name)

                    if value is not None:
                        return value

                except Exception:
                    pass

        # ----------------------------------------------
        # Dictionary-like registry.
        # ----------------------------------------------

        for name in names:

            try:

                value = registry[name]

                if value is not None:
                    return value

            except Exception:
                pass

        # ----------------------------------------------
        # Attribute fallback.
        # ----------------------------------------------

        for name in names:

            value = getattr(
                registry,
                name,
                None,
            )

            if value is not None:
                return value

        return None


    @staticmethod
    def _find_attribute(
        obj: Any,
        names: Iterable[str],
    ) -> Any:

        for name in names:

            value = getattr(
                obj,
                name,
                None,
            )

            if value is not None:
                return value

        return None


    # ======================================================
    # SYSTEM SNAPSHOT
    # ======================================================

    def system_snapshot(
        self,
    ) -> Dict[str, Any]:

        return {

            "timestamp": time.time(),

            "oracle":
                self.oracle_core is not None,

            "registry":
                self.registry is not None,

            "dialer":
                self.dialer is not None,

            "event_bus":
                self.event_bus is not None,

            "track_system":
                self.track_system is not None,

            "qbit":
                self.qbit is not None,

            "qbit_queue":
                self.qbit_queue is not None,

            "heartbeat":
                self.heartbeat is not None,

            "compute_brain":
                self.compute_brain is not None,

            "transformer_brain":
                self.transformer_brain is not None,

            "quantum_math":
                self.quantum_math is not None,

            "module_count":
                0,

            "lesson_count":
                len(self.lessons),

            "reference_commands":
                len(REFERENCE_COMMANDS),
        }


    # ======================================================
    # PATHS & PERSISTENCE
    # ======================================================

    def ensure_paths(self) -> None:

        LESSONS_FILE.parent.mkdir(
            parents=True,
            exist_ok=True,
        )


    def load(self) -> bool:

        self.ensure_paths()

        if not LESSONS_FILE.exists():
            return False

        try:

            raw = json.loads(
                LESSONS_FILE.read_text(
                    encoding="utf-8"
                )
            )

            if (
                isinstance(raw, dict)
                and isinstance(
                    raw.get("lessons"),
                    dict,
                )
            ):

                loaded_lessons = raw[
                    "lessons"
                ]

                metadata = raw.get(
                    "metadata"
                )

                if isinstance(
                    metadata,
                    dict,
                ):

                    self.learning_metadata.update(
                        metadata
                    )

            elif isinstance(raw, dict):

                # Legacy format.
                loaded_lessons = raw

            else:

                logger.warning(
                    "[OLessons] Invalid lesson file"
                )

                return False

            for lesson_id, lesson in (
                loaded_lessons.items()
            ):

                if not isinstance(
                    lesson,
                    dict,
                ):
                    continue

                clean = dict(
                    lesson
                )

                clean.setdefault(
                    "id",
                    lesson_id,
                )

                clean.setdefault(
                    "title",
                    str(lesson_id),
                )

                clean.setdefault(
                    "parent",
                    None,
                )

                clean.setdefault(
                    "criteria",
                    None,
                )

                clean.setdefault(
                    "state",
                    (
                        LESSON_LOCKED
                        if clean.get("parent")
                        else LESSON_ACTIVE
                    ),
                )

                clean.setdefault(
                    "completed",
                    None,
                )

                clean.setdefault(
                    "created",
                    _utc_now(),
                )

                clean.setdefault(
                    "updated",
                    _utc_now(),
                )

                clean.setdefault(
                    "completion_count",
                    0,
                )

                clean.setdefault(
                    "evaluation_count",
                    0,
                )

                clean.setdefault(
                    "last_evaluated",
                    None,
                )

                clean.setdefault(
                    "last_result",
                    None,
                )

                clean.setdefault(
                    "observations",
                    [],
                )

                self.lessons[
                    str(lesson_id)
                ] = clean

            logger.info(
                "[OLessons] Lessons loaded | count=%d",
                len(self.lessons),
            )

            return True

        except Exception as exc:

            logger.exception(
                "[OLessons] Lesson load failed: %s",
                exc,
            )

            return False


    def _persistent_snapshot(
        self,
    ) -> Dict[str, Any]:

        lessons = {}

        for lesson_id, lesson in (
            self.lessons.items()
        ):

            clean = {}

            for key, value in (
                lesson.items()
            ):

                if key == "criteria":

                    clean[
                        "criteria"
                    ] = _criteria_descriptor(
                        value
                    )

                else:

                    clean[
                        key
                    ] = _safe_json(
                        value
                    )

            lessons[
                lesson_id
            ] = clean

        return {

            "engine":
                "OLessons",

            "version":
                self.VERSION,

            "metadata":
                _safe_json(
                    self.learning_metadata
                ),

            "lessons":
                lessons,
        }


    def save(self) -> bool:

        try:

            self.ensure_paths()

            text = json.dumps(
                self._persistent_snapshot(),
                indent=2,
                ensure_ascii=False,
                sort_keys=True,
            )

            TEMP_FILE.write_text(
                text,
                encoding="utf-8",
            )

            TEMP_FILE.replace(
                LESSONS_FILE
            )

            return True

        except Exception as exc:

            logger.exception(
                "[OLessons] Persistence failed: %s",
                exc,
            )

            return False


    # ======================================================
    # LESSON DEFINITION
    # ======================================================

    def define(
        self,
        lesson_id: str,
        title: str,
        parent: Optional[str] = None,
        criteria: Any = None,
    ) -> Dict[str, Any]:

        if not lesson_id:
            raise ValueError(
                "define() requires lesson_id"
            )

        if not title:
            raise ValueError(
                "define() requires title"
            )

        if lesson_id in self.lessons:

            if callable(criteria):

                self._criteria_handlers[
                    lesson_id
                ] = criteria

            return self.lessons[
                lesson_id
            ]

        now = _utc_now()

        lesson = {

            "id":
                lesson_id,

            "title":
                title,

            "parent":
                parent,

            "criteria":
                _criteria_descriptor(
                    criteria
                ),

            "state":
                (
                    LESSON_LOCKED
                    if parent
                    else LESSON_ACTIVE
                ),

            "completed":
                None,

            "created":
                now,

            "updated":
                now,

            "completion_count":
                0,

            "evaluation_count":
                0,

            "last_evaluated":
                None,

            "last_result":
                None,

            "observations":
                [],
        }

        self.lessons[
            lesson_id
        ] = lesson

        if callable(criteria):

            self._criteria_handlers[
                lesson_id
            ] = criteria

        self.save()

        logger.info(
            "[OLessons] Lesson defined | id=%s",
            lesson_id,
        )

        return lesson


    # ======================================================
    # CRITERIA REGISTRATION
    # ======================================================

    def register_criteria(
        self,
        lesson_id: str,
        criteria: Callable[[Any], bool],
    ) -> bool:

        if lesson_id not in self.lessons:
            return False

        if not callable(criteria):

            raise ValueError(
                "register_criteria() requires callable"
            )

        self._criteria_handlers[
            lesson_id
        ] = criteria

        return True


    # ======================================================
    # THOUGHT PACKET CLASSIFICATION
    # ======================================================

    def classify_thought(
        self,
        thought_packet: Any,
    ) -> Dict[str, Any]:

        raw = self._object_to_mapping(
            thought_packet
        )

        command = self._extract_command(
            raw
        )

        packet_type = (
            self._extract_value(
                raw,
                (
                    "type",
                    "packet_type",
                    "kind",
                    "classification",
                ),
            )
        )

        if packet_type:
            packet_type = str(
                packet_type
            ).upper()

        if command:

            normalized = str(
                command
            ).upper()

            if normalized in REFERENCE_COMMANDS:

                classification = "command"

            else:

                classification = "command_unknown"

        elif packet_type in (
            "DATA",
            "OBSERVATION",
            "SIGNAL",
            "MEASUREMENT",
        ):

            classification = "data"

        elif packet_type in (
            "RESULT",
            "RESPONSE",
            "EXECUTION_RESULT",
        ):

            classification = "result"

        elif packet_type in (
            "ERROR",
            "FAILURE",
        ):

            classification = "error"

        elif packet_type in (
            "THOUGHT",
            "THOUGHT_PACKET",
            "INTENT",
        ):

            classification = "thought"

        else:

            classification = (
                "thought"
                if thought_packet is not None
                else "unknown"
            )

        return {

            "classification":
                classification,

            "command":
                command,

            "known_command":
                (
                    str(command).upper()
                    if command
                    and str(command).upper()
                    in REFERENCE_COMMANDS
                    else None
                ),

            "packet_type":
                packet_type,

            "raw":
                _safe_json(raw),
        }


    # ======================================================
    # THOUGHT PACKET PROCESSING
    # ======================================================

    def process_thought_packet(
        self,
        thought_packet: Any,
        *,
        qbit_id: Optional[str] = None,
        task_id: Optional[str] = None,
        track_id: Optional[str] = None,
        channel_id: Optional[str] = None,
        metadata_id: Optional[str] = None,
        source: str = "compute_brain",
    ) -> Dict[str, Any]:

        classification = (
            self.classify_thought(
                thought_packet
            )
        )

        lineage = (
            self._extract_lineage(
                thought_packet
            )
        )

        qbit_id = (
            qbit_id
            or lineage.get("qbit_id")
        )

        task_id = (
            task_id
            or lineage.get("task_id")
        )

        track_id = (
            track_id
            or lineage.get("track_id")
        )

        channel_id = (
            channel_id
            or lineage.get("channel_id")
        )

        metadata_id = (
            metadata_id
            or lineage.get("metadata_id")
        )

        observation = {

            "time":
                _utc_now(),

            "source":
                source,

            "classification":
                classification[
                    "classification"
                ],

            "command":
                classification[
                    "command"
                ],

            "known_command":
                classification[
                    "known_command"
                ],

            "qbit_id":
                qbit_id,

            "task_id":
                task_id,

            "track_id":
                track_id,

            "channel_id":
                channel_id,

            "metadata_id":
                metadata_id,

            "thought_packet":
                _safe_json(
                    thought_packet
                ),

            "system":
                self.system_snapshot(),
        }

        self.observation_log.append(
            observation
        )

        if len(
            self.observation_log
        ) > 500:

            del self.observation_log[:-500]

        # ----------------------------------------------
        # Feed the observation into the learning record.
        # ----------------------------------------------

        self._emit_event(
            "oracle_thought_observed",
            classification=classification[
                "classification"
            ],
            qbit_id=qbit_id,
            task_id=task_id,
            track_id=track_id,
        )

        # ----------------------------------------------
        # Command-like thought:
        #
        # Build a proposal context.
        #
        # Still NO execution.
        # ----------------------------------------------

        proposal = None

        if classification[
            "classification"
        ] in (
            "command",
            "command_unknown",
            "thought",
        ):

            proposal = (
                self.build_learning_proposal(
                    thought_packet,
                    classification=classification,
                    qbit_id=qbit_id,
                    task_id=task_id,
                    track_id=track_id,
                    channel_id=channel_id,
                    metadata_id=metadata_id,
                    source=source,
                )
            )

        # ----------------------------------------------
        # Results and data are learning observations.
        # ----------------------------------------------

        elif classification[
            "classification"
        ] in (
            "data",
            "result",
            "error",
        ):

            self._emit_event(
                "oracle_learning_observation",
                classification=classification[
                    "classification"
                ],
                qbit_id=qbit_id,
                task_id=task_id,
                track_id=track_id,
            )

        return {

            "accepted":
                True,

            "classification":
                classification,

            "lineage":
                {
                    "qbit_id": qbit_id,
                    "task_id": task_id,
                    "track_id": track_id,
                    "channel_id": channel_id,
                    "metadata_id": metadata_id,
                },

            "proposal":
                proposal,
        }


    # ======================================================
    # LINEAGE EXTRACTION
    # ======================================================

    def _extract_lineage(
        self,
        packet: Any,
    ) -> Dict[str, Any]:

        raw = self._object_to_mapping(
            packet
        )

        metadata = raw.get(
            "metadata"
        )

        if not isinstance(
            metadata,
            dict,
        ):

            metadata = {}

        lineage = {}

        for key in (
            "qbit_id",
            "task_id",
            "track_id",
            "channel_id",
            "metadata_id",
        ):

            value = (
                raw.get(key)
                or metadata.get(key)
            )

            if value is not None:

                lineage[key] = str(
                    value
                )

        return lineage


    # ======================================================
    # LEARNING / PROPOSAL BRIDGE
    # ======================================================

    def build_learning_proposal(
        self,
        thought_packet: Any,
        *,
        classification: Optional[
            Dict[str, Any]
        ] = None,
        qbit_id: Optional[str] = None,
        task_id: Optional[str] = None,
        track_id: Optional[str] = None,
        channel_id: Optional[str] = None,
        metadata_id: Optional[str] = None,
        source: str = "oracle_learning",
    ) -> Dict[str, Any]:

        if classification is None:

            classification = (
                self.classify_thought(
                    thought_packet
                )
            )

        proposal = {

            "type":
                "ORACLE_LEARNING_PROPOSAL",

            "source":
                source,

            "timestamp":
                time.time(),

            "classification":
                classification.get(
                    "classification"
                ),

            "command":
                classification.get(
                    "command"
                ),

            "known_command":
                classification.get(
                    "known_command"
                ),

            "thought":
                _safe_json(
                    thought_packet
                ),

            "lineage":
                {
                    "qbit_id": qbit_id,
                    "task_id": task_id,
                    "track_id": track_id,
                    "channel_id": channel_id,
                    "metadata_id": metadata_id,
                },

            "system":
                self.collect_system_data(),

            "math":
                self.build_quantum_context(),
        }

        self.proposal_log.append(
            proposal
        )

        if len(
            self.proposal_log
        ) > 500:

            del self.proposal_log[:-500]

        self._emit_event(
            "oracle_learning_proposal",
            proposal=proposal,
        )

        # --------------------------------------------------
        # Send the proposal to TransformerBrain when an
        # existing proposal method is available.
        # --------------------------------------------------

        transformer = (
            self.transformer_brain
        )

        if transformer is not None:

            for method_name in (
                "propose",
                "process_proposal",
                "transform",
                "transform_thought",
                "process_thought",
            ):

                method = getattr(
                    transformer,
                    method_name,
                    None,
                )

                if not callable(method):
                    continue

                try:

                    result = method(
                        proposal
                    )

                    proposal[
                        "transformer_result"
                    ] = _safe_json(
                        result
                    )

                    break

                except TypeError:

                    try:

                        result = method(
                            thought_packet
                        )

                        proposal[
                            "transformer_result"
                        ] = _safe_json(
                            result
                        )

                        break

                    except Exception:
                        continue

                except Exception as exc:

                    logger.debug(
                        "[OLessons] Transformer proposal deferred: %s",
                        exc,
                    )

                    break

        # --------------------------------------------------
        # QbitDialer receives a PROPOSAL only.
        #
        # submit_command() is intentionally NOT called here.
        # --------------------------------------------------

        dialer = self.dialer

        if dialer is not None:

            proposer = getattr(
                dialer,
                "propose",
                None,
            )

            if callable(proposer):

                try:

                    proposal[
                        "dialer_proposal"
                    ] = _safe_json(
                        proposer(
                            proposal
                        )
                    )

                except Exception as exc:

                    logger.debug(
                        "[OLessons] Dialer proposal deferred: %s",
                        exc,
                    )

        return proposal


    # ======================================================
    # QUANTUM MATH CONTEXT
    # ======================================================

    def build_quantum_context(
        self,
    ) -> Dict[str, Any]:


        context = {

            "$oracle":
                self.oracle_core,

            "$registry":
                self.registry,

            "$dialer":
                self.dialer,

            "$event_bus":
                self.event_bus,

            "$track_system":
                self.track_system,

            "$qbit":
                self.qbit,

            "$qbit_queue":
                self.qbit_queue,

            "$heartbeat":
                self.heartbeat,

            "$compute_brain":
                self.compute_brain,

            "$transformer_brain":
                self.transformer_brain,

            "oracle":
                self._safe_component_state(
                    self.oracle_core
                ),

            "system":
                self.system_snapshot(),

            "reference_commands":
                list(
                    REFERENCE_COMMANDS
                ),
        }

        return context


    def send_to_quantum_math(
        self,
        payload: Any,
    ) -> Any:


        engine = (
            self.quantum_math
        )

        if engine is None:
            return None

        context = (
            self.build_quantum_context()
        )

        context[
            "payload"
        ] = _safe_json(
            payload
        )

        # --------------------------------------------------
        # Prefer explicit context methods.
        # --------------------------------------------------

        for method_name in (
            "evaluate",
            "compute",
            "process",
            "calculate",
            "transform",
        ):

            method = getattr(
                engine,
                method_name,
                None,
            )

            if not callable(method):
                continue

            try:

                return method(
                    payload,
                    context=context,
                )

            except TypeError:

                try:

                    return method(
                        context
                    )

                except Exception:
                    continue

            except Exception as exc:

                logger.debug(
                    "[OLessons] Quantum math deferred: %s",
                    exc,
                )

                return None

        # --------------------------------------------------
        # Optional variable/context registration.
        # --------------------------------------------------

        for method_name in (
            "set_variable",
            "set_context",
            "register_context",
            "update_context",
        ):

            method = getattr(
                engine,
                method_name,
                None,
            )

            if not callable(method):
                continue

            try:

                if method_name == "set_variable":

                    method(
                        "$oracle",
                        self.oracle_core,
                    )

                else:

                    method(
                        context
                    )

                return context

            except Exception:
                continue

        return context


    # ======================================================
    # SYSTEM DATA COLLECTION
    # ======================================================

    def collect_system_data(
        self,
    ) -> Dict[str, Any]:

        components = {

            "registry":
                self.registry,

            "dialer":
                self.dialer,

            "event_bus":
                self.event_bus,

            "track_system":
                self.track_system,

            "qbit":
                self.qbit,

            "qbit_queue":
                self.qbit_queue,

            "heartbeat":
                self.heartbeat,

            "compute_brain":
                self.compute_brain,

            "transformer_brain":
                self.transformer_brain,

            "quantum_math":
                self.quantum_math,
        }

        data = {

            "snapshot":
                self.system_snapshot(),

            "components":
                {},
        }

        for name, component in (
            components.items()
        ):

            if component is None:
                continue

            component_data = {

                "type":
                    type(component).__name__,
            }

            for attribute in (
                "status",
                "state",
                "active",
                "running",
                "online",
                "current_track",
                "track_id",
                "qbit_id",
                "task_id",
                "channel_id",
            ):

                try:

                    value = getattr(
                        component,
                        attribute,
                        None,
                    )

                    if isinstance(
                        value,
                        (
                            str,
                            int,
                            float,
                            bool,
                        ),
                    ):

                        component_data[
                            attribute
                        ] = value

                except Exception:
                    continue

            data[
                "components"
            ][name] = component_data

        return data


    # ======================================================
    # SAFE COMPONENT STATE
    # ======================================================

    @staticmethod
    def _safe_component_state(
        component: Any,
    ) -> Any:

        if component is None:
            return None

        state = {}

        for attribute in (
            "status",
            "state",
            "active",
            "running",
            "online",
            "version",
            "name",
        ):

            try:

                value = getattr(
                    component,
                    attribute,
                    None,
                )

                if isinstance(
                    value,
                    (
                        str,
                        int,
                        float,
                        bool,
                    ),
                ):

                    state[
                        attribute
                    ] = value

            except Exception:
                continue

        return state


    # ======================================================
    # OBJECT NORMALIZATION
    # ======================================================

    @staticmethod
    def _object_to_mapping(
        obj: Any,
    ) -> Dict[str, Any]:

        if isinstance(
            obj,
            dict,
        ):

            return dict(obj)

        result = {}

        if obj is None:
            return result

        try:

            if hasattr(
                obj,
                "__dict__",
            ):

                result.update(
                    vars(obj)
                )

        except Exception:
            pass

        return result


    @staticmethod
    def _extract_value(
        data: Dict[str, Any],
        names: Iterable[str],
    ) -> Any:

        for name in names:

            value = data.get(
                name
            )

            if value is not None:
                return value

        return None


    @classmethod
    def _extract_command(
        cls,
        data: Dict[str, Any],
    ) -> Optional[str]:

        direct = cls._extract_value(
            data,
            (
                "command",
                "action",
                "intent",
                "command_name",
                "requested_command",
            ),
        )

        if direct is not None:

            if isinstance(
                direct,
                str,
            ):

                return direct.upper()

            return str(
                direct
            ).upper()

        payload = data.get(
            "payload"
        )

        if isinstance(
            payload,
            dict,
        ):

            nested = cls._extract_value(
                payload,
                (
                    "command",
                    "action",
                    "intent",
                    "command_name",
                ),
            )

            if nested is not None:

                return str(
                    nested
                ).upper()

        return None


    # ======================================================
    # EVENT BRIDGE
    # ======================================================

    def _emit_event(
        self,
        event_type: str,
        **payload: Any,
    ) -> None:

        bus = self.event_bus

        if bus is not None:

            emitter = getattr(
                bus,
                "emit",
                None,
            )

            if callable(emitter):

                try:

                    emitter(
                        event_type,
                        **payload,
                    )

                    return

                except TypeError:

                    try:

                        emitter(
                            {
                                "type":
                                    event_type,
                                "source":
                                    "oracle_lessons",
                                "timestamp":
                                    time.time(),
                                "payload":
                                    payload,
                            }
                        )

                        return

                    except Exception:
                        pass

                except Exception:
                    pass

        oracle = (
            self.oracle_core
        )

        emitter = getattr(
            oracle,
            "emit",
            None,
        )

        if callable(emitter):

            try:

                emitter(
                    event_type,
                    **payload,
                )

            except Exception:
                pass


    # ======================================================
    # FSM EVALUATION
    # ======================================================

    def evaluate(
        self,
        decoder: Any = None,
    ) -> Dict[str, Any]:

        evaluator = (
            self.decoder
            if decoder is None
            else decoder
        )

        evaluated = []
        completed = []
        failed = []

        for lesson_id in list(
            self.lessons.keys()
        ):

            lesson = self.lessons.get(
                lesson_id
            )

            if not lesson:
                continue

            if lesson.get(
                "state"
            ) != LESSON_ACTIVE:

                continue

            lesson[
                "evaluation_count"
            ] = int(
                lesson.get(
                    "evaluation_count",
                    0,
                )
            ) + 1

            lesson[
                "last_evaluated"
            ] = _utc_now()

            handler = (
                self._criteria_handlers.get(
                    lesson_id
                )
            )

            if handler is None:

                lesson[
                    "last_result"
                ] = "NO_RUNTIME_CRITERIA"

                evaluated.append(
                    {
                        "lesson_id":
                            lesson_id,
                        "result":
                            "NO_RUNTIME_CRITERIA",
                    }
                )

                continue

            try:

                result = bool(
                    handler(
                        evaluator
                    )
                )

                lesson[
                    "last_result"
                ] = result

                lesson[
                    "updated"
                ] = _utc_now()

                evaluated.append(
                    {
                        "lesson_id":
                            lesson_id,
                        "result":
                            result,
                    }
                )

                if result:

                    self.complete(
                        lesson_id
                    )

                    completed.append(
                        lesson_id
                    )

            except Exception as exc:

                lesson[
                    "last_result"
                ] = "ERROR"

                lesson[
                    "updated"
                ] = _utc_now()

                failed.append(
                    {
                        "lesson_id":
                            lesson_id,
                        "error":
                            (
                                f"{type(exc).__name__}: "
                                f"{exc}"
                            ),
                    }
                )

                logger.exception(
                    "[OLessons] Lesson evaluation failed | id=%s",
                    lesson_id,
                )

        self.learning_metadata[
            "updated"
        ] = _utc_now()

        self.save()

        return {

            "time":
                _utc_now(),

            "evaluated":
                evaluated,

            "completed":
                completed,

            "failed":
                failed,

            "total_lessons":
                len(self.lessons),
        }


    # ======================================================
    # LESSON COMPLETION
    # ======================================================

    def complete(
        self,
        lesson_id: str,
    ) -> bool:

        lesson = self.lessons.get(
            lesson_id
        )

        if lesson is None:
            return False

        if lesson.get(
            "state"
        ) == LESSON_COMPLETED:

            return True

        now = _utc_now()

        lesson[
            "state"
        ] = LESSON_COMPLETED

        lesson[
            "completed"
        ] = now

        lesson[
            "completion_count"
        ] = int(
            lesson.get(
                "completion_count",
                0,
            )
        ) + 1

        lesson[
            "updated"
        ] = now

        unlocked = []

        for child in (
            self.lessons.values()
        ):

            if (
                child.get("parent")
                == lesson_id
                and child.get("state")
                == LESSON_LOCKED
            ):

                child[
                    "state"
                ] = LESSON_ACTIVE

                child[
                    "updated"
                ] = now

                unlocked.append(
                    child.get("id")
                )

        self.learning_metadata[
            "updated"
        ] = now

        self.save()

        self._emit_event(
            "oracle_lesson_completed",
            lesson_id=lesson_id,
            unlocked=unlocked,
        )

        return True


    # ======================================================
    # LESSON STATE CONTROL
    # ======================================================

    def pause(
        self,
        lesson_id: str,
        reason: Optional[str] = None,
    ) -> bool:

        lesson = self.lessons.get(
            lesson_id
        )

        if lesson is None:
            return False

        if lesson.get(
            "state"
        ) != LESSON_ACTIVE:

            return False

        lesson[
            "state"
        ] = LESSON_PAUSED

        lesson[
            "pause_reason"
        ] = reason

        lesson[
            "updated"
        ] = _utc_now()

        self.save()

        return True


    def activate(
        self,
        lesson_id: str,
    ) -> bool:

        lesson = self.lessons.get(
            lesson_id
        )

        if lesson is None:
            return False

        if lesson.get(
            "state"
        ) != LESSON_PAUSED:

            return False

        lesson[
            "state"
        ] = LESSON_ACTIVE

        lesson[
            "pause_reason"
        ] = None

        lesson[
            "updated"
        ] = _utc_now()

        self.save()

        return True


    # ======================================================
    # OBSERVATION RECORD
    # ======================================================

    def record_observation(
        self,
        lesson_id: str,
        observation: Any,
        *,
        qbit_id: Optional[str] = None,
        task_id: Optional[str] = None,
        track_id: Optional[str] = None,
        channel_id: Optional[str] = None,
        metadata_id: Optional[str] = None,
        source: str = "oracle",
    ) -> bool:

        lesson = self.lessons.get(
            lesson_id
        )

        if lesson is None:
            return False

        record = {

            "time":
                _utc_now(),

            "source":
                source,

            "qbit_id":
                qbit_id,

            "task_id":
                task_id,

            "track_id":
                track_id,

            "channel_id":
                channel_id,

            "metadata_id":
                metadata_id,

            "observation":
                _safe_json(
                    observation
                ),
        }

        observations = (
            lesson.setdefault(
                "observations",
                [],
            )
        )

        observations.append(
            record
        )

        if len(
            observations
        ) > 100:

            del observations[:-100]

        lesson[
            "updated"
        ] = _utc_now()

        self.learning_metadata[
            "updated"
        ] = _utc_now()

        self.save()

        return True


    # ======================================================
    # LOOKUP
    # ======================================================

    def get(
        self,
        lesson_id: str,
    ) -> Optional[
        Dict[str, Any]
    ]:

        return self.lessons.get(
            lesson_id
        )


    def get_active(
        self,
    ) -> Dict[
        str,
        Dict[str, Any],
    ]:

        return {
            lesson_id: lesson
            for lesson_id, lesson
            in self.lessons.items()
            if lesson.get(
                "state"
            ) == LESSON_ACTIVE
        }


    def get_completed(
        self,
    ) -> Dict[
        str,
        Dict[str, Any],
    ]:

        return {
            lesson_id: lesson
            for lesson_id, lesson
            in self.lessons.items()
            if lesson.get(
                "state"
            ) == LESSON_COMPLETED
        }


    # ======================================================
    # STATUS
    # ======================================================

    def get_status(
        self,
    ) -> Dict[str, Any]:

        counts = {

            LESSON_LOCKED:
                0,

            LESSON_ACTIVE:
                0,

            LESSON_COMPLETED:
                0,

            LESSON_FAILED:
                0,

            LESSON_PAUSED:
                0,
        }

        for lesson in (
            self.lessons.values()
        ):

            state = lesson.get(
                "state",
                LESSON_LOCKED,
            )

            counts[
                state
            ] = counts.get(
                state,
                0,
            ) + 1

        return {

            "engine":
                "OLessons",

            "version":
                self.VERSION,

            "role":
                "oracle-learning",

            "authority":
                "observation-only",

            "lesson_count":
                len(self.lessons),

            "states":
                counts,

            "runtime_criteria_handlers":
                len(
                    self._criteria_handlers
                ),

            "observations":
                len(
                    self.observation_log
                ),

            "proposals":
                len(
                    self.proposal_log
                ),

            "system":
                self.system_snapshot(),

            "updated":
                self.learning_metadata.get(
                    "updated"
                ),
        }


# ==========================================================
# PUBLIC EXPORTS
# ==========================================================

__all__ = [
    "OLessons",
    "LESSON_LOCKED",
    "LESSON_ACTIVE",
    "LESSON_COMPLETED",
    "LESSON_FAILED",
    "LESSON_PAUSED",
    "LESSONS_FILE",
    "REFERENCE_COMMANDS",
]
