"""Assemble and supervise the service.

The configuration store is opened first (:class:`~ovenbird.configstore.ConfigManager`):
everything is built from the effective settings (installation plus stored version).
One top-level :class:`asyncio.TaskGroup` runs every component under
:func:`supervise`, which restarts a failed component with backoff, and the HTTP
server. The components are the MQTT ingest, the history writer, the HA input (idle
until a URL and a token are configured; it follows every configuration change), the
control loop, the weather component (idle unless the forecast is opted
in), the notifier and dead-man ping when configured (the notifier is started later when
a channel is set in the app: :meth:`Service.start_component`) and, only when the publish guard
permits it, the command worker (the single publishing connection). Stopping (SIGTERM)
shuts HTTP down gracefully, cancels the components, flushes history and releases the data directory
lock.
"""

from __future__ import annotations

import asyncio
import contextlib
import functools
import logging
import socket
import time
from collections.abc import Awaitable, Callable, Iterator
from dataclasses import dataclass, field
from typing import Final

import uvicorn

from ovenbird.api.app import create_app
from ovenbird.api.ws import SNAPSHOT_INTERVAL_S, Broadcaster
from ovenbird.backoff import Backoff
from ovenbird.clock import Clock, Sleep, build_clock, sleeper, system_clock
from ovenbird.config import Settings
from ovenbird.configstore import ConfigManager
from ovenbird.control import (
    AdapterConfig,
    AlarmBoard,
    AlarmCode,
    CommandAdapter,
    CommandJournal,
    CommandLink,
    CommandWorker,
    ControlLoop,
    PublishGuard,
    controller_config,
)
from ovenbird.control.adapter import CommandSender
from ovenbird.control.dayshiftrun import DayShiftRunner
from ovenbird.control.envelope import EnvelopeWatch
from ovenbird.control.forecastread import ForecastFeed
from ovenbird.control.guard import ModeHold
from ovenbird.control.loop import alarm_row
from ovenbird.control.monitors import SafetyMonitor, monitor_config
from ovenbird.control.persist import load_state, restart_memory, restore_adapter
from ovenbird.control.roomtarget import TargetLimits, load_away, load_boost
from ovenbird.control.starts import start_counter
from ovenbird.grid.day import GridConfig
from ovenbird.ha import REFRESH_INTERVAL_S, Connector, HaInput
from ovenbird.history import HistoryWriter
from ovenbird.history.archive import AlarmHook, ConfigSource, MonthArchiver, clean_build_folders
from ovenbird.history.days import DailyBook
from ovenbird.history.journal import latest_decision
from ovenbird.hotwater import dhw_installed
from ovenbird.housecurve.service import HouseCurve
from ovenbird.instance import Endpoint, InstanceLock, probe_host
from ovenbird.mqtt import MqttIngest, SubscribeOnlyClient
from ovenbird.mqttsetup import MqttSetup
from ovenbird.notify.notifier import Notifier
from ovenbird.notify.transport import Transport
from ovenbird.pump.settings import PumpSettings
from ovenbird.runtime import Runtime
from ovenbird.signals import signal_candidates
from ovenbird.stove.request import load_request
from ovenbird.system.about import record_start
from ovenbird.system.boardalarms import board_alarm_hook, watch_board_alarms
from ovenbird.system.facts import Facts
from ovenbird.trial.release import ReleaseManager
from ovenbird.trial.supervision import Supervision
from ovenbird.weather import WeatherProvider, WeatherService, build_provider
from ovenbird.weather.service import build_archive
from ovenbird_core import StateStore
from ovenbird_core.control import Mode, OvenbirdController

LOGGER = logging.getLogger("ovenbird.service")
HISTORY_WATCH_INTERVAL_S: Final = 5.0
GRACEFUL_SHUTDOWN_S: Final = 5
WS_MAX_MESSAGE_BYTES: Final = 64 * 1024


class HistoryWriterStoppedError(RuntimeError):
    """The history writer thread ended while the service runs."""


@dataclass(frozen=True, slots=True)
class Component:
    """A long-running part of the service.

    Parameters
    ----------
    name
        Name used in logs and crash counters.
    run
        Coroutine function that runs until cancelled.
    """

    name: str
    run: Callable[[], Awaitable[None]]


