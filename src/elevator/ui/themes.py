"""Theme-Definitionen (Farbschema) für die Fahrstuhlsimulation.

Dieses Modul enthält ein unveränderliches Dataclass-Objekt, das alle
verwendeten Farben zentral bereitstellt. So bleiben View-/UI-Komponenten
konsequent gestylt und Änderungen am Look & Feel sind an einer Stelle
möglich, ohne Logik anzufassen.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Theme:
    """Konstantes Farbschema (Dracula-inspiriert).

    Gruppen:
    - Basis: Hintergrund/Schrift und neutrale Buttonfarbe
    - Buttons: Farben für Zustände (Inside/Outside/Current/Hover)
    - Separator: Linie zur Spaltentrennung
    - Statusleiste: Farbtöne für Leiste, Text und Progressbar
    - Textkontrast: `text_on_light` für gute Lesbarkeit auf hellen Buttons
    """

    # Basis
    bg: str = "#282A36"            # Fenster-/Flächenhintergrund
    fg: str = "#F8F8F2"            # Standard-Textfarbe
    btn_idle: str = "#44475A"      # inaktiver Button-Hintergrund

    # Buttons (Zustände)
    btn_inside: str = "#8BE9FD"    # Innenziel gesetzt
    btn_out_up: str = "#FFB86C"    # Außenanforderung „Up“
    btn_out_down: str = "#F1FA8C"  # Außenanforderung „Down“
    btn_current: str = "#6272A4"   # Button der aktuellen Etage
    btn_hover: str = "#BD93F9"     # Hover-Farbe (UI-Feedback)

    # Separator
    sep: str = "#FFFFFF"           # vertikale Trennlinie zwischen Spalten

    # Statusleiste
    status_bg: str = "#21222C"     # etwas dunkler als bg (Absetzung)
    status_fg: str = "#F8F8F2"     # Normaler Text in der Leiste
    status_dim: str = "#6272A4"    # gedämpfter Text (z. B. Labels)
    status_track: str = "#44475A"  # Progressbar-Track
    status_progress: str = "#8BE9FD"  # Progressbar-Füllung

    # Textfarbe auf hellen Buttons (für bessere Lesbarkeit)
    text_on_light: str = "#282A36"  # dunkler Text (Kontrast auf hellen Hintergründen)


DEFAULT_THEME = Theme()
