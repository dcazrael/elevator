from __future__ import annotations

import argparse
import logging

from .config.config import FLOORS_MIN, FLOORS_MAX, Timing, SPEED_MIN, DOOR_MIN, WAIT_MIN, SIM_MIN
from .core.core import ElevatorCore
from .core.presenter import Presenter
from .core.scheduler import TkScheduler

"""
App-Entry für die Fahrstuhl-Simulation.

Dieses Modul kapselt ausschließlich das Wiring:
- CLI-Parsing (Parameter validieren/klammern passiert in `main`)
- Logging-Setup
- Auswahl des UI-Toolkits (tkinter vs. customtkinter)
- Erzeugung von Scheduler, Core, View und Presenter
- Start der Tk-/CTk-Eventloop

Wichtig: Funktionalität der Business-Logik liegt im Core; hier werden keine
Zustandsregeln implementiert, nur Komponenten verbunden.
"""


def parse_args() -> argparse.Namespace:
    """Parst Kommandozeilenargumente für die Simulation.

    Returns:
        argparse.Namespace: Geparste Argumente mit Defaults:
            --floors: int, Anzahl Etagen
            --speed: float, Fahrzeit pro Etage (s)
            --door: float, Türöffnen/-schließen (s)
            --wait: float, Wartezeit im Stand (s)
            --sim: float, Simulations-Multiplikator
            --log: str, Log-Level
            --ui: {"tk","ctk"}, UI-Toolkit
    """
    p = argparse.ArgumentParser(description="Fahrstuhl-Simulation (Tk/CTk)")
    p.add_argument("--floors", type=int, default=10, help="Anzahl Etagen (2–99, default 10)")
    p.add_argument("--speed", type=float, default=1.0, help="Fahrzeit pro Etage in Sekunden (default 1.0)")
    p.add_argument("--door", type=float, default=1.0, help="Tür-Öffnen/Zuschließen je in Sekunden (default 1.0)")
    p.add_argument("--wait", type=float, default=3.0, help="Wartezeit im Stand vor Abfahrt (default 3.0)")
    p.add_argument("--sim", type=float, default=1.0, help="Simulations-Multiplikator (z.B. 0.2 für 5x schneller)")
    p.add_argument("--log", default="INFO", help="Log-Level (DEBUG, INFO, WARNING)")
    p.add_argument("--ui", choices=["tk", "ctk"], default="ctk",
                   help="UI-Toolkit: tkinter (tk) oder customtkinter (ctk)")
    return p.parse_args()


def setup_logging(level: str) -> None:
    """Initialisiert das Root-Logging.

    Args:
        level: Log-Level als String (z. B. "INFO", "DEBUG").
    """
    logging.basicConfig(level=getattr(logging, level.upper(), logging.INFO),
                        format="%(asctime)s [%(levelname)s] %(message)s")


def main() -> None:
    """Startet die Anwendung: verdrahtet Core, View und Presenter und startet die Eventloop.

    Hinweis:
        - Die UI-Module werden *lazy* importiert, damit die jeweils andere
          Toolkit-Variante keine harte Laufzeitabhängigkeit erzeugt.
        - Parametergrenzen (Etagen, Zeiten, Sim-Multiplikator) werden defensiv
          mit Werten aus `config` geklammert.
    """
    args = parse_args()
    setup_logging(args.log)

    # Grenzen aus config defensiv anwenden (verhindert unplausible Werte).
    floors = max(FLOORS_MIN, min(FLOORS_MAX, args.floors))
    timing = Timing(per_floor=max(SPEED_MIN, args.speed), door_phase=max(DOOR_MIN, args.door),
                    base_wait=max(WAIT_MIN, args.wait), sim_mul=max(SIM_MIN, args.sim))

    # Root + Scheduler
    if args.ui == "ctk":
        # customtkinter nur laden, wenn explizit gewählt (keine harte Abhängigkeit).
        import customtkinter as ctk
        root = ctk.CTk()
    else:
        import tkinter as tk
        root = tk.Tk()

    sched = TkScheduler(root)

    # Core + Presenter

    core = ElevatorCore(floors=floors, timing=timing, scheduler=sched)

    # View wählen (tk vs. ctk) – beide implementieren dieselbe Render-API.
    if args.ui == "ctk":
        from .ui.ui_ctk import CtkView
        view = CtkView(root, core)
    else:
        from .ui.ui_tk import TkView
        view = TkView(root, core)

    # Presenter pollt den Core und rendert Snapshots bei Änderungen.
    presenter = Presenter(core, sched, on_snapshot_changed=view.render)
    presenter.start()

    # Tk-/CTk-Eventloop – blockiert bis zum Fenster-Schließen.
    root.mainloop()


if __name__ == "__main__":
    # Direkter Scriptstart (z. B. `python -m ..app` oder via __main__.py).
    main()
