"""Request-Management für die Fahrstuhlsimulation.

Dieses Modul kapselt alle Innen- und Außenanforderungen (inside/up/down).
Es enthält nur einfache Mutationen und Abfragen – ohne Zustandsautomat
oder Zeitlogik. Die Core-Logik entscheidet später anhand dieser Daten.
"""

from dataclasses import dataclass, field
from typing import Optional


@dataclass
class RequestStore:
    """Speichert Innen- und Außenanforderungen pro Etage.

    Invarianten:
    - `inside`, `up`, `down` enthalten jeweils **eindeutige** Etagen (Sets).
    - Gültige Bereiche:
        * inside: 0 .. floors-1
        * up:     0 .. floors-2   (oberste Etage hat keinen UP-Button)
        * down:   1 .. floors-1   (Erdgeschoss hat keinen DOWN-Button)
    - Methoden ändern ausschließlich diese Sets; keine Nebenwirkungen darüber hinaus.
    """
    floors: int
    inside: set[int] = field(default_factory=set)
    up: set[int] = field(default_factory=set)
    down: set[int] = field(default_factory=set)

    # Mutationen
    def add_inside(self, f: int) -> None:
        """Fügt ein Innenziel hinzu, falls im gültigen Bereich."""
        if 0 <= f < self.floors:
            self.inside.add(f)

    def toggle_inside(self, f: int) -> None:
        """Schaltet ein Innenziel um (hinzufügen/entfernen), falls im gültigen Bereich.

        Hinweis: Das eigentliche Verhalten (ob toggeln überhaupt erlaubt ist)
        entscheidet die Core-Logik anhand des aktuellen Zustands.
        """
        if 0 <= f < self.floors:
            if f in self.inside:
                self.inside.remove(f)
            else:
                self.inside.add(f)

    def add_up(self, f: int) -> None:
        """Fügt eine Außenanforderung „UP“ für Etage `f` hinzu (nicht am obersten Floor)."""
        if 0 <= f < self.floors - 1:
            self.up.add(f)

    def add_down(self, f: int) -> None:
        """Fügt eine Außenanforderung „DOWN“ für Etage `f` hinzu (nicht im Erdgeschoss)."""
        if 1 <= f < self.floors:
            self.down.add(f)

    def clear_at(self, f: int) -> None:
        """Löscht **alle** Anforderungen (inside/up/down) für Etage `f`.

        Wird typischerweise beim Halt auf Etage `f` aufgerufen.
        """
        self.inside.discard(f)
        self.up.discard(f)
        self.down.discard(f)

    # Abfragen
    def has_any(self) -> bool:
        """True, wenn irgendwo eine Anforderung offen ist (innen oder außen)."""
        return bool(self.inside or self.up or self.down)

    def has_above(self, cur: int) -> bool:
        """True, wenn **oberhalb** von `cur` Anforderungen offen sind.

        Achtung: Außen wird hier nur `up` betrachtet. Das ist **absichtlich asymmetrisch**,
        da diese Methode klassisch für „weiter nach oben fahren?“ genutzt wird.
        Für eine Richtung-agnostische Prüfung verwende stattdessen die Vereinigung der Sets
        in der Core-Logik.
        """
        return any(f > cur for f in self.inside) or any(f > cur for f in self.up)

    def has_below(self, cur: int) -> bool:
        """True, wenn **unterhalb** von `cur` Anforderungen offen sind.

        Achtung: Außen wird hier nur `down` betrachtet (siehe Kommentar in `has_above`).
        """
        return any(f < cur for f in self.inside) or any(f < cur for f in self.down)

    def nearest_inside(self, cur: int, prefer_up_on_tie: bool) -> Optional[int]:
        """Liefert das nächstgelegene **Innenziel** relativ zu `cur`.

        Tie-Breaking:
        - Bei gleichem Abstand entscheidet `prefer_up_on_tie`:
          True → nimm das nächst höhere Ziel, False → das nächst niedrigere.
        - Gibt `None` zurück, wenn keine Innenziele gesetzt sind.
        """
        if not self.inside:
            return None
        above = [f for f in self.inside if f > cur]
        below = [f for f in self.inside if f < cur]
        if above and not below:
            return min(above)
        if below and not above:
            return max(below)
        if above and below:
            up_dist = min(above) - cur
            down_dist = cur - max(below)
            if up_dist < down_dist:
                return min(above)
            if down_dist < up_dist:
                return max(below)
            return min(above) if prefer_up_on_tie else max(below)
        return None