async def supervise(component: Component, runtime: Runtime, backoff: Backoff | None = None) -> None:
    """Run ``component`` forever, restarting it with backoff whenever it fails or returns.

    Parameters
    ----------
    component
        The component.
    runtime
        Receives crash and recovery counts (they drive ``live``).
    backoff
        Restart delays.
    """
    delays = backoff or Backoff()
    while True:
        started = time.monotonic()
        try:
            await component.run()
            LOGGER.error("%s stopped unexpectedly; restarting", component.name)
        except asyncio.CancelledError:
            raise
        except Exception:
            LOGGER.exception("%s crashed; restarting", component.name)
        lasted = time.monotonic() - started
        if lasted >= delays.stable_after:
            runtime.record_recovery(component.name)
        runtime.record_crash(component.name)
        await asyncio.sleep(delays.next_delay(lasted))


async def watch_history(writer: HistoryWriter, interval: float = HISTORY_WATCH_INTERVAL_S) -> None:
    """Start the history writer thread and fail when it dies (the supervisor restarts it)."""
    writer.start()
    while True:
        await asyncio.sleep(interval)
        if not writer.is_alive():
            raise HistoryWriterStoppedError("history writer thread stopped")


class EmbeddedServer(uvicorn.Server):
    """Uvicorn server that leaves signal handling to the service and signals readiness.

    Parameters
    ----------
    config
        Uvicorn configuration.
    """

    def __init__(self, config: uvicorn.Config) -> None:
        super().__init__(config)
        self.ready = asyncio.Event()

    async def startup(self, sockets: list[socket.socket] | None = None) -> None:
        """Start listening and set :attr:`ready`."""
        await super().startup(sockets)
        if self.started:
            self.ready.set()

    @contextlib.contextmanager
    def capture_signals(self) -> Iterator[None]:
        """Install no signal handlers."""
        yield

    def bound_port(self) -> int | None:
        """Return the port actually bound (useful with port 0)."""
        for server in self.servers:
            for sock in server.sockets:
                return int(sock.getsockname()[1])
        return None


def build_daily_book(settings: Settings) -> DailyBook:
    """Return the keeper of the ``daily`` table, set to the time zone and grid signals."""
    book = DailyBook(settings.archive_dir, timezone=settings.control_timezone)
    book.configure(timezone=settings.control_timezone, grid=GridConfig.from_settings(settings))
    return book


def follow_retention(writer: HistoryWriter) -> Callable[[Settings], None]:
    """Return a reconfigure hook that hands changed retention and archive settings to the writer."""

    def follow(settings: Settings) -> None:
        """Apply a new retention and archive configuration to the history writer."""
        writer.set_retention(settings.history_retention(), settings.history_journal_days())
        if isinstance(writer.daily, DailyBook):
            writer.daily.configure(
                timezone=settings.control_timezone, grid=GridConfig.from_settings(settings)
            )
        if writer.archiver is not None:
            writer.archiver.configure(
                enabled=settings.history_archive_enabled, timezone=settings.control_timezone
            )

    return follow


def archive_alarms(board: AlarmBoard, clock: Clock) -> AlarmHook:
    """Return the hook that raises and clears the archive's alarms on ``board``."""

    def hook(code: str, active: bool, text: str) -> None:
        """Raise or clear the archive alarm of ``code``."""
        alarm = AlarmCode(code)
        if active:
            board.raise_alarm(alarm, text, clock())
        else:
            board.clear(alarm, clock(), text)

    return hook


def build_writer[W: HistoryWriter](
    settings: Settings,
    writer_type: type[W],
    *,
    wall: Callable[[], float] | None = None,
    queue_size: int | None = None,
    snapshots: bool = True,
    archive_config: ConfigSource | None = None,
    archive: bool = False,
) -> W:
    """Build the history writer the settings describe (not started).

    Parameters
    ----------
    settings
        Validated settings (path, retention, queue size, free-space floor, snapshots).
    writer_type
        :class:`~ovenbird.history.HistoryWriter` or a subclass taking its arguments.
    wall
        Wall-clock source for retention; the system clock when omitted.
    queue_size
        Queue capacity instead of ``history_queue_size``.
    snapshots
        Write backup snapshots when the settings ask for them.
    archive_config
        Writes ``config.json`` of an archived month.
    archive
        Keep the monthly archive (switched on and off by ``history_archive_enabled``).

    Returns
    -------
    HistoryWriter
        The writer.
    """
    snapshot_hours = settings.history_snapshot_hours if snapshots else None
    min_free = settings.history_min_free_mb * 1024 * 1024
    archiver = (
        MonthArchiver(
            settings.history_path,
            settings.archive_dir,
            timezone=settings.control_timezone,
            enabled=settings.history_archive_enabled,
            config_source=archive_config,
            min_free_bytes=min_free,
        )
        if archive
        else None
    )
    return writer_type(
        settings.history_path,
        settings.history_retention(),
        queue_size=settings.history_queue_size if queue_size is None else queue_size,
        min_free_bytes=min_free,
        snapshot_path=settings.snapshot_path if snapshot_hours is not None else None,
        snapshot_interval=(snapshot_hours or 0.0) * 3600.0,
        journal_days=settings.history_journal_days(),
        wall=time.time if wall is None else wall,
        archiver=archiver,
        daily=build_daily_book(settings),
    )


