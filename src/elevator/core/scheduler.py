"""Scheduler-Adapter für UI-Threads und deterministische Tests.

Dieses Modul kapselt das zeitversetzte Ausführen von Callbacks über ein
kleines Interface (`Scheduler`). Es gibt zwei Implementierungen:

- `TkScheduler`: nutzt die `.after(...)`-Methode von Tk / customtkinter
  und ist damit UI-thread-sicher.
- `TestScheduler`: deterministischer, tickbarer Scheduler für Unit-Tests
  ohne echte Zeitabhängigkeit.

Hinweis: Das Interface ist bewusst minimal gehalten (nur `call_later`),
damit Core/Presenter keinerlei UI- oder Zeit-Details kennen müssen.
"""

from typing import Protocol, Callable, Any


class Afterable(Protocol):
    """Minimal-Protocol für Objekte mit `.after(...)` (Tk, customtkinter.CTk, ...).

    Dieses Protokoll erlaubt uns, jedes Objekt zu akzeptieren, das eine
    `after(ms, callback)`-Methode bereitstellt – ohne die jeweilige UI-
    Bibliothek direkt zu importieren.
    """
    def after(self, delay_ms: int, cb: Callable[[], None]) -> Any: ...


class Scheduler(Protocol):
    """Abstraktes Scheduling-Interface.

    Entkoppelt die Zeitplanung von konkreten UI- oder Testumgebungen.
    """
    def call_later(self, delay_ms: int, cb: Callable[[], None]) -> None: ...


class TkScheduler:
    """Scheduler für Tk *und* customtkinter (beide besitzen `.after`)."""

    def __init__(self, root: Afterable) -> None:
        """Speichert das Root-Objekt, das `.after(...)` unterstützt."""
        self._root = root

    def call_later(self, delay_ms: int, cb: Callable[[], None]) -> None:
        """Plant `cb` nach `delay_ms` Millisekunden im UI-Event-Loop.

        - `delay_ms` wird auf mindestens 0 geklemmt.
        - Die Ausführung findet im UI-Thread statt (Tk-Garantie).
        """
        self._root.after(max(0, int(delay_ms)), cb)


class TestScheduler:
    """Deterministischer Scheduler für Unit-Tests (ohne Tk).

    Verwendet eine simple, nach Zeitstempeln sortierte Queue. Die „Zeit“
    wird manuell über `advance(...)` fortgeschrieben oder per `run_all()`
    vollständig abgearbeitet.
    """

    def __init__(self) -> None:
        """Initialisiert leere Queue und setzt die interne „Zeit“ auf 0 ms."""
        self._queue: list[tuple[int, Callable[[], None]]] = []
        self._now: int = 0

    def call_later(self, delay_ms: int, cb: Callable[[], None]) -> None:
        """Reiht `cb` für Ausführung bei (now + delay_ms) ein.

        - `delay_ms` wird auf mindestens 0 geklemmt.
        - Die Queue bleibt nach Ausführungszeitpunkt sortiert.
        """
        when = self._now + max(0, int(delay_ms))
        self._queue.append((when, cb))
        # Stabilität: nach jedem Einfügen sortieren (für Testzwecke ausreichend)
        self._queue.sort(key=lambda x: x[0])

    def advance(self, delta_ms: int) -> None:
        """Lässt die interne „Zeit“ um `delta_ms` ms vergehen und führt fällige Callbacks aus.

        Callbacks mit Ausführungszeitpunkt ≤ (now + delta_ms) werden in
        zeitlicher Reihenfolge abgearbeitet.
        """
        target = self._now + max(0, int(delta_ms))
        while self._queue and self._queue[0][0] <= target:
            when, cb = self._queue.pop(0)
            self._now = when
            cb()
        self._now = target

    def run_all(self) -> None:
        """Führt alle noch geplanten Callbacks der Reihe nach aus (bis die Queue leer ist)."""
        while self._queue:
            when, cb = self._queue.pop(0)
            self._now = when
            cb()

TestScheduler.__test__ = False  # type: ignore[attr-defined]