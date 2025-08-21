"""Elevator-Core-Modul.

Reine Kernlogik der Fahrstuhlsimulation ohne UI-Abhängigkeiten.
Enthält die zustandsbasierte Steuerung (FSM) samt Transition-Tabelle,
Timer-Verwaltung und Request-Priorisierung (Innen > Außen).
"""

from __future__ import annotations
from dataclasses import dataclass
from typing import Dict, Tuple, Optional
import logging

from ..fsm.fsm import State, Direction, Event
from ..config.config import Timing, PREFER_UP_ON_TIE, FLOORS_MIN, FLOORS_MAX
from ..core.timers import PhaseTimer
from ..core.scheduler import Scheduler
from ..logic.requests import RequestStore
from ..core.logging_setup import get_logger


@dataclass(frozen=True)
class Snapshot:
    """Unveränderlicher Zustandsschnappschuss für die View.

    Enthält alle Informationen, die die View zum Rendern braucht, ohne
    interne Mutations-Details der Core-Klasse preiszugeben.
    """
    current: int                    # aktueller Floor
    state: State                    # aktueller FSM-State
    direction: Direction            # aktuelle Bewegungsrichtung
    wait_remaining: float           # verbleibende Wartezeit (Sekunden)
    inside: frozenset[int]          # gesetzte Innenziele
    up: frozenset[int]              # Außenanforderungen „UP“
    down: frozenset[int]            # Außenanforderungen „DOWN“


