# AFM / QOS -> SEED Reconstruction Plan

## Source terminology
- AFM = Aromatic Framework Modules.
- QOS = Quantum Operating System.
- Treat source code and module behavior as the authority for vocabulary.
- Do not infer meanings from modern naming conventions.

## Evidence checkpoint
- QOS contains dedicated AFM, QBit_Module, QCOMM_HUB, oracle, core_ai,
  runtime, watchdog, DEVICE_ID_MANAGER, NAV/Q_NAV, Quantum_Linux, HUD,
  scripts, control, network, and deployment areas.
- QOS has 21 architectural PowerShell scripts plus bundled/vendor scripts.
- Bundled .venv/vendor/externals PowerShell files are not architecture modules.
- The meaningful QOS .ps1 family is the operational shell around the Python
  framework, not the whole framework itself.

## Discovered boot chain
1. C:\\AFM\\QOS\\init_qos.bat / smart_qos_init.bat is the clearest QOS loader.
2. It calls :RunModule for syscheck, netwatch, qheartbeat, diskwatch,
   scan_qos, bridge console, and bridge core.
3. It then invokes QOS init_qos.py (currently absent from the inspected root).
4. It invokes support modules: autoheal.py, autorun_watch.ps1,
   guardian_check.ps1.
5. It launches QBit_Module\\resonance_dialer.py.
6. The older C:\\AFM\\init_qos.bat launches MotherSystem, Oracle GUI/signal,
   voice, quantum rewrite, and Q-Bridge components.
7. MotherSystem dynamically imports module .py files and executes run() hooks.
8. CentralController adds another dynamic layer: cognitive-tag discovery,
   dynamic import, initialize/start/stop lifecycle.
9. afm_oracle_qbridge_updated.py has an explicit Oracle/QBridge module list,
   imports modules, executes run(), probes missing modules, and can autogrow.
10. These are overlapping loaders; SEED must consolidate them into one
    authoritative runtime rather than reproduce multiple boot authorities.

## PowerShell behavior recovered
- qheartbeat.ps1: writes a heartbeat record; maps to SEED heartbeat/telemetry.
- syscheck.ps1: host/OS/uptime/process inspection; maps to system telemetry.
- netwatch.ps1: interface/gateway/Internet health; maps to system/network telemetry.
- diskwatch.ps1: disk check/logging; maps to resource telemetry.
- uplink.ps1: Oracle/system network reachability check; maps to Oracle uplink status.
- bridge_core.ps1: Q-Bridge execution wrapper; maps to an adapter boundary.
- qbridge_console.ps1: human Q-command input into bridge config; command authority
  must now terminate at QbitDialer, not the legacy bridge.
- Sentinel-1/2 + sentinel_deploy: startup/recovery supervision. Preserve the
  recovery concept, not the old independent restart authority.
- Deploy-azure-bm.ps1: Azure deployment/self-healing infrastructure; preserve
  staged update/recovery concepts, not autonomous cloud restart behavior.
- scan_qos.ps1: architecture/file inventory utility; use for archaeology only.

## Current SEED convergence
Current SEED already contains the newer half of the architecture:
Identity -> Track -> Registry <-> Nodes -> Qbit -> Cognition -> Security
-> QbitDialer -> QueueLoop -> Result -> Memory/Telemetry -> HUD.

Current authority boundaries:
- main3.py = authoritative runtime entrypoint.
- InitEvent = identity/genesis binding, not a second runtime.
- ModuleRegistry / Nodes = discovery/state, not execution authority.
- Qbit = lineage/data, not command.
- QbitQueueLoop = authoritative Qbit transport/execution loop.
- QbitDialer = sole command admission/processing authority.
- ActionEngine = proposal-only.
- HUD = observer/input bridge, not runtime authority.
- Database mirror = telemetry, not boot dependency.
- Recovery = checkpoint/restore/defer/restart/resume; no kill switch.

## Promotion rule
KEEP = directly compatible and useful.
ADAPTER = useful legacy capability translated to SEED boundaries.
BLUEPRINT = architectural idea useful for future implementation.
ARCHIVE = provenance only; never execute from legacy tree.
## Immediate promotions
1. Preserve the complete AFM/QOS source snapshot under seed/legacy/afm_v3.
2. Add a QOS health/lineage adapter under seed/core/qos that reads the old
   configs and can emit normalized telemetry without executing legacy loaders.
3. Bind that adapter to InitEvent/Core only as an observer/provider.
4. Map QOS QBit_Module and QCOMM_HUB into the existing Qbit/QueueLoop/Dialer
   architecture instead of creating a second transport.
5. Map Oracle/QBridge into Oracle -> proposal -> QbitDialer.
6. Map Sentinel/recovery into the existing health-gated recovery system.
7. Map identity/device files into SEED Identity + device registry/Supabase.
8. Map memory/growth/learning modules into the existing governed growth tree.
9. Keep Azure/SDK artifacts separate until actual dependency use is proven.
10. Do not copy credentials, encrypted secrets, vendor environments, or stale
    generated SDK examples into active SEED runtime.

## Next archaeology pass
- Read the remaining QOS Python/config source by subsystem.
- Trace QBit_Module, QCOMM_HUB, oracle, runtime, watchdog, and identity files.
- Correlate timestamps and registries with the current SEED files.
- Produce a recovered/missing/evolved matrix before additional promotion.
## Safety / resource rules
- Never launch the old multi-loader stack alongside main3.py.
- Never activate Sentinel deployment/restart tasks as part of SEED boot.
- Never allow legacy modules to bypass QbitDialer.
- Never make QOS legacy code a second EventBus, queue, Dialer, or runtime.
- Preserve single-runtime and resource-pressure gates.
- Test adapters with bounded import/compile/runtime checks before main3.py.

