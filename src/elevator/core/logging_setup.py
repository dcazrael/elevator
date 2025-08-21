"""Zentrale Logger-Fabrik für die Fahrstuhlsimulation.

Dieses Modul stellt eine kleine Hilfsfunktion bereit, um einen benannten
Logger zu beziehen, ohne globale Logging-Konfiguration vorzunehmen.
Die eigentliche Konfiguration (Level, Handler, Format) sollte an zentraler
Stelle via `logging.basicConfig(...)` oder eigene Handler erfolgen.
"""

import logging


def get_logger(name: str = "elevator") -> logging.Logger:
    """Liefert einen benannten Logger zurück.

    Hinweis:
    - Es werden **keine** Handler/Formatter gesetzt. Dadurch bleibt die
      Entscheidung über Ausgabeziel und Format an einer zentralen Stelle
      (z. B. im App-Start) und dieses Modul ist seiteneffektfrei.
    - Mehrfacher Aufruf mit demselben Namen gibt denselben Logger zurück.

    :param name: Name des Loggers (Default: "elevator")
    :return: `logging.Logger`-Instanz
    """
    logger = logging.getLogger(name)
    return logger
