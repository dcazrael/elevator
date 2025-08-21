"""Szenariotest: Innenziel + Außen-Down bei Fahrt nach oben.

Ausgangslage:
- Aufzug: IDLE auf Etage 1
- Innen wird 7 gedrückt
- Außen (Etage 5) wird Down gedrückt

Erwartung:
- Der Aufzug fährt los (UP), hält auf Etage 5 (außen gedrückt),
  schließt die Türen, wartet kurz und fährt danach weiter zur 7.
"""

from __future__ import annotations
import math

from src...config import Timing
from src...core import ElevatorCore
from src...fsm.fsm import State, Direction
from src...core import TestScheduler


# --- kleine Test-Helfer ------------------------------------------------------

def _tick_for(core: ElevatorCore, seconds: float) -> None:
    """Tickt den Core um `seconds` voran.

    Hinweis: Der Core reduziert intern pro `tick()` um dt = 0.1 * sim_mul.
    Wir rufen `tick()` schlicht oft genug auf.
    """
    dt = 0.1 * core.t.sim_mul
    steps = max(0, math.ceil(seconds / dt))
    for _ in range(steps):
        core.tick()


def _run_until(core: ElevatorCore, pred, timeout_s: float = 10.0) -> None:
    """Tickt bis `pred()` True liefert oder das Timeout erreicht ist."""
    dt = 0.1 * core.t.sim_mul
    steps = max(1, math.ceil(timeout_s / dt))
    for _ in range(steps):
        core.tick()
        if pred():
            return
    raise AssertionError("Timeout: Bedingung wurde nicht erreicht.")


# --- eigentlicher Test -------------------------------------------------------

def test_inside_then_outside_down_while_idle_on_1() -> None:
    # Setup: deterministische Zeiten (kurz, damit der Test flott ist)
    sched = TestScheduler()
    timing = Timing(
        per_floor=0.2,   # 0.2 s pro Etage
        door_phase=0.1,  # 0.1 s Tür offen/schließen
        base_wait=0.5,   # 0.5 s Wartezeit vor Abfahrt
        sim_mul=1.0,
    )
    core = ElevatorCore(floors=10, timing=timing, scheduler=sched)

    # Startbedingung: IDLE auf Etage 1
    core.current = 1
    assert core.state == State.IDLE
    assert core.dir == Direction.NONE

    # Innenziel 7
    core.press_inside(7)
    # Außen-Down auf Etage 5
    core.press_outside_down(5)

    # Wir erwarten zunächst WAITING (vor Abfahrt), dann Abfahrt nach oben.
    _run_until(core, lambda: core.state in (State.MOVING_UP, State.MOVING_DOWN))

    assert core.state == State.MOVING_UP
    assert core.dir == Direction.UP

    # Während der Fahrt muss er auf Etage 5 anhalten (Außen-Request Down).
    _run_until(core, lambda: core.state == State.DOORS_OPEN and core.current == 5)

    snap = core.snapshot
    assert snap.current == 5
    assert snap.state == State.DOORS_OPEN
    # Der Außen-Down-Request auf 5 wurde bedient und entfernt.
    assert 5 not in snap.down

    # Türphase zu Ende gehen lassen (open -> closing -> waiting)
    _tick_for(core, timing.door_phase * 2 + 0.05)
    assert core.state in (State.WAITING, State.MOVING_UP, State.MOVING_DOWN)

    # Danach sollte der Aufzug weiter zur 7 fahren (Innenziel hat weiterhin Priorität)
    _run_until(core, lambda: core.state == State.DOORS_OPEN and core.current == 7)

    snap2 = core.snapshot
    assert snap2.current == 7
    assert snap2.state == State.DOORS_OPEN
    # Innenziel 7 wurde bedient und entfernt.
    assert 7 not in snap2.inside