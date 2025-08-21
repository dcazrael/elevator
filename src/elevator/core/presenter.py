"""Presenter-Schicht (Adapter zwischen Core und View).

Der Presenter pollt den `ElevatorCore` in festen Intervallen über den
bereitgestellten `Scheduler` und benachrichtigt die View nur dann, wenn
sich der darstellungsrelevante Zustand (Snapshot) tatsächlich geändert hat.
Dadurch werden unnötige Re-Renders vermieden und die UI bleibt flüssig.
"""

from __future__ import annotations
from typing import Optional, Callable

from ..core.scheduler import Scheduler
from ..core.core import ElevatorCore, Snapshot


class Presenter:
    """Pollt den Core deterministisch und ruft die View nur bei Änderungen.

    Verantwortung:
    - Zeitgesteuertes Aufrufen von `core.tick()` (entkoppelt über `Scheduler`)
    - Erzeugen des `Snapshot` nach jedem Tick
    - Emittieren des Snapshots an die View *nur* bei Änderungen
      (Vergleich über `Snapshot`-Gleichheit)
    """

    def __init__(self, core: ElevatorCore, scheduler: Scheduler,
                 on_snapshot_changed: Callable[[Snapshot], None]) -> None:
        """Konstruktor.

        :param core: reine Kernlogik (UI-frei)
        :param scheduler: Abstrakter Scheduler, der `call_later(ms, cb)` bereitstellt
        :param on_snapshot_changed: Callback der View, erhält nur geänderte Snapshots
        """
        self.core = core
        self.sched = scheduler
        self._emit = on_snapshot_changed
        self._last: Optional[Snapshot] = None
        # Tick-Intervall in Millisekunden; 0.1s in der simulierten Zeit,
        # skaliert mit `sim_mul` und in ms umgerechnet.
        self._tick_ms = max(1, core.t.ms(0.1))

    def start(self) -> None:
        """Startet den periodischen Poll-Zyklus.

        Hinweis: Es wird genau **ein** wiederkehrender Zyklus geplant;
        die Methode sollte einmalig nach dem UI-Aufbau aufgerufen werden.
        """
        self.sched.call_later(self._tick_ms, self._step)

    def _step(self) -> None:
        """Ein Poll-Schritt: Core ticken, Snapshot vergleichen, View ggf. updaten.

        Ablauf:
        1) `core.tick()` verarbeitet Timer/FSM-Übergänge.
        2) Neuer `Snapshot` wird geholt.
        3) Falls der Snapshot sich vom letzten unterscheidet, wird der
           View-Callback aufgerufen und `_last` aktualisiert.
        4) Nächster Schritt wird wieder über den Scheduler geplant.
        """
        self.core.tick()
        snap = self.core.snapshot
        # Vergleich nutzt die Gleichheit des dataclass `Snapshot` (strukturgleich).
        if self._last != snap:
            self._emit(snap)
            self._last = snap
        # Wieder planen; keine Drift, da immer relativ über den Scheduler.
        self.sched.call_later(self._tick_ms, self._step)
