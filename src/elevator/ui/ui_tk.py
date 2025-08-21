"""Tkinter-View für die Fahrstuhlsimulation (Feature-Parität zur CTk-Variante, soweit in Tk möglich).

Diese Variante spiegelt die Funktionalität von `ui_ctk.py`:
- Innenpanel: dynamisches Raster aus (gerade|ungerade)-Paaren, von unten nach oben,
- Außenpanel: in Spalten zu je 10 Etagen, mit Spaltentrennern und „FLOORS“-Header,
- Statusleiste unten mit State, Positionsanzeige und Warte-Progress (eigene Canvas-Progressbar),
- Mindestfenstergröße + optionales Auto-Resize auf benötigte Größe.

Einschränkungen:
- Tk-Buttons unterstützen keine abgerundeten Ecken/Border-Stärken wie customtkinter.
- Farben für Hover-Zustände sind in Tk nicht ohne weiteres verfügbar (werden ignoriert).
"""

from __future__ import annotations

from typing import Dict
import tkinter as tk
import math

from ..fsm.fsm import State, Direction
from ..ui.themes import Theme, DEFAULT_THEME
from ..core.core import Snapshot, ElevatorCore


# Globale Dimensionen (nur UI; hat keinen Einfluss auf Logik)
MIN_HEIGHT = 600
MIN_WIDTH = 500

# In Tk werden Button-Größen als Zeichenbreite/Zeilenhöhe interpretiert.
# Wir lassen die Pixelgrößen aus CTk symbolisch stehen (nur zur Orientierung).
INSIDE_BTN_WIDTH = 8
INSIDE_BTN_HEIGHT = int(INSIDE_BTN_WIDTH/2)
OUTSIDE_BTN_WIDTH = 6
OUTSIDE_BTN_HEIGHT = int(OUTSIDE_BTN_WIDTH/2)
OUTSIDE_BTN_LABEL_WIDTH = int(OUTSIDE_BTN_WIDTH / 2)
OUTSIDE_BTN_LABEL_HEIGHT = int(OUTSIDE_BTN_LABEL_WIDTH / 2)
INSIDE_RADIUS = 12   # nicht anwendbar in Tk
OUTSIDE_RADIUS = 10  # nicht anwendbar in Tk
INSIDE_BORDER = 4    # nicht anwendbar in Tk (nur Standard-Border)
OUTSIDE_BORDER = 3   # nicht anwendbar in Tk

SEP_WIDTH = 2
PROG_WIDTH = 180
PROG_HEIGHT = 10


class TkView:
    """Konkrete Tkinter-Ansicht.

    Verantwortlichkeiten:
    - Aufbau/Layout (Innen-/Außenpanel, Statusleiste)
    - Weiterleitung von Eingaben an den Core (`press_*`)
    - Reines Rendern eines `Snapshot` (keine zusätzliche Logik)
    """

    def __init__(self, root: tk.Tk, core: ElevatorCore, theme: Theme = DEFAULT_THEME) -> None:
        """Initialisiert die View und baut die UI auf."""
        self.root = root
        self.core = core
        self.theme = theme

        root.title("Fahrstuhl-Simulation")
        root.configure(bg=theme.bg)

        # ✨ Mindestgröße setzen, dynamisches Wachsen erlauben
        root.minsize(MIN_WIDTH, MIN_HEIGHT)
        root.resizable(True, True)

        # Optional: Startgröße (mindestens die Minima)
        root.geometry(f"{MIN_WIDTH}x{MIN_HEIGHT}")

        # Tracken, ob der User manuell resized (damit wir nicht dagegen „kämpfen“)
        self._autosizing = False
        self._user_resized = False
        root.bind("<Configure>", self._on_configure)

        # --- UI-Aufbau ---
        frame = tk.Frame(root, bg=theme.bg)
        frame.pack(padx=12, pady=12)

        # Linke Spalte: Innenpanel
        left = tk.Frame(frame, bg=theme.bg)
        left.grid(row=0, column=0, padx=12, sticky="n")

        self.inside_grid = tk.Frame(left, bg=theme.bg)
        self.inside_grid.pack()

        # Rechte Spalte: Außenpanel
        right = tk.Frame(frame, bg=theme.bg)
        right.grid(row=0, column=1, padx=12, sticky="n")

        # Button-Referenzen
        self.inside_btns: Dict[int, tk.Button] = {}
        self.out_up_btns: Dict[int, tk.Button] = {}
        self.out_down_btns: Dict[int, tk.Button] = {}

        # Panels + Statusbar
        self._build_inside_panel()
        self._add_separator(right)
        self._build_outside_panel(right)
        self._build_statusbar(root)

        # ⏲️ Nach dem Layout einmal auf die benötigte Größe „anpassen“
        #    (nur wenn größer als Mindestgröße; überschreibt User-Resize nicht)
        self.root.after(0, self._autosize_to_content)

    # ---- Autosize-Helpers ----------------------------------------------------

    def _on_configure(self, event) -> None:
        """Merkt sich, wenn das Fenster extern (User/OS/Layout) resized wurde."""
        if not self._autosizing:
            self._user_resized = True

    def _autosize_to_content(self, force: bool = False) -> None:
        """
        Passt die Fenstergröße an die tatsächlich angeforderte Größe an,
        aber nie kleiner als MIN_WIDTH x MIN_HEIGHT.
        Überschreibt User-Resizes nur, wenn force=True.
        """
        if self._user_resized and not force:
            return  # User hat schon eingegriffen → respektieren

        self.root.update_idletasks()  # Layout berechnen lassen
        req_w = self.root.winfo_reqwidth()
        req_h = self.root.winfo_reqheight()

        new_w = max(MIN_WIDTH, req_w)
        new_h = max(MIN_HEIGHT, req_h)

        self._autosizing = True
        try:
            self.root.geometry(f"{new_w}x{new_h}")
        finally:
            self._autosizing = False

    # ---- Builder: Innenpanel -------------------------------------------------

    def _build_inside_panel(self) -> None:
        """Erzeugt das Innenpanel (Stockwerkstasten) als Raster aus (even|odd)-Paaren.

        Layout-Idee:
        - Pro Paar zwei Spalten: linke Spalte „gerade“, rechte Spalte „ungerade“.
        - Paare werden in mehrere Spaltenblöcke verteilt (dynamisch nach Etagenzahl).
        - Unterste Zeile enthält „E | 1 | 2 | 3 | …“, oberste die höchsten Etagen.
        """
        n_floors = self.core.floors
        pairs_total = math.ceil(n_floors / 2)

        # Heuristik analog CTk: ~20 Etagen pro Zeile ⇒ bis zu 5 Paar-Spalten
        cols_pairs = max(1, min(5, math.ceil(n_floors / 20)))
        rows = math.ceil(pairs_total / cols_pairs)

        # Von unten nach oben aufbauen
        for r in range(rows):
            grid_row = rows - 1 - r
            for p in range(cols_pairs):
                pair_idx = r * cols_pairs + p
                even_floor = 2 * pair_idx
                if even_floor >= n_floors:
                    continue
                odd_floor = even_floor + 1

                # Linke Spalte des Paares: GERADER Floor (0 → "E")
                left_label = "E" if even_floor == 0 else str(even_floor)
                b_left = tk.Button(
                    self.inside_grid,
                    text=left_label,
                    width=INSIDE_BTN_WIDTH,
                    height=INSIDE_BTN_HEIGHT,
                    relief="raised",
                    bd=1,
                    highlightthickness=0,
                    bg=self.theme.btn_idle,
                    fg=self.theme.fg,
                    activebackground=self.theme.btn_idle,
                    command=lambda ff=even_floor: self._on_press_inside(ff),
                )
                b_left.grid(row=grid_row, column=2 * p + 0, padx=6, pady=6)
                self.inside_btns[even_floor] = b_left

                # Rechte Spalte des Paares: UNGERADER Floor (falls vorhanden)
                if odd_floor < n_floors:
                    right_label = "E" if odd_floor == 0 else str(odd_floor)
                    b_right = tk.Button(
                        self.inside_grid,
                        text=right_label,
                        width=INSIDE_BTN_WIDTH,
                        height=INSIDE_BTN_HEIGHT,
                        relief="raised",
                        bd=1,
                        highlightthickness=0,
                        bg=self.theme.btn_idle,
                        fg=self.theme.fg,
                        activebackground=self.theme.btn_idle,
                        command=lambda ff=odd_floor: self._on_press_inside(ff),
                    )
                    b_right.grid(row=grid_row, column=2 * p + 1, padx=6, pady=6)
                    self.inside_btns[odd_floor] = b_right

    # ---- Builder: Trennlinie -------------------------------------------------

    def _add_separator(self, parent: tk.Frame) -> None:
        """Vertikale Trennlinie zwischen Spalten einfügen (volle Spaltenhöhe)."""
        sep_color = getattr(self.theme, "sep", "#3a3a3a")
        sep = tk.Frame(parent, bg=sep_color, width=SEP_WIDTH)
        sep.pack(side="left", fill="y", padx=(8, 8), pady=0)
        # pack_propagate sorgt bei Frames in Tk standardmäßig nicht für Breitenänderung,
        # daher hier nicht notwendig.

    # ---- Builder: Außenpanel -------------------------------------------------

    def _build_outside_panel(self, parent: tk.Frame) -> None:
        """Erzeugt das Außenpanel (Up/Down-Buttons) in spaltenweiser Darstellung.

        Regeln:
        - 10 Etagen pro Spalte.
        - Höchste Etage steht oben, E(0) unten.
        - Kein UP-Button am obersten Stockwerk, kein DOWN am Erdgeschoss.
        """
        FLOORS_PER_COLUMN = 10

        n = self.core.floors
        num_cols = math.ceil(n / FLOORS_PER_COLUMN)

        self.panel_header = tk.Label(
            parent, text="FLOORS", fg=self.theme.fg, bg=self.theme.bg,
            font=("Helvetica", 24, "bold"))
        self.panel_header.pack(pady=8)

        self.out_up_btns.clear()
        self.out_down_btns.clear()

        for col in range(num_cols):
            # Spaltencontainer (eine „Leiste“ mit 10 Zeilen)
            col_frame = tk.Frame(parent, bg=self.theme.bg)
            col_frame.pack(side="left", padx=(0, 8), pady=0, fill="y")

            top_floor_in_col = n - 1 - col * FLOORS_PER_COLUMN
            bottom_floor_in_col = max(top_floor_in_col - (FLOORS_PER_COLUMN - 1), 0)

            for f in range(top_floor_in_col, bottom_floor_in_col - 1, -1):
                row = tk.Frame(col_frame, bg=self.theme.bg)
                row.pack(fill="x", pady=4)

                # Etagen-Label (E statt 0)
                tk.Label(
                    row,
                    text=("E" if f == 0 else f"{f}"),
                    width=OUTSIDE_BTN_WIDTH,
                    anchor="e",
                    fg=self.theme.fg,
                    bg=self.theme.bg,
                    font=("Helvetica", 12, "bold"),
                ).pack(side="left", padx=4)

                # UP-Button (nicht am obersten Stockwerk des Gebäudes)
                if f < n - 1:
                    up_btn = tk.Button(
                        row,
                        text="▲",
                        width=OUTSIDE_BTN_LABEL_WIDTH,
                        relief="raised",
                        bd=1,
                        highlightthickness=0,
                        bg=self.theme.btn_idle,
                        fg=self.theme.fg,
                        activebackground=self.theme.btn_idle,
                        command=lambda ff=f: self._on_press_out_up(ff),
                    )
                    up_btn.pack(side="left", padx=6)
                    self.out_up_btns[f] = up_btn
                else:
                    tk.Label(row, text=" ", width=OUTSIDE_BTN_LABEL_WIDTH, bg=self.theme.bg).pack(side="left", padx=6)

                # DOWN-Button (nicht am Erdgeschoss)
                if f > 0:
                    dn_btn = tk.Button(
                        row,
                        text="▼",
                        width=OUTSIDE_BTN_LABEL_WIDTH,
                        height=OUTSIDE_BTN_LABEL_HEIGHT,
                        relief="raised",
                        bd=1,
                        highlightthickness=0,
                        bg=self.theme.btn_idle,
                        fg=self.theme.fg,
                        activebackground=self.theme.btn_idle,
                        command=lambda ff=f: self._on_press_out_down(ff),
                    )
                    dn_btn.pack(side="left", padx=6)
                    self.out_down_btns[f] = dn_btn
                else:
                    tk.Label(row, text=" ", width=OUTSIDE_BTN_LABEL_WIDTH, height=OUTSIDE_BTN_LABEL_HEIGHT, bg=self.theme.bg).pack(side="left", padx=6)

            # Separator zwischen Spalten (außer nach der letzten)
            if col < num_cols - 1:
                self._add_separator(parent)

    # ---- Builder: Statusleiste ----------------------------------------------

    def _build_statusbar(self, root: tk.Tk) -> None:
        """Erzeugt die Statusleiste am unteren Rand (State/Pos/Progress)."""
        # Dünne Top-Border
        tk.Frame(root, bg=self.theme.sep, height=1).pack(side="bottom", fill="x")

        # Container
        self.status = tk.Frame(root, bg=self.theme.status_bg, height=44)
        self.status.pack(side="bottom", fill="x")
        self.status.pack_propagate(False)

        # Grid: 3 Zonen (links: State, mitte: Position, rechts: Timer)
        self.status.grid_columnconfigure(0, weight=1)
        self.status.grid_columnconfigure(1, weight=1)
        self.status.grid_columnconfigure(2, weight=1)

        # Links: State
        self.state_lbl = tk.Label(
            self.status, text="IDLE", fg=self.theme.status_fg, bg=self.theme.status_bg,
            font=("Helvetica", 13, "bold"), anchor="w")
        self.state_lbl.grid(row=0, column=0, sticky="w", padx=12, pady=(8, 2))

        # Mitte: aktuelle Position + Richtung groß
        self.pos_lbl = tk.Label(
            self.status, text="Etage 0 •", fg=self.theme.status_fg, bg=self.theme.status_bg,
            font=("Helvetica", 18, "bold"))
        self.pos_lbl.grid(row=0, column=1, sticky="n", padx=8, pady=(6, 2))

        # Rechts: Timer + (eigene) Progressbar
        timer_box = tk.Frame(self.status, bg=self.theme.status_bg)
        timer_box.grid(row=0, column=2, sticky="e", padx=12, pady=(6, 2))

        self.timer_lbl = tk.Label(timer_box, text="", fg=self.theme.status_dim, bg=self.theme.status_bg, font=("Helvetica", 12))
        self.timer_lbl.pack(side="top", anchor="e")

        # Canvas-basierte Progressbar, damit Farben steuerbar sind
        self.wait_canvas = tk.Canvas(
            timer_box, width=PROG_WIDTH, height=PROG_HEIGHT,
            highlightthickness=0, bd=0, bg=self.theme.status_bg
        )
        # Track zeichnen (Hintergrund)
        self.wait_canvas.create_rectangle(0, 0, PROG_WIDTH, PROG_HEIGHT, fill=self.theme.status_track, width=0)
        # Füllung (wird in render() in Breite angepasst)
        self._wait_fill = self.wait_canvas.create_rectangle(0, 0, 0, PROG_HEIGHT, fill=self.theme.status_progress, width=0)
        self.wait_canvas.pack(side="top", anchor="e", pady=(4, 6))

    # ---- Eingaben ------------------------------------------------------------

    def _on_press_inside(self, f: int) -> None:
        """Weiterleitung: Innen-Button → Core."""
        self.core.press_inside(f)

    def _on_press_out_up(self, f: int) -> None:
        """Weiterleitung: Außen-Button „UP“ → Core."""
        self.core.press_outside_up(f)

    def _on_press_out_down(self, f: int) -> None:
        """Weiterleitung: Außen-Button „DOWN“ → Core."""
        self.core.press_outside_down(f)

    # ---- Rendering -----------------------------------------------------------

    def render(self, s: Snapshot) -> None:
        """Aktualisiert die UI anhand des übergebenen Snapshots."""
        dir_symbol = {Direction.UP: "↑", Direction.DOWN: "↓", Direction.NONE: "•"}[s.direction]
        state_txt = {
            State.IDLE: "IDLE",
            State.WAITING: f"WAIT {s.wait_remaining:.1f}s",
            State.MOVING_UP: "MOVING UP",
            State.MOVING_DOWN: "MOVING DOWN",
            State.DOORS_OPEN: "DOOR OPEN",
            State.DOORS_CLOSING: "DOOR CLOSE",
        }[s.state]

        # Statusleiste aktualisieren
        self.state_lbl.configure(text=f"State: {state_txt}")
        self.pos_lbl.configure(text=f"Etage {s.current} {dir_symbol}")

        base = self.core.t.base_wait
        if s.state == State.WAITING and base > 1e-9:
            p = max(0.0, min(1.0, s.wait_remaining / base))
            self.timer_lbl.configure(text=f"{s.wait_remaining:.1f}s")
            self._set_progress(p)
        else:
            self.timer_lbl.configure(text="")
            self._set_progress(0.0)

        # Innen-Buttons: aktueller Floor > gesetztes Ziel > idle (Textfarbe je nach Helligkeit)
        for f, btn in self.inside_btns.items():
            if f == s.current:
                bg = self.theme.btn_current
                fg = self.theme.fg
            elif f in s.inside:
                bg = self.theme.btn_inside
                fg = self.theme.text_on_light
            else:
                bg = self.theme.btn_idle
                fg = self.theme.fg
            btn.configure(bg=bg, activebackground=bg, fg=fg)

        # Außen-Buttons: Up/Down-Anforderungen farblich hervorheben;
        # Textfarbe bei Down aktiv auf „text_on_light“, bei Up normal.
        for f, btn in self.out_up_btns.items():
            bg = self.theme.btn_out_up if f in s.up else self.theme.btn_idle
            btn.configure(bg=bg, activebackground=bg, fg=self.theme.fg)

        for f, btn in self.out_down_btns.items():
            active = (f in s.down)
            bg = self.theme.btn_out_down if active else self.theme.btn_idle
            fg = self.theme.text_on_light if active else self.theme.fg
            btn.configure(bg=bg, activebackground=bg, fg=fg)

    # ---- Helpers -------------------------------------------------------------

    def _set_progress(self, p: float) -> None:
        """Setzt die Breite der Progress-Füllung (0.0 .. 1.0)."""
        w = max(0, min(PROG_WIDTH, int(PROG_WIDTH * p)))
        self.wait_canvas.coords(self._wait_fill, 0, 0, w, PROG_HEIGHT)
