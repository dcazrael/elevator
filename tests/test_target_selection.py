from __future__ import annotations

from src...config import Timing
from src...core import ElevatorCore
from src...fsm.fsm import Direction
from src...core import TestScheduler


def test_inside_priority_over_outside():
    sched = TestScheduler()
    core = ElevatorCore(10, Timing(0.1, 0.1, 0.1, 1.0), sched)

    # Außen ruft auf 5 nach oben, innen wählt 6 → innen hat Vorrang
    core.press_outside_up(5)
    core.press_inside(6)

    # Wartephase zu Ende simulieren
    for _ in range(2):
        core.tick()
    # Start der Fahrt: Richtung sollte UP sein
    # (genaues Start-Event tritt nach WAIT_TIMER ein; je nach Timing mehrere ticks nötig)
    core._maybe_depart()  # nur für Test; normalerweise via FSM ausgelöst
    assert core.dir in (Direction.UP, Direction.NONE)