def build_runtime(settings: Settings, clock: Clock, writer: HistoryWriter | None) -> Runtime:
    """Build the shared runtime: state store with the settings' staleness policy, clock, history."""
    runtime = Runtime(
        StateStore(settings.staleness_policy()),
        clock=clock,
        history=writer,
        ha_enabled=settings.ha_enabled,
    )
    runtime.grid = settings.grid_power()
    return runtime


@dataclass
class Service:
    """The assembled service; build with :func:`build_service`.

    Parameters
    ----------
    settings
        Settings.
    runtime
        Shared state.
    writer
        History writer.
    components
        Supervised components.
    server
        HTTP server.
    lock
        Data directory lock.
    control
        Control loop.
    worker
        Command worker; ``None`` unless publishing is permitted.
    config
        Configuration manager (store, effective settings, modes).
    notifier
        Notifier; its thread pool is stopped when the service stops.
    """

    settings: Settings
    runtime: Runtime
    writer: HistoryWriter
    components: list[Component]
    server: EmbeddedServer
    lock: InstanceLock
    control: ControlLoop
    worker: CommandWorker | None = None
    config: ConfigManager | None = None
    notifier: Notifier | None = None
    _group: asyncio.TaskGroup | None = field(default=None, repr=False)
    _tasks: list[asyncio.Task[None]] = field(default_factory=list, repr=False)

    def start_component(self, component: Component) -> None:
        """Add a component after the build (the notifier once a channel is set in the app).

        It starts at once while the service runs, else with the others; a component of
        the same name is never started twice.

        Parameters
        ----------
        component
            The component.
        """
        if any(item.name == component.name for item in self.components):
            return
        self.components.append(component)
        if self._group is not None:
            task = self._group.create_task(supervise(component, self.runtime), name=component.name)
            self._tasks.append(task)

    async def run(self, stop: asyncio.Event) -> None:
        """Run until ``stop`` is set, then shut down cleanly.

        Once the data directory lock is held, the archive build folders a crash left
        behind are removed (:func:`~ovenbird.history.archive.clean_build_folders`).

        Parameters
        ----------
        stop
            Event that ends the run when set.

        Raises
        ------
        RuntimeError
            When the HTTP server cannot start or stops on its own.
        """
        self.lock.acquire()
        try:
            clean_build_folders(self.settings.data_dir)
            async with asyncio.TaskGroup() as group:
                self._group = group
                self._tasks = [
                    group.create_task(supervise(component, self.runtime), name=component.name)
                    for component in self.components
                ]
                http = group.create_task(self._serve_http(stop), name="http")
                await stop.wait()
                LOGGER.info("ovenbird stopping")
                self.server.should_exit = True
                await http
                self._group = None
                for task in self._tasks:
                    task.cancel()
        finally:
            self._group = None
            self.writer.stop()
            if self.notifier is not None:
                self.notifier.close()
            try:
                self.runtime.board.flush()
            except Exception:
                LOGGER.exception("board offline counts not saved")
            if self.config is not None:
                self.config.close()
            self.lock.release()
            LOGGER.info("ovenbird stopped")

    async def _serve_http(self, stop: asyncio.Event) -> None:
        """Serve HTTP until it stops or ``stop`` is set, recording the bound port."""
        recorder = asyncio.create_task(self._record_endpoint())
        try:
            await self.server.serve()
        except SystemExit as exc:
            raise RuntimeError("HTTP server failed to start") from exc
        finally:
            recorder.cancel()
        if not stop.is_set():
            raise RuntimeError("HTTP server stopped unexpectedly")

    async def _record_endpoint(self) -> None:
        """Wait for the server to listen and record its endpoint."""
        await self.server.ready.wait()
        port = self.server.bound_port()
        if port is None:
            return
        host = probe_host(self.settings.http_host)
        self.lock.record_endpoint(Endpoint(host, port))
        LOGGER.info("HTTP listening on %s:%d", self.settings.http_host, port)