## Current conclusion
The old build was a working architectural prototype around an operational
QOS shell and an AFM modular intelligence framework. Its important ideas did
not disappear: heartbeat, system awareness, Oracle/QBridge, Qbit/QCOMM,
dynamic modules, memory, growth, recovery, identity, HUD, and deployment
were already being assembled. SEED is the consolidation and governance layer.
The task is recovery and reconciliation, not replacement.

## 2026-09-20 execution checkpoint
- QOS boot loader confirmed: smart_qos_init.bat / init_qos.bat.
- Loader calls the QOS .ps1 health/bridge series, then QOS Python init,
  support recovery, and QBit resonance dialer.
- Legacy AFM init_qos.bat also launches MotherSystem/Oracle GUI/voice/QBridge.
- MotherSystem and QCore prove the old dynamic module-dispatch model.
- QBridge updated proves an explicit Oracle module graph plus probe/autogrow.
- 47 QOS .ps1 files were found initially; 21 are architecture/support scripts,
  while bundled virtual-environment/vendor scripts are excluded from promotion.
- The complete meaningful QOS tree has now been copied into
  seed/legacy/afm_v3/QOS for provenance; source C:\AFM\QOS remains untouched.
- Added seed/core/qos/qos_heritage_adapter.py as the active SEED translation
  boundary. It reads QOS.config, qbit_map, QCOMM_CONFIG, script registry,
  QBit init, and boot metadata without executing legacy loaders.
- InitEvent 7.0.2 now attaches the QOS heritage adapter to the authoritative
  runtime/Core references. It does not create a second runtime or Dialer.
- py_compile and adapter snapshot validation passed.

## Promotion status
QOS health -> SEED telemetry: ADAPTERED.
QOS QBit/QCOMM -> SEED Qbit/QueueLoop/Dialer: RECONCILIATION NEXT.
QOS Oracle/QBridge -> SEED Oracle/Cognition/Dialer: PARTLY ADAPTERED.
QOS Sentinel -> SEED health-gated recovery: BLUEPRINT/ADAPTER.
AFM dynamic module execution -> SEED registry + governed promotion: REBUILD,
not direct execution.
## 2026-09-20 — AFM Bootstrap Recovery Checkpoint

- Located the actual AFM bootstrap at C:\\AFM\\afm_bootstrap.py.
- Confirmed the live error: Python SyntaxError caused by the raw ORACLE instruction line embedded as executable source.
- Preserved the pre-rebuild source under seed\\legacy\\afm_v3\\afm_bootstrap.py.pre_seed_rebuild_20260920.py.
- Rebuilt the active bootstrap as version 2.0.0: validation/discovery + SEED handoff; removed dependency installation, autorun registration, placeholder creation, and blind G: replication from the live bootstrap path.
- Verified C:\\AFM\\afm_bootstrap.py with py_compile and executed its bounded validation successfully.
- Added seed\\core\\afm\\afm_bootstrap_adapter.py so SeedInitEvent can observe bootstrap health/provenance without launching legacy AFM/QOS.
- SeedInitEvent now records afm_bootstrap_report and propagates it to SeedCore.
- Legacy afm_bootstrap_autorun.py, afm_bootstrap_hook.py, and afm_bootstrap_oracle.py remain historical/generated modules; they were not promoted because their bodies are auto-generated stubs rather than the real bootstrap implementation.
- Current authority remains: main3.py -> SEED runtime; AFM bootstrap -> discovery/lineage adapter; QbitDialer -> command admission.

## 2026-09-20 — QBit/QCOMM/Guardian Reconciliation Checkpoint

- QOS QBit_Module/init.qbit is a declarative legacy launcher, but its referenced
  QBit_Module/resonance_dialer.py is missing from QOS. The actual implementation
  is C:\\AFM\\modules\\resonance_dialer.py.
- The legacy resonance dialer opens PyAudio hardware, starts its own thread, and
  constructs AFMBrainL5/MosquitoServer; it is therefore BLUEPRINT/ARCHIVE for
  SEED rather than a second live Dialer.
- QOS configs do contain recoverable QBit/QCOMM state: qbit_map.json reports
  CONNECTED_MODULES guardian_clarke/guardian_nova; QCOMM_CONFIG.json reports
  router_enabled=true, heartbeat_interval=30, ports 8000/8001/8002, max_threads=5.
- QOSHeritageAdapter now exposes seed_qbit_context() so these values can enter
  SEED as data/telemetry without importing or executing the legacy transport.
- QOSHeritageAdapter inventory now records expected vs actual resonance dialer
  paths and the legacy guardian_check.ps1 path, making path drift explicit.
- AFMV3Bridge is now version 3.1.0 and indexes bootstrap, QBit map, QCOMM config,
  resonance dialer, updated Oracle/QBridge, and guardian recovery lineage.
- SeedInitEvent now records the AFM bootstrap report, QOS normalized QBit context,
  publishes QOS heritage telemetry, and registers recovered AFM lineage with the
  existing ModuleRegistry when available. It still creates no runtime authority.

### Current promotion matrix
- AFM bootstrap -> SEED discovery: ADAPTERED.
- QOS health -> SEED telemetry: ADAPTERED.
- QBit/QCOMM config -> SEED Qbit/Track telemetry: ADAPTERED.
- Legacy resonance dialer -> current Qbit/Cognition: BLUEPRINT; do not launch as
  a second Dialer.
- Oracle/QBridge module graph -> Registry/Cognition: BLUEPRINT + adapter lineage.
- Guardian/Sentinel -> health-gated recovery: BLUEPRINT/ADAPTER.
- AFM autonomous source mutation, remote execution, package installation,
  blind backup replication: ARCHIVE; current SEED authority replaces those paths.
