"""CustomTkinter-View für die Fahrstuhlsimulation.

Dieses Modul enthält die konkrete UI-Schicht auf Basis von `customtkinter`.
Es rendert:
- das Innenpanel (Stockwerkstasten) in dynamischem Raster (gerade|ungerade-Paare),
- das Außenpanel (Up/Down je Etage) in Spalten zu je 10 Etagen inkl. Trennlinien,
- eine Statusleiste mit State, Position und Warte-Progress.

Wichtig:
- Keine Logik/Side-Effects außerhalb von UI: Eingaben leiten nur an `ElevatorCore` weiter.
- Fenstergröße: Mindestgröße (minsize) + optionaler Auto-Resize auf benötigte Größe.
"""

from __future__ import annotations
from typing import Dict
import customtkinter as ctk
import math

from ..fsm.fsm import State, Direction
from ..ui.themes import Theme, DEFAULT_THEME
from ..core.core import Snapshot, ElevatorCore


# Globale Dimensionen (nur UI; hat keinen Einfluss auf Logik)
MIN_HEIGHT = 600
MIN_WIDTH = 450

INSIDE_BTN_SIZE = 60
OUTSIDE_BTN_SIZE = 40
INSIDE_RADIUS = 12
OUTSIDE_RADIUS = 10
INSIDE_BORDER = 4
OUTSIDE_BORDER = 3

SEP_WIDTH = 2


