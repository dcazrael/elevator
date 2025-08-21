"""Finite-State-Machine (FSM) Grundtypen für die Fahrstuhlsimulation.

Dieses Modul definiert die zentralen Aufzählungstypen (Enums) für
Richtung, Zustand und Events. Es enthält **keine** Logik – lediglich
die verabredeten Konstanten, die in Core/Presenter/View verwendet werden.
"""

from enum import Enum, auto


class Direction(Enum):
    """Bewegungsrichtung des Aufzugs."""
    UP = auto()    # nach oben fahren
    DOWN = auto()  # nach unten fahren
    NONE = auto()  # keine Bewegung (Stillstand)


class State(Enum):
    """Zustände der FSM des Aufzugs.

    Hinweis: Die Timer im Core sind an bestimmte Zustände gebunden:
    - WAITING       → Wait-Timer aktiv
    - DOORS_OPEN    → Tür-„Offen“-Phase (Tür-Timer aktiv, danach DOORS_CLOSING)
    - DOORS_CLOSING → Tür-„Schließen“-Phase (Tür-Timer aktiv, danach WAITING/IDLE)
    - MOVING_*      → Fahr-Timer je Etage aktiv
    """
    IDLE = auto()         # keine Bewegung, Türen zu, keine aktiven Timer
    WAITING = auto()      # Countdown bis Abfahrt (Türen geschlossen)
    MOVING_UP = auto()    # in Bewegung nach oben
    MOVING_DOWN = auto()  # in Bewegung nach unten
    DOORS_OPEN = auto()   # Türen offen; nach Ablauf startet DOORS_CLOSING
    DOORS_CLOSING = auto()  # Türen schließen; danach WAITING oder IDLE


class Event(Enum):
    """Ereignisse, die Zustandsübergänge in der FSM auslösen.

    Wichtig:
    - TICK: im aktuellen Core nicht verwendet (der Core ruft direkte
      Timer-Events wie WAIT_TIMER/DOOR_TIMER/ARRIVED). `TICK` bleibt
      als Platzhalter, falls ein zukünftiger Scheduler ein zentrales
      Tick-Event dispatchen soll.
    - ARRIVED: eine Etage wurde erreicht (während MOVING_*).
    - DOOR_TIMER: Türphase (offen/schließen) ist abgelaufen.
    - WAIT_TIMER: Wartephase ist abgelaufen → Abfahrtsentscheidung.
    - NEW_REQUEST: neue Anforderung (innen/außen) wurde erfasst.
    - CANCEL: Anforderung wurde vor der Fahrt wieder entfernt (Toggle).
    """
    TICK = auto()         # reserviert/optional: generisches Tick-Event
    ARRIVED = auto()      # Etagen-Ankunft während der Fahrt
    DOOR_TIMER = auto()   # Tür-Timer abgelaufen
    WAIT_TIMER = auto()   # Warte-Timer abgelaufen
    NEW_REQUEST = auto()  # neue Anforderung eingegangen
    CANCEL = auto()       # Anforderung (vor Fahrt) wurde entfernt