class ElevatorCore:
    """Reine Kernlogik (UI-frei) mit FSM-Transition-Tabelle.

    Öffentliche API:
      - press_inside(floor)
      - press_outside_up(floor)
      - press_outside_down(floor)
      - tick()
      - snapshot (Property)
    """

    def __init__(self, floors: int, timing: Timing, scheduler: Scheduler) -> None:
        """Initialisiert Kernlogik, Timer und Transition-Tabelle.

        :param floors: Anzahl der Etagen (inkl. Erdgeschoss = 0)
        :param timing: Konfiguration für Fahr-, Tür- und Wartezeiten
        :param scheduler: Abstrakter Scheduler (für Presenter/Ticks)
        :raises ValueError: wenn die Anzahl der Etagen außerhalb der erlaubten Grenzen liegt
        """
        if not (FLOORS_MIN <= floors <= FLOORS_MAX):
            raise ValueError(f"floors außerhalb {FLOORS_MIN}–{FLOORS_MAX}")
        self.floors = floors
        self.t = timing
        self.sched = scheduler
        self._logger: logging.Logger = get_logger()

        # Dynamik (laufender Zustand)
        self.current: int = 0
        self.state: State = State.IDLE
        self.dir: Direction = Direction.NONE
        self.req = RequestStore(floors)

        # Timer für die drei Phasen: Warten, Tür, Bewegung
        self._wait_timer = PhaseTimer(0.0)
        self._door_timer = PhaseTimer(0.0)
        self._move_timer = PhaseTimer(0.0)

        # Wartephasen-Discount: zählt einzigartige „neu gedrückte“ Floors in der laufenden Wartephase
        self._wait_seen_floors: set[int] = set()

        # Transition-Tabelle (State, Event) → Handler
        self._transitions: Dict[Tuple[State, Event], callable] = {}
        self._build_transitions()

        # Ticking: Presenter ruft in ~100ms-Schritten tick(); sim_mul skaliert die virtuelle Zeit
        self._dt_tick: float = 0.1 * self.t.sim_mul

    # ── Öffentliche API ──────────────────────────────────────────────────────

    def press_inside(self, floor: int) -> None:
        """Innen-Button wurde betätigt (Toggle im Stillstand, Add während Fahrt).

        - Im Stillstand/Warten/Türphase: Toggle-Verhalten (erneuter Druck cancelt).
        - Während der Fahrt: Ziel wird nur hinzugefügt (kein Cancel, kein Timer-Reset).
        """
        if not (0 <= floor < self.floors):
            return
        if self.state in (State.IDLE, State.WAITING, State.DOORS_OPEN, State.DOORS_CLOSING):
            # Toggle erlaubt (nur im Nicht-Fahr-Status)
            before = set(self.req.inside)
            self.req.toggle_inside(floor)
            if floor in before and floor not in self.req.inside:
                self._dispatch(Event.CANCEL)
            else:
                # NEW_REQUEST triggert Warteformel-Update (unique floors)
                self._dispatch(Event.NEW_REQUEST, floor=floor)
        else:
            # während Fahrt nur hinzufügen (keine Timer-/Richtungsänderung)
            if floor not in self.req.inside:
                self.req.add_inside(floor)
                # kein NEW_REQUEST-Reset während Fahrt

    def press_outside_up(self, floor: int) -> None:
        """Außen-„UP“-Anforderung an Etage floor."""
        if not (0 <= floor < self.floors - 1):
            return
        self.req.add_up(floor)
        self._dispatch(Event.NEW_REQUEST, floor=floor)

    def press_outside_down(self, floor: int) -> None:
        """Außen-„DOWN“-Anforderung an Etage floor."""
        if not (1 <= floor < self.floors):
            return
        self.req.add_down(floor)
        self._dispatch(Event.NEW_REQUEST, floor=floor)

    def tick(self) -> None:
        """Ein Tick: reduziert Timer & feuert FSM-Events deterministisch.

        Wichtig: Diese Methode **plant nichts selbst**; der Presenter ruft
        sie regelmäßig auf (entkoppelte Scheduler-Architektur).
        """
        # Move-Timer (nur während Bewegung aktiv)
        if self.state in (State.MOVING_UP, State.MOVING_DOWN):
            if self._move_timer.tick(self._dt_tick):
                next_floor = self._next_floor_step()
                self._dispatch(Event.ARRIVED, floor=next_floor)
        # Door-Timer (während Tür geöffnet/geschlossen wird)
        elif self.state in (State.DOORS_OPEN, State.DOORS_CLOSING):
            if self._door_timer.tick(self._dt_tick):
                self._dispatch(Event.DOOR_TIMER)
        # Wait-Timer (vor Abfahrt im Stand)
        elif self.state == State.WAITING:
            if self._wait_timer.tick(self._dt_tick):
                self._dispatch(Event.WAIT_TIMER)
        # IDLE: keine Timeraktivität

    @property
    def snapshot(self) -> Snapshot:
        """Liefert einen unveränderlichen Blick auf den aktuellen Zustand."""
        return Snapshot(
            current=self.current,
            state=self.state,
            direction=self.dir,
            wait_remaining=self._wait_timer.remaining,
            inside=frozenset(self.req.inside),
            up=frozenset(self.req.up),
            down=frozenset(self.req.down),
        )

    # ── FSM: Transition-Tabelle ──────────────────────────────────────────────

    def _build_transitions(self) -> None:
        """Registriert alle (State, Event) → Handler-Zuordnungen."""
        self._transitions[(State.IDLE, Event.NEW_REQUEST)] = self._start_wait
        self._transitions[(State.IDLE, Event.CANCEL)] = self._noop

        self._transitions[(State.WAITING, Event.NEW_REQUEST)] = self._wait_reduce_or_reset
        self._transitions[(State.WAITING, Event.CANCEL)] = self._maybe_idle
        self._transitions[(State.WAITING, Event.WAIT_TIMER)] = self._maybe_depart

        self._transitions[(State.MOVING_UP, Event.ARRIVED)] = self._on_arrive
        self._transitions[(State.MOVING_DOWN, Event.ARRIVED)] = self._on_arrive

        self._transitions[(State.DOORS_OPEN, Event.DOOR_TIMER)] = self._start_door_close
        self._transitions[(State.DOORS_CLOSING, Event.DOOR_TIMER)] = self._after_door_closed

        # NEW_REQUEST während der Türphasen beeinflusst die Wartephase **nach** dem Schließen
        self._transitions[(State.DOORS_OPEN, Event.NEW_REQUEST)] = self._noop
        self._transitions[(State.DOORS_CLOSING, Event.NEW_REQUEST)] = self._noop

    def _dispatch(self, event: Event, **ctx) -> None:
        """Leitet ein Event anhand des aktuellen States an den passenden Handler weiter."""
        handler = self._transitions.get((self.state, event))
        if handler is None:
            return
        handler(**ctx)

    # ── Transition-Handler ───────────────────────────────────────────────────

    def _noop(self, **_: object) -> None:
        """Keine Aktion (Platzhalter für nicht relevante Events in einem State)."""
        pass

    def _start_wait(self, *, floor: Optional[int] = None) -> None:
        """Startet eine Wartephase und initialisiert den Discount-Mechanismus."""
        self.state = State.WAITING
        self._wait_seen_floors = set()
        self._recompute_wait_timer()
        self._logger.info("WAIT start: %.2fs", self._wait_timer.remaining)

    def _wait_reduce_or_reset(self, *, floor: Optional[int] = None) -> None:
        """Passt die Wartezeit an: -0.5s je **neuer** (in dieser Phase noch nie gedrückter) Etage."""
        if floor is not None and floor not in self._wait_seen_floors:
            self._wait_seen_floors.add(floor)
        self._recompute_wait_timer()
        self._logger.debug("WAIT adjust (seen=%s): %.2fs", sorted(self._wait_seen_floors), self._wait_timer.remaining)
        if not self.req.has_any():
            # Falls alle Requests gelöscht wurden (z. B. Toggles): zurück in IDLE
            self.state = State.IDLE
            self._wait_seen_floors.clear()

    def _maybe_idle(self) -> None:
        """Wechselt nach CANCEL in IDLE, wenn keine offenen Anforderungen übrig sind."""
        if not self.req.has_any():
            self.state = State.IDLE
            self._wait_seen_floors.clear()

    def _maybe_depart(self) -> None:
        """Entscheidet bei Warteablauf, ob gefahren wird und in welche Richtung."""
        target, direction = self._pick_next_target()
        if target is None:
            # nichts zu tun
            self.state = State.IDLE
            self._wait_seen_floors.clear()
            return
        if target == self.current:
            # sofort bedienen → Türen auf
            self._serve_current_floor()
            return
        # Fahrt starten (Timer pro Etage)
        self.dir = direction
        self.state = State.MOVING_UP if direction == Direction.UP else State.MOVING_DOWN
        self._move_timer.start(self.t.per_floor)
        self._wait_seen_floors.clear()
        self._logger.info("MOVE start %s from %s to %s", self.dir.name, self.current, target)

    def _on_arrive(self, *, floor: int) -> None:
        """Wird nach Ablauf eines Fahr-Schritts (eine Etage) ausgelöst."""
        self.current = floor
        self._logger.info("MOVE reached %s", self.current)
        # Stoppen?
        if self._should_stop_here():
            self._serve_current_floor()
        else:
            # Weiterfahren oder Richtung wechseln (nur wenn in Gegenrichtung noch Anfragen existieren)
            if self._has_more_in_direction():
                self._move_timer.start(self.t.per_floor)
            elif self._has_other_direction():
                self.dir = Direction.DOWN if self.dir == Direction.UP else Direction.UP
                self.state = State.WAITING
                self._wait_timer.start(self.t.base_wait)
            else:
                self.state = State.IDLE
                self.dir = Direction.NONE

    def _start_door_close(self) -> None:
        """Wechselt von DOORS_OPEN zu DOORS_CLOSING und startet Tür-Schließ-Timer."""
        self.state = State.DOORS_CLOSING
        self._door_timer.start(self.t.door_phase)

    def _after_door_closed(self) -> None:
        """Nach Tür-Schließen: entweder zurück in IDLE oder neue Wartephase beginnen."""
        if not self.req.has_any():
            self.state = State.IDLE
            self._wait_seen_floors.clear()
            return
        self.state = State.WAITING
        self._wait_seen_floors.clear()
        self._wait_timer.start(self.t.base_wait)

    # ── Hilfslogik ───────────────────────────────────────────────────────────

    def _recompute_wait_timer(self) -> None:
        """Berechnet die aktuelle Wartezeit: base_wait minus 0.5s je unique Floor in dieser Phase."""
        discount = 0.5 * len(self._wait_seen_floors)
        self._wait_timer.start(max(0.0, self.t.base_wait - discount))

    def _serve_current_floor(self) -> None:
        """Bedient Anforderungen am aktuellen Floor und öffnet die Türen."""
        self.req.clear_at(self.current)
        self.state = State.DOORS_OPEN
        self._door_timer.start(self.t.door_phase)
        self._logger.info("DOOR open at %s", self.current)

    def _next_floor_step(self) -> int:
        """Berechnet den nächsten Floor-Schritt in aktueller Richtung (Clamp an Grenzen)."""
        if self.dir == Direction.UP:
            return min(self.current + 1, self.floors - 1)
        if self.dir == Direction.DOWN:
            return max(self.current - 1, 0)
        return self.current  # sollte in der Praxis nur im NONE-Fall auftreten

    def _should_stop_here(self) -> bool:
        """Entscheidet, ob am aktuellen Floor gehalten wird.

        Außenanforderungen werden **unabhängig von der Anfahrtsrichtung** bedient.
        """
        cur = self.current
        if cur in self.req.inside:
            return True
        if (cur in self.req.up) or (cur in self.req.down):
            return True
        return False

    def _has_more_in_direction(self) -> bool:
        """Prüft, ob in der aktuellen Richtung ober-/unterhalb noch Anforderungen offen sind."""
        cur = self.current
        outside_any = self.req.up | self.req.down
        if self.dir == Direction.UP:
            return any(f > cur for f in self.req.inside) or any(f > cur for f in outside_any)
        if self.dir == Direction.DOWN:
            return any(f < cur for f in self.req.inside) or any(f < cur for f in outside_any)
        return False

    def _has_other_direction(self) -> bool:
        """Prüft, ob in der Gegenrichtung Anforderungen offen sind (für Richtungswechsel)."""
        cur = self.current
        if self.dir == Direction.UP:
            return any(f < cur for f in self.req.inside) or any(f < cur for f in (self.req.up | self.req.down))
        if self.dir == Direction.DOWN:
            return any(f > cur for f in self.req.inside) or any(f > cur for f in (self.req.up | self.req.down))
        return False

    def _pick_next_target(self) -> tuple[Optional[int], Direction]:
        """Wählt das nächste Ziel samt Richtung nach festen Regeln.

        Regeln:
        - Sofort bedienen, wenn der aktuelle Floor Anforderungen hat.
        - Innenziele haben Priorität vor Außenanforderungen.
        - Während einer aktiven Richtung werden zuerst Ziele in **dieser** Richtung bedient.
        - Bei IDLE gilt: nächstes Innenziel (Distanz, bei Gleichstand `PREFER_UP_ON_TIE`),
          sonst nächstes Außenziel (ebenfalls Distanz + Tiebreaker).
        """
        cur = self.current

        # Sofort bedienen, wenn am aktuellen Floor etwas offen ist
        if (cur in self.req.inside) or (cur in self.req.up) or (cur in self.req.down):
            return cur, Direction.NONE

        up_in = sorted(f for f in self.req.inside if f > cur)
        down_in = sorted((f for f in self.req.inside if f < cur), reverse=True)

        outside_any = self.req.up | self.req.down
        up_any_out = sorted(f for f in outside_any if f > cur)
        down_any_out = sorted((f for f in outside_any if f < cur), reverse=True)

        # Wenn bereits in eine Richtung unterwegs: Innen > Außen, Außen in **beiden** Richtungen berücksichtigen
        if self.dir == Direction.UP:
            if up_in:        return up_in[0], Direction.UP
            if up_any_out:   return up_any_out[0], Direction.UP
            if down_in:      return down_in[0], Direction.DOWN
            if down_any_out: return down_any_out[0], Direction.DOWN
            return None, Direction.NONE

        if self.dir == Direction.DOWN:
            if down_in:      return down_in[0], Direction.DOWN
            if down_any_out: return down_any_out[0], Direction.DOWN
            if up_in:        return up_in[0], Direction.UP
            if up_any_out:   return up_any_out[0], Direction.UP
            return None, Direction.NONE

        # IDLE: Innen zuerst, sonst Außen in beide Richtungen (nächste Distanz, bei Gleichstand Tiebreaker)
        nearest_in = self.req.nearest_inside(cur, PREFER_UP_ON_TIE)
        if nearest_in is not None:
            return nearest_in, Direction.UP if nearest_in > cur else Direction.DOWN

        above_any = [f for f in outside_any if f > cur]
        below_any = [f for f in outside_any if f < cur]
        if above_any and not below_any:
            return min(above_any), Direction.UP
        if below_any and not above_any:
            return max(below_any), Direction.DOWN
        if above_any and below_any:
            up_dist = min(above_any) - cur
            down_dist = cur - max(below_any)
            if up_dist < down_dist:
                return min(above_any), Direction.UP
            if down_dist < up_dist:
                return max(below_any), Direction.DOWN
            # Gleichstand → konfigurierbarer Tiebreaker
            return (min(above_any), Direction.UP) if PREFER_UP_ON_TIE else (max(below_any), Direction.DOWN)

        return None, Direction.NONE
