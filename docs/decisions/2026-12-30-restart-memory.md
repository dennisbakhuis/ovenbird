# The restart memory: unchanged pump values bridge the wait for HeishaMon's dump

Date: 2026-12-30. Source: [design.md](../design.md#security-reliability-ha-presence),
[control-interface.md](../control-interface.md#inputs). Nothing is superseded.

## Decision

1. **The problem.** After a service restart the broker replays HeishaMon's retained
   `main/*` topics. A retained delivery confirms nothing (its age is unknown), and HeishaMon
   publishes on change and in a full dump every 300 s, so the unchanged values
   (`Heating_Mode`, `Operating_Mode_State`, `Outside_Temp`, `Defrosting_State`,
   `ThreeWay_Valve_State`, ...) stayed stale until the next dump. The controller refused with
   `mode_unknown` (no intents, integrator frozen) for up to 5 min after every restart.
2. **The memory.** At start the service reads the latest journalled decision. Each fresh
   `main/*` input it used gives a value and the time HeishaMon last confirmed it
   (`T` = decision time - recorded age). Nothing new is persisted.
3. **The rule.** A replayed value counts as confirmed at `T`, its real age `now - T`, only
   when all of these hold:
   - it equals the remembered value, and since the start the signal had only the replay
     (no live delivery, no invalid payload);
   - `now - T` is at most 660 s, twice the 330 s freshness limit (a restart misses at most
     one dump);
   - HeishaMon is alive, its last `LWT` is not `Offline`, and its uptime is at least
     `now - T` (no reboot since);
   - HeishaMon has not dropped out since the service first saw it alive (a reconnect does
     not republish, only the first connect after a boot does).
   A replay that differs is a newer value and waits for HeishaMon. A live delivery takes
   over at once, whatever it brings (a mode command, another writer's included, shows at
   HeishaMon's next 5 s query). A signal leaves the memory once it is live, invalid,
   contradicted or too old; without signals the memory ends.
4. **Controller only, no writes.** Restored values reach the controller's gates and terms:
   it decides on them and the decision is recorded. The arbiter compares the intents with
   the live values, and while any input is restored every `send` becomes a `skip` with the
   reason "inputs from before the restart". Nothing is written until HeishaMon has
   confirmed the inputs live (its next full dump, or a live delivery of each restored
   value), so a live `Z1_Water_Target_Temp` alone does not let a setpoint through while the
   mode, defrost or outside temperature are still restored.
5. **Explained.** The note names the values and the oldest age, for example
   "Heating_Mode and Operating_Mode_State from before the restart (up to 6 min old; the
   broker's retained values, unchanged since, HeishaMon not rebooted)." The inputs keep
   their real age.

## Why

- No new command type. HeishaMon has no MQTT command that asks for a dump, and a reboot to
  force one would be a write that ovenbird does not make.
- The same trust the running service already has. While running it uses a value for 330 s
  after its last delivery; a value that has not changed on the broker since the previous
  run saw it is the same value, only seen through a restart. The bound, the uptime and the
  dropout checks cover what a restart cannot see.

## Consequences

- After a short restart the mode gates pass on the first tick with a live heartbeat. Values
  that changed while the service was down (often `Main_Outlet_Temp`, `Compressor_Freq`)
  still wait for HeishaMon, so a tick can hold with `inputs_missing` instead of refusing.
- A restart longer than about 6 min, a HeishaMon reboot or dropout, or a missing journal
  behave as before: the controller waits for HeishaMon's next dump.
- The first writes after a restart still wait for HeishaMon's dump, as before: the memory
  gives the controller its gates and a recorded decision sooner, not an earlier command.
- Known limit: the dropout check only covers what the new run sees. A HeishaMon dropout and
  reconnect, or a broker restarted from older persistence, between the previous run's last
  decision and the new start leaves no trace in the uptime or the `LWT`, so a value that
  changed then can be bridged with the old one until HeishaMon's next dump. Because nothing
  is written while a value is restored, this can only colour the recorded decision, never a
  command.
- `control_restart_memory_enabled` (on, advanced) switches the memory off without a
  rollback: off, the service builds no memory at its start and drops one that is still
  bridging when the setting is applied.
- The golden streams of the scenarios with a restart change (expected): the ticks after the
  restart no longer refuse with `mode_unknown`.