def build_control(
    settings: Settings,
    runtime: Runtime,
    writer: HistoryWriter | None,
    *,
    sleep: Sleep,
    broadcaster: Broadcaster | None = None,
    command_connect: Callable[[], CommandSender] | None = None,
    hold: ModeHold | None = None,
    config_version: int | None = None,
    facts: Facts | None = None,
) -> tuple[ControlLoop, CommandWorker | None]:
    """Build the control loop and, only when the publish guard permits it, the command worker.

    Parameters
    ----------
    settings
        Validated settings.
    runtime
        Shared state.
    writer
        Receives decision and command rows.
    sleep
        Sleeps on the service clock.
    broadcaster
        Pushes decisions to WebSocket clients.
    command_connect
        Link factory for the worker (tests pass a fake); a :class:`CommandLink`
        otherwise.
    hold
        Runtime shadow reasons (pause, configuration reset) for the guard.
    config_version
        Configuration version the settings come from.
    facts
        Persistent facts (go-live snapshot, envelope evidence); in memory when
        omitted.

    Returns
    -------
    tuple
        The control loop (its safety monitor in ``loop.safety``, the release
        manager in ``loop.release``, the envelope watch in ``loop.envelope``, the sun day
        shift in its plan slot ``loop.plan_rule`` and in ``loop.dayshift``, the stored
        forecast for the tick inputs in ``loop.forecast_feed``) and
        the command worker (``None`` when publishing is refused).
    """
    config = controller_config(settings)
    guard = PublishGuard.from_settings(settings, hold)
    alarms = AlarmBoard(
        journal=(lambda event: writer.offer_alarm(alarm_row(event))) if writer is not None else None
    )
    adapter: CommandAdapter | None = None
    worker: CommandWorker | None = None
    now = runtime.clock()
    if guard.installed:
        adapter = CommandAdapter(
            AdapterConfig.from_settings(settings, config.safety),
            guard,
            alarms,
            journal=CommandJournal(writer),
        )
        adapter.restore(restore_adapter(settings.history_path, now), now)
        topics = adapter.config.topics()
        connect = command_connect or (lambda: CommandLink(settings, guard, topics))
        worker = CommandWorker(adapter, runtime, connect, sleep)
        LOGGER.warning(
            "COMMANDS ENABLED: ovenbird publishes %s to %s:%d",
            ", ".join(sorted(topics)),
            settings.mqtt_host,
            settings.mqtt_port,
        )
    else:
        LOGGER.info("publishing disabled: %s", "; ".join(guard.refusals()))
    loop = ControlLoop(
        runtime,
        OvenbirdController(config),
        mode=Mode(settings.control_mode),
        guard=guard,
        alarms=alarms,
        adapter=adapter,
        sink=writer,
        room_signal=settings.control_room_signal,
        room_profile=config.room,
        interval_s=settings.control_interval_s,
        sleep=sleep,
        on_decision=broadcaster.publish_decision if broadcaster is not None else None,
        state_sink=writer.offer_state if writer is not None else None,
        initial_state=load_state(settings.history_path, now, settings.control_state_max_age_s),
        config_version=config_version,
        stove_request=load_request(settings.history_path, now),
        target_limits=TargetLimits.from_settings(settings),
        boost_request=load_boost(settings.history_path, now)
        if settings.control_boost_enabled
        else None,
        away_request=load_away(settings.history_path, now)
        if settings.control_away_enabled
        else None,
        restart_memory=restart_memory(settings.history_path, now)
        if settings.control_restart_memory_enabled
        else None,
    )
    store = facts if facts is not None else Facts()
    loop.safety = SafetyMonitor(
        monitor_config(settings, config.safety.max_supply_c),
        alarms,
        runtime,
        adapter=adapter,
        desired=lambda: loop.desired_setpoint,
        room_shift=loop.room_shift,
        lowered_target=loop.lowered_target,
        pump_off_panel=lambda: loop.pump_off_panel,
        pump_off_by=lambda: loop.pump_off_by,
        starts=start_counter(store, now.wall.timestamp(), config.compressor_min_hz),
        interval_s=settings.safety_interval_s,
        sleep=sleep,
    )
    dayshift = DayShiftRunner(settings, sink=writer, alarms=alarms, state_sink=loop.state_sink)
    loop.plan_rule = dayshift
    loop.dayshift = dayshift
    loop.reconfigure_hooks.append(dayshift.reconfigure)
    loop.forecast_feed = ForecastFeed(settings.history_path)
    runtime.defrost = loop.safety.defrost_state
    latest = latest_decision(settings.history_path)
    loop.release = ReleaseManager(
        loop,
        store,
        None if latest is None else latest.mode,
        limits=AdapterConfig.from_settings(settings, config.safety),
        register=settings.command_setpoint_register,
    )
    loop.envelope = EnvelopeWatch(
        loop,
        store,
        installed=settings.envelope_rule_installed,
        register=settings.command_setpoint_register,
    )
    runtime.alarm_level = "starting"
    return loop, worker


