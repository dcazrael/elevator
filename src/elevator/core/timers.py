"""Einfache Phasen-Timer-Hilfsklasse.

Dieser Timer wird im Core für drei voneinander unabhängige Phasen genutzt:
- Warten (WAITING)
- Türphasen (DOORS_OPEN / DOORS_CLOSING)
- Bewegung pro Etage (MOVING_*)
Er verwaltet nur eine Restzeit und hat keine Nebenwirkungen.
"""

from dataclasses import dataclass


@dataclass
class PhaseTimer:
    """Minimaler Count-Down-Timer in Sekunden.

    Semantik:
    - `start(seconds)` setzt den Timer auf `seconds` (negatives wird zu 0 geklemmt).
    - `tick(dt)` reduziert die Restzeit um `dt` und gibt `True` zurück,
       wenn der Timer *abgelaufen ist* (entweder schon vor dem Tick oder durch diesen Tick).
    - `running` ist `True`, solange noch Restzeit > 0.0 vorhanden ist.
    """
    remaining: float = 0.0  # verbleibende Zeit in Sekunden

    def start(self, seconds: float) -> None:
        """Startet/setzt den Timer auf `seconds` Sekunden (nicht negativ)."""
        self.remaining = max(0.0, seconds)

    def tick(self, dt: float) -> bool:
        """Reduziert um `dt` Sekunden und signalisiert Ablauf.

        Rückgabewert:
        - `True`, wenn der Timer abgelaufen ist (<= 0.0), also:
            * bereits vor dem Tick nicht mehr lief, **oder**
            * durch diesen Tick auf 0.0 gefallen ist.
        - `False`, wenn nach dem Tick noch Restzeit > 0.0 vorhanden ist.
        """
        if self.remaining <= 0.0:
            return True  # bereits abgelaufen

        # Restzeit reduzieren; nie unter 0 fallen lassen
        self.remaining = max(0.0, self.remaining - dt)
        return self.remaining <= 0.0

    @property
    def running(self) -> bool:
        """`True`, solange noch Restzeit > 0.0 vorhanden ist."""
        return self.remaining > 0.0