class CtkView:
    """Konkrete customtkinter-Ansicht.

    Verantwortlichkeiten:
    - Aufbau und Layout der UI-Elemente (Innen-/Außenpanel, Statusbar)
    - Weiterleitung von Button-Klicks an den Core (`press_*`)
    - Reines Rendern eines `Snapshot` (keine zusätzliche Logik)
    """

    def __init__(self, root: ctk.CTk, core: ElevatorCore, theme: Theme = DEFAULT_THEME) -> None:
        """Initialisiert die View und baut die UI auf.

        Hinweise:
        - Setzt Mindestgröße und erlaubt freies Resizing.
        - Startet keinen eigenen Timer; der Presenter ruft `render(...)` bei Änderungen.
        """
        self.root = root
        self.core = core
        self.theme = theme

        ctk.set_appearance_mode("system")
        ctk.set_default_color_theme("blue")

        root.title("Fahrstuhl-Simulation")
        root.configure(fg_color=theme.bg)

        # ✨ Mindestgröße setzen, dynamisches Wachsen erlauben
        root.minsize(MIN_WIDTH, MIN_HEIGHT)
        root.resizable(True, True)

        # Optional: Startgröße (mindestens die Minima)
        root.geometry(f"{MIN_WIDTH}x{MIN_HEIGHT}")

        # Tracken, ob der User manuell resized (damit wir nicht dagegen „kämpfen“)
        self._autosizing = False
        self._user_resized = False
        root.bind("<Configure>", self._on_configure)

        # --- dein UI-Aufbau ---
        frame = ctk.CTkFrame(root, fg_color=theme.bg, corner_radius=16)
        frame.pack(padx=12, pady=12)

        left = ctk.CTkFrame(frame, fg_color=theme.bg)
        left.grid(row=0, column=0, padx=12)

        self.inside_grid = ctk.CTkFrame(left, fg_color=theme.bg)
        self.inside_grid.pack()

        right = ctk.CTkFrame(frame, fg_color=theme.bg)
        right.grid(row=0, column=1, padx=12)

        self.inside_btns: Dict[int, ctk.CTkButton] = {}
        self.out_up_btns: Dict[int, ctk.CTkButton] = {}
        self.out_down_btns: Dict[int, ctk.CTkButton] = {}

        self._build_inside_panel()
        self._add_separator(right)
        self._build_outside_panel(right)
        self._build_statusbar(root)

        # ⏲️ Nach dem Layout einmal auf die benötigte Größe „anpassen“
        #    (nur wenn größer als Mindestgröße; überschreibt User-Resize nicht)
        self.root.after(0, self._autosize_to_content)

    # ---- Autosize-Helpers ----------------------------------------------------

    def _on_configure(self, event) -> None:
        """Event-Handler: merkt sich, wenn das Fenster extern (User/OS) resized wurde."""
        # Jeder externe Resize (User/OS/Layout) feuert Configure.
        # Wenn wir nicht gerade selbst `geometry()` setzen, merken wir: User hat resized.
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

    # Builder
    def _build_inside_panel(self) -> None:
        """Erzeugt das Innenpanel (Stockwerkstasten) als Raster aus (even|odd)-Paaren.

        Layout-Idee:
        - Pro Paar zwei Spalten: linke Spalte „gerade“, rechte Spalte „ungerade“.
        - Paare werden in mehrere Spaltenblöcke verteilt (dynamisch nach Etagenzahl).
        - Unterste Zeile enthält „E | 1 | 2 | 3 | …“, oberste die höchsten Etagen.
        """
        # Wie viele (even|odd)-Pärchen pro Zeile? -> dynamisch nach Etagenzahl
        # Beispiel: 10 Floors -> 1 Paar (2 Spalten)
        #           99 Floors -> 5 Paare (10 Spalten)
        n_floors = self.core.floors
        pairs_total = math.ceil(n_floors / 2)

        # Heuristik: ~20 Etagen pro Zeile ⇒ 1 Paar je 2 Etagen
        cols_pairs = max(1, min(5, math.ceil(n_floors / 20)))
        # Optional: Konstante statt Heuristik -> z.B. cols_pairs = 5

        rows = math.ceil(pairs_total / cols_pairs)

        # Von unten nach oben aufbauen: r=0 ist unterste Zeile (E,1,2,3,...),
        # grid_row spiegelt das nach oben.
        for r in range(rows):
            grid_row = rows - 1 - r
            for p in range(cols_pairs):
                pair_idx = r * cols_pairs + p
                even_floor = 2 * pair_idx
                if even_floor >= n_floors:
                    # kein Button mehr in diesem Slot
                    continue

                odd_floor = even_floor + 1

                # Linke Spalte des Paares: GERADER Floor
                left_label = "E" if even_floor == 0 else str(even_floor)
                b_left = ctk.CTkButton(
                    self.inside_grid,
                    text=left_label,
                    width=INSIDE_BTN_SIZE,
                    height=INSIDE_BTN_SIZE,
                    corner_radius=INSIDE_RADIUS,  # Kreis
                    border_width=INSIDE_BORDER,
                    fg_color=self.theme.btn_idle,
                    hover_color=self.theme.btn_hover,
                    text_color=self.theme.fg,
                    font=("Helvetica", 14, "bold"),
                    command=lambda ff=even_floor: self._on_press_inside(ff),
                )
                b_left.grid(row=grid_row, column=2 * p + 0, padx=6, pady=6)
                self.inside_btns[even_floor] = b_left

                # Rechte Spalte des Paares: UNGERADER Floor (falls vorhanden)
                if odd_floor < n_floors:
                    right_label = "E" if odd_floor == 0 else str(odd_floor)
                    b_right = ctk.CTkButton(
                        self.inside_grid,
                        text=right_label,
                        width=INSIDE_BTN_SIZE,
                        height=INSIDE_BTN_SIZE,
                        corner_radius=INSIDE_RADIUS,
                        border_width=INSIDE_BORDER,
                        fg_color=self.theme.btn_idle,
                        hover_color=self.theme.btn_hover,
                        text_color=self.theme.fg,
                        font=("Helvetica", 14, "bold"),
                        command=lambda ff=odd_floor: self._on_press_inside(ff),
                    )
                    b_right.grid(row=grid_row, column=2 * p + 1, padx=6, pady=6)
                    self.inside_btns[odd_floor] = b_right

    def _add_separator(self, parent: ctk.CTkFrame) -> None:
        """Vertikale Trennlinie zwischen Spalten einfügen (voller Spaltenhöhe)."""
        sep_color = getattr(self.theme, "sep", "#3a3a3a")
        sep = ctk.CTkFrame(parent, fg_color=sep_color, width=SEP_WIDTH, corner_radius=0)
        # fill="y" streckt in der Höhe, pack_propagate(False) hält die Breite fix
        sep.pack(side="left", fill="y", padx=(8, 8), pady=0)
        try:
            sep.pack_propagate(False)
        except Exception:
            # sollte mit CTkFrame klappen; falls nicht, ignorieren
            pass

    def _build_outside_panel(self, parent: ctk.CTkFrame) -> None:
        """Erzeugt das Außenpanel (Up/Down-Buttons) in spaltenweiser Darstellung.

        Regeln:
        - 10 Etagen pro Spalte (FLOORS_PER_COLUMN).
        - Höchste Etage steht oben, E(0) unten.
        - Kein UP-Button am obersten Stockwerk, kein DOWN am Erdgeschoss.
        """
        FLOORS_PER_COLUMN = 10

        n = self.core.floors
        num_cols = math.ceil(n / FLOORS_PER_COLUMN)

        self.panel_header = ctk.CTkLabel(
            parent, text="FLOORS", text_color=self.theme.status_fg,
            font=("Helvetica", 24, "bold"), anchor="n")
        self.panel_header.pack(pady=8)

        self.out_up_btns.clear()
        self.out_down_btns.clear()

        for col in range(num_cols):
            # Spaltencontainer (eine „Leiste“ mit 10 Zeilen)
            col_frame = ctk.CTkFrame(parent, fg_color=self.theme.bg)
            col_frame.pack(side="left", padx=(0, 8), pady=0, fill="y")

            top_floor_in_col = n - 1 - col * FLOORS_PER_COLUMN
            bottom_floor_in_col = max(top_floor_in_col - (FLOORS_PER_COLUMN - 1), 0)

            for f in range(top_floor_in_col, bottom_floor_in_col - 1, -1):
                row = ctk.CTkFrame(col_frame, fg_color=self.theme.bg)
                row.pack(fill="x", pady=4)

                # Etagen-Label (E statt 0)
                ctk.CTkLabel(
                    row,
                    text=("E" if f == 0 else f"{f}"),
                    width=28,
                    anchor="e",
                    text_color=self.theme.fg,
                    font=("Helvetica", 12, "bold"),
                ).pack(side="left", padx=4)

                # UP-Button (nicht am obersten Stockwerk des Gebäudes)
                if f < n - 1:
                    up_btn = ctk.CTkButton(
                        row,
                        text="▲",
                        width=OUTSIDE_BTN_SIZE,
                        height=OUTSIDE_BTN_SIZE,
                        corner_radius=OUTSIDE_RADIUS,
                        border_width=OUTSIDE_BORDER,
                        fg_color=self.theme.btn_idle,
                        hover_color=self.theme.btn_idle,
                        text_color=self.theme.fg,
                        font=("Helvetica", 14, "bold"),
                        command=lambda ff=f: self._on_press_out_up(ff),
                    )
                    up_btn.pack(side="left", padx=6)
                    self.out_up_btns[f] = up_btn
                else:
                    ctk.CTkLabel(row, text=" ", width=OUTSIDE_BTN_SIZE).pack(side="left", padx=6)

                # DOWN-Button (nicht am Erdgeschoss)
                if f > 0:
                    dn_btn = ctk.CTkButton(
                        row,
                        text="▼",
                        width=OUTSIDE_BTN_SIZE,
                        height=OUTSIDE_BTN_SIZE,
                        corner_radius=OUTSIDE_RADIUS,
                        border_width=OUTSIDE_BORDER,
                        fg_color=self.theme.btn_idle,
                        hover_color=self.theme.btn_idle,
                        text_color=self.theme.fg,
                        font=("Helvetica", 14, "bold"),
                        command=lambda ff=f: self._on_press_out_down(ff),
                    )
                    dn_btn.pack(side="left", padx=6)
                    self.out_down_btns[f] = dn_btn
                else:
                    ctk.CTkLabel(row, text=" ", width=OUTSIDE_BTN_SIZE).pack(side="left", padx=6)

            # Separator zwischen Spalten (außer nach der letzten)
            if col < num_cols - 1:
                self._add_separator(parent)

    def _build_statusbar(self, root: ctk.CTk) -> None:
        """Erzeugt die Statusleiste am unteren Rand (State/Pos/Progress)."""
        # Container
        self.status = ctk.CTkFrame(root, fg_color=self.theme.status_bg, corner_radius=0, height=44)
        ctk.CTkFrame(root, fg_color=self.theme.sep, height=1).pack(side="bottom", fill="x")
        self.status.pack(side="bottom", fill="x")
        try:
            self.status.pack_propagate(False)
        except Exception:
            pass

        # Grid: 3 Zonen (links: State, mitte: Position, rechts: Timer)
        self.status.grid_columnconfigure(0, weight=1)
        self.status.grid_columnconfigure(1, weight=1)
        self.status.grid_columnconfigure(2, weight=1)

        # Links: State
        self.state_lbl = ctk.CTkLabel(
            self.status, text="IDLE", text_color=self.theme.status_fg,
            font=("Helvetica", 13, "bold"), anchor="w")
        self.state_lbl.grid(row=0, column=0, sticky="w", padx=12, pady=(8, 2))

        # Mitte: aktuelle Position + Richtung groß
        self.pos_lbl = ctk.CTkLabel(
            self.status, text="Etage 0 •", text_color=self.theme.status_fg,
            font=("Helvetica", 18, "bold"))
        self.pos_lbl.grid(row=0, column=1, sticky="n", padx=8, pady=(6, 2))

        # Rechts: Timer + Progressbar
        timer_box = ctk.CTkFrame(self.status, fg_color="transparent")
        timer_box.grid(row=0, column=2, sticky="e", padx=12, pady=(6, 2))

        self.timer_lbl = ctk.CTkLabel(timer_box, text="", text_color=self.theme.status_dim, font=("Helvetica", 12))
        self.timer_lbl.pack(side="top", anchor="e")

        self.wait_bar = ctk.CTkProgressBar(
            timer_box, width=180, height=10, corner_radius=5,
            fg_color=self.theme.status_track, progress_color=self.theme.status_progress)
        self.wait_bar.set(0.0)
        self.wait_bar.pack(side="top", anchor="e", pady=(4, 6))

    # Eingaben
    def _on_press_inside(self, f: int) -> None:
        """Weiterleitung: Innen-Button → Core."""
        self.core.press_inside(f)
    def _on_press_out_up(self, f: int) -> None:
        """Weiterleitung: Außen-Button „UP“ → Core."""
        self.core.press_outside_up(f)
    def _on_press_out_down(self, f: int) -> None:
        """Weiterleitung: Außen-Button „DOWN“ → Core."""
        self.core.press_outside_down(f)

    # Rendering
    def render(self, s: Snapshot) -> None:
        """Aktualisiert die UI anhand des übergebenen Snapshots.

        Hinweis: Keine Caching-Optimierung nötig; der Presenter ruft
        diese Methode nur auf, wenn sich der Snapshot geändert hat.
        """
        dir_symbol = {Direction.UP: "↑", Direction.DOWN: "↓", Direction.NONE: "•"}[s.direction]
        state_txt = {
            State.IDLE: "IDLE",
            State.WAITING: f"WAIT {s.wait_remaining:.1f}s",
            State.MOVING_UP: "MOVING UP",
            State.MOVING_DOWN: "MOVING DOWN",
            State.DOORS_OPEN: "DOOR OPEN",
            State.DOORS_CLOSING: "DOOR CLOSE",
        }[s.state]

        self.state_lbl.configure(text=f"State: {state_txt}")
        self.pos_lbl.configure(text=f"Etage {s.current} {dir_symbol}")

        base = self.core.t.base_wait
        if s.state == State.WAITING and base > 1e-9:
            p = max(0.0, min(1.0, s.wait_remaining / base))
            self.wait_bar.set(p)
            self.timer_lbl.configure(text=f"{s.wait_remaining:.1f}s")
        else:
            self.wait_bar.set(0.0)
            self.timer_lbl.configure(text="")

        for f, btn in self.inside_btns.items():
            if f == s.current:
                bg = self.theme.btn_current
                txt = self.theme.fg
            elif f in s.inside:
                bg = self.theme.btn_inside
                txt = self.theme.text_on_light  # HIER: Text anpassen, wenn gedrückt
            else:
                bg = self.theme.btn_idle
                txt = self.theme.fg
            btn.configure(fg_color=bg, hover_color=self.theme.btn_hover, text_color=txt)

        for f, btn in self.out_up_btns.items():
            bg = self.theme.btn_out_up if f in s.up else self.theme.btn_idle
            # Up-Text bleibt normal (gewünscht war nur Down)
            btn.configure(fg_color=bg, hover_color=self.theme.btn_hover, text_color=self.theme.fg)

        for f, btn in self.out_down_btns.items():
            active = (f in s.down)
            bg = self.theme.btn_out_down if active else self.theme.btn_idle
            txt = self.theme.text_on_light if active else self.theme.fg  # HIER: Text anpassen
            btn.configure(fg_color=bg, hover_color=self.theme.btn_hover, text_color=txt)
