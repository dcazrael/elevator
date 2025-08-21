from __future__ import annotations

from src...config import Timing
from src...core import ElevatorCore
from src...core import TestScheduler


def test_wait_discount_unique_presses():
    sched = TestScheduler()
    core = ElevatorCore(10, Timing(1.0, 1.0, 3.0, 1.0), sched)

    core.press_inside(3)  # erster Druck → 3.0s
    assert round(core.snapshot.wait_remaining, 2) == 3.0
    core.press_inside(4)  # zweiter *neuer* Floor → 2.5s
    assert round(core.snapshot.wait_remaining, 2) == 2.5
    core.press_inside(4)  # gleiche Etage toggelt → 3.0s oder IDLE wenn alles leer
    # wegen Toggle: inside 4 entfernt, inside 3 bleibt → WAIT bleibt bestehen
    assert core.snapshot.state.name in {"WAITING", "IDLE"}
