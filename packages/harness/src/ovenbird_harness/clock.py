"""Clocks of the harness: a manually stepped service clock and a virtual-time event loop.

:class:`ManualClock` is the stepped service's clock, set explicitly by the driver.
:class:`VirtualTimeLoop` runs the real asyncio service and the simulator's runner on a
virtual clock: ``loop.time()`` only moves when the loop is idle, straight to the next
timer, so a scaled service clock built on it (``ScaledClock(monotonic=loop.time)``) and
the runner's pacing see the same simulated time however slow or loaded the machine is.
A CPU stall of the test process is then no simulated HeishaMon outage, and a run takes
only the CPU time it needs.
"""

from __future__ import annotations

import asyncio
import selectors
from collections.abc import Callable, Coroutine
from concurrent.futures import Executor
from datetime import UTC, datetime
from typing import Any, Final

from ovenbird_core import Instant

THREAD_WAIT_S: Final = 30.0


class ManualClock:
    """Clock of the stepped service; the driver sets every instant explicitly.

    Parameters
    ----------
    wall
        Initial wall time in unix seconds.
    monotonic_offset
        ``monotonic = wall - monotonic_offset``; a restarted service gets a new offset,
        as a new process gets a new monotonic origin.
    """

    def __init__(self, wall: float, monotonic_offset: float = 0.0) -> None:
        self.monotonic_offset = monotonic_offset
        self._instant = self._at(wall)

    def _at(self, wall: float) -> Instant:
        """Return the instant for wall time ``wall`` (unix seconds) at the clock's offset."""
        return Instant(wall - self.monotonic_offset, datetime.fromtimestamp(wall, UTC))

    def __call__(self) -> Instant:
        """Return the current instant."""
        return self._instant

    def set(self, wall: float) -> Instant:
        """Move the clock to wall time ``wall`` (unix seconds) and return the instant."""
        self._instant = self._at(wall)
        return self._instant

    def set_instant(self, instant: Instant) -> None:
        """Set an exact instant (replay of a recorded run)."""
        self._instant = instant

    @property
    def wall(self) -> float:
        """Current wall time in unix seconds."""
        return self._instant.wall.timestamp()


class VirtualTime:
    """The virtual clock of a :class:`VirtualTimeLoop` and its worker-thread count."""

    def __init__(self) -> None:
        """Start at zero with no worker-thread job in flight."""
        self.now = 0.0
        self.in_flight = 0


class IdleJumpSelector(selectors.DefaultSelector):
    """Selector that turns waiting for the next timer into a jump of the virtual clock.

    Ready file descriptors are returned at once. While a worker-thread job is in
    flight the selector waits for it in real time (up to :data:`THREAD_WAIT_S`), so
    executor work takes no virtual time. Otherwise a wait of ``timeout`` seconds moves
    the virtual clock by ``timeout`` and returns no events.

    Parameters
    ----------
    virtual
        The clock to advance.
    """

    def __init__(self, virtual: VirtualTime) -> None:
        super().__init__()
        self.virtual = virtual

    def select(self, timeout: float | None = None) -> list[tuple[selectors.SelectorKey, int]]:
        """Return the ready events, waiting in virtual time when there are none."""
        ready = super().select(0)
        if ready or timeout == 0:
            return ready
        if self.virtual.in_flight:
            ready = super().select(THREAD_WAIT_S)
            if ready:
                return ready
        if timeout is None:
            return super().select(None)
        self.virtual.now += timeout
        return []


class VirtualTimeLoop(asyncio.SelectorEventLoop):
    """Selector event loop whose ``time()`` is virtual and jumps over idle waits."""

    def __init__(self) -> None:
        """Create the loop at virtual time zero."""
        self.virtual = VirtualTime()
        super().__init__(IdleJumpSelector(self.virtual))

    def time(self) -> float:
        """Return the virtual time in seconds."""
        return self.virtual.now

    def run_in_executor[T, *Ts](
        self, executor: Executor | None, func: Callable[[*Ts], T], *args: *Ts
    ) -> asyncio.Future[T]:
        """Run ``func`` in an executor and count it in flight until its future is done."""
        future = super().run_in_executor(executor, func, *args)
        self.virtual.in_flight += 1
        future.add_done_callback(self._landed)
        return future

    def _landed(self, _: asyncio.Future[Any]) -> None:
        """Count a finished executor job out."""
        self.virtual.in_flight -= 1

    def shutdown_default_executor(self, timeout: float | None = None) -> Coroutine[Any, Any, None]:
        """Join the default executor without a timeout (a virtual one would expire at once)."""
        return super().shutdown_default_executor(None)


def run_virtual[T](main: Coroutine[Any, Any, T]) -> T:
    """Run ``main`` to completion on a fresh :class:`VirtualTimeLoop`."""
    return asyncio.run(main, loop_factory=VirtualTimeLoop)
