"""
Konfiguration & Timing für die Fahrstuhl-Simulation.

Dieses Modul enthält:
- Die `Timing`-Dataclass mit allen zeitbezogenen Parametern der Simulation.
- Validierungs-/Grenzwerte für CLI-Argumente.
- Eine Tiebreaker-Flagge, um bei gleicher Distanz die Richtung zu bevorzugen.

Hinweis:
    Die hier gesetzten Defaults/Grenzen werden in `app.py` defensiv angewendet.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Timing:
    """Zeitparameter der Simulation.

    Attributes:
        per_floor: Fahrzeit pro Etage in Sekunden.
        door_phase: Dauer für Öffnen **oder** Schließen der Tür (sekundenbasiert).
        base_wait: Basiswartezeit im Stand vor Abfahrt (Sekunden), bevor losgefahren wird.
        sim_mul: Simulations-Multiplikator (z. B. 0.2 für 5× schneller).
    """

    per_floor: float
    door_phase: float
    base_wait: float
    sim_mul: float = 1.0

    def ms(self, seconds: float) -> int:
        """Konvertiert Sekunden zu Millisekunden unter Berücksichtigung von `sim_mul`.

        Die Rückgabe ist immer mindestens 1 ms (verhindert `after(0, ...)`-Busy-Looping).

        Args:
            seconds: Zeit in Sekunden (reale Zeit, nicht vor-multipliziert).

        Returns:
            int: Millisekunden, skaliert mit `sim_mul`, mindestens 1.
        """
        return max(1, int(seconds * self.sim_mul * 1000))


# CLI / Validation defaults (werden in app.py angewendet)
FLOORS_MIN: int = 2          # Minimum an Stockwerken (inkl. Erdgeschoss/0)
FLOORS_MAX: int = 100        # Obergrenze zur UI-Begrenzung/Praktikabilität
SPEED_MIN: float = 0.05      # Untergrenze der Fahrzeit/Etage (Sek.) für Stabilität
DOOR_MIN: float = 0.05       # Untergrenze Türphase (Sek.) für sauber animierte Phasen
WAIT_MIN: float = 0.0        # Wartezeit kann 0 sein (sofortige Abfahrt)
SIM_MIN: float = 0.01        # 1% der Echtzeit als untere Simulationsgrenze

# Tiebreaker bei gleicher Distanz zum nächsten Ziel
PREFER_UP_ON_TIE: bool = True  # True: bei Gleichstand Richtung "nach oben" bevorzugen