def ha_follower(ha: HaInput, runtime: Runtime) -> Callable[[Settings], None]:
    """Return the hook that makes the HA input follow new settings (connection, signals)."""

    def hook(settings: Settings) -> None:
        """Apply a new Home Assistant configuration to the connection."""
        runtime.ha_enabled = settings.ha_enabled
        runtime.grid = settings.grid_power()
        ha.configure(
            settings.ha_url,
            settings.ha_token,
            settings.ha_subscriptions,
            attributes=settings.ha_attributes,
            temperature=settings.ha_temperature_signals,
            power=settings.ha_power_signals,
            energy=settings.ha_energy_signals,
        )

    return hook


def build_service(
    settings: Settings,
    *,
    mqtt_connect: Callable[[], SubscribeOnlyClient] | None = None,
    ha_connector: Connector | None = None,
    snapshot_interval: float = SNAPSHOT_INTERVAL_S,
    command_connect: Callable[[], CommandSender] | None = None,
    weather_provider: WeatherProvider | None = None,
    notify_transport: Transport | None = None,
    clock: Clock | None = None,
) -> Service:
    """Wire settings, state, inputs, history and HTTP together.

    Parameters
    ----------
    settings
        Validated settings.
    mqtt_connect
        Client factory for the MQTT ingest (tests pass a fake).
    ha_connector
        WebSocket connector for the HA input (tests pass a fake server's).
    snapshot_interval
        Minimum seconds between WebSocket snapshot pushes.
    command_connect
        Link factory of the command worker (tests pass a fake).
    weather_provider
        Forecast provider (tests pass a fake); simulated in simulation mode,
        Open-Meteo otherwise.
    notify_transport
        HTTP transport of the notifier (tests pass a fake); the stdlib one otherwise.
    clock
        Service clock (the harness passes a scaled clock on its event loop's virtual
        time); built from ``clock_speed`` and ``clock_start`` otherwise.

    Returns
    -------
    Service
        Ready to :meth:`Service.run`.
    """
    if clock is None:
        clock = build_clock(settings.clock_speed, settings.clock_start)
    manager = ConfigManager.open(settings, clock)
    settings = manager.settings
    facts = Facts(manager.store)
    started = clock()
    starts = record_start(facts, started)
    writer = build_writer(
        settings,
        HistoryWriter,
        wall=None if clock is system_clock else lambda: clock().wall.timestamp(),
        archive=True,
        archive_config=manager.archive_config,
    )
    runtime = build_runtime(settings, clock, writer)
    manager.dhw_installed = lambda: dhw_installed(runtime.store, runtime.clock())
    mqtt = MqttIngest(settings, runtime, connect=mqtt_connect)
    components = [
        Component("mqtt", mqtt.run),
        Component("history", functools.partial(watch_history, writer)),
    ]
    ha = HaInput(
        settings.ha_url,
        settings.ha_token,
        settings.ha_subscriptions,
        runtime,
        attributes=settings.ha_attributes,
        temperature=settings.ha_temperature_signals,
        power=settings.ha_power_signals,
        energy=settings.ha_energy_signals,
        connector=ha_connector,
        refresh_interval=REFRESH_INTERVAL_S / settings.clock_speed,
    )
    components.append(Component("ha", ha.run))
    broadcaster = Broadcaster(runtime, snapshot_interval=snapshot_interval)
    control, worker = build_control(
        settings,
        runtime,
        writer,
        sleep=sleeper(clock),
        broadcaster=broadcaster,
        command_connect=command_connect,
        hold=manager.hold,
        config_version=manager.version,
        facts=facts,
    )
    if writer.archiver is not None:
        writer.archiver.alarm = archive_alarms(control.alarms, clock)
    runtime.board.attach(facts, lambda: manager.settings.control_timezone)
    runtime.board_hook = board_alarm_hook(
        runtime.board, control.alarms, clock, lambda: manager.settings.board_limits()
    )
    board_hook = runtime.board_hook
    control.reconfigure_hooks.append(lambda applied: board_hook(applied.board_limits()))
    components.append(
        Component("board-alarms", functools.partial(watch_board_alarms, board_hook, sleeper(clock)))
    )
    supervision = Supervision(
        runtime, lambda: manager.settings, control, manager, None, facts, started, starts
    )
    notifier = Notifier(
        settings,
        clock,
        facts,
        transport=notify_transport,
        healthy=supervision.healthy_reason,
        sleep=sleeper(clock),
    )
    supervision.notifier = notifier
    notifier.attach(control.alarms)
    manager.audit_listeners.append(notifier.on_audit)
    manager.notify_listeners.append(notifier.reconfigure)
    manager.connection_listeners.append(notifier.reconfigure)
    control.reconfigure_hooks.append(notifier.reconfigure)
    manager.attach(control, control.alarms)
    if control.release is not None:
        control.release.config = manager
    manager.on_applied.append(broadcaster.publish_config)
    follow = ha_follower(ha, runtime)
    control.reconfigure_hooks.append(follow)
    control.reconfigure_hooks.append(follow_retention(writer))
    manager.connection_listeners.append(follow)
    manager.mqtt_listeners.append(mqtt.reconfigure)
    control.reconfigure_hooks.append(mqtt.reconfigure)
    components.append(Component("control", control.run))
    if control.safety is not None:
        components.append(Component("safety", control.safety.run))
    weather = WeatherService(
        settings,
        clock,
        weather_provider or build_provider(settings),
        sink=writer,
        home=lambda: ha.home,
        sleep=sleeper(clock),
        history_path=settings.history_path,
        archive=build_archive(settings) if weather_provider is None else None,
        day_sink=writer,
    )
    runtime.weather_check = weather.status
    control.reconfigure_hooks.append(weather.reconfigure)
    components.append(Component("weather", weather.run))
    mqtt_setup = MqttSetup(manager, mqtt, runtime, lambda: control.guard.installed, control.alarms)
    components.append(Component("mqtt-trial", mqtt_setup.run))
    components.append(Component("config-maintenance", manager.maintain))
    if worker is not None:
        components.append(Component("commands", worker.run))
    if notifier.configured:
        components.append(Component("notify", notifier.run))
    if notifier.deadman_configured:
        components.append(Component("deadman", notifier.run_deadman))
    pumps = PumpSettings(runtime, control.guard, control.adapter, manager, settings.history_path)
    house_curve = HouseCurve(manager, clock, sleep=sleeper(clock))
    house_curve.proposal_listeners.append(notifier.on_house_curve_proposal)
    components.append(Component("house-curve", house_curve.run))
    app = create_app(
        runtime,
        settings,
        broadcaster=broadcaster,
        control=control,
        config=manager,
        pumps=pumps,
        weather=weather,
        signals=lambda: signal_candidates(manager.settings, runtime, ha),
        supervision=supervision,
        writer=writer,
        mqtt=mqtt_setup,
        house_curve=house_curve,
    )
    config = uvicorn.Config(
        app,
        host=settings.http_host,
        port=settings.http_port,
        log_config=None,
        access_log=False,
        lifespan="on",
        proxy_headers=False,
        server_header=False,
        ws_max_size=WS_MAX_MESSAGE_BYTES,
        timeout_graceful_shutdown=GRACEFUL_SHUTDOWN_S,
    )
    service = Service(
        settings,
        runtime,
        writer,
        components,
        EmbeddedServer(config),
        InstanceLock(settings.data_dir),
        control,
        worker,
        manager,
        notifier,
    )
    notifier.runner = functools.partial(service.start_component, Component("notify", notifier.run))
    notifier.deadman_runner = functools.partial(
        service.start_component, Component("deadman", notifier.run_deadman)
    )
    return service
