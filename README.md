# Elevator – Fahrstuhl-Simulation (Tk/CTk)

Eine zustandsorientierte Fahrstuhl-Simulation mit klar getrennten Schichten (**Core/FSM**, **Presenter**, **UI (Tk / CustomTkinter)**). Ziel: wartbarer Code, deterministische Tests, hübsche UI.

## 🚀 Schnellstart

### Mit **uv** (empfohlen)
1) **uv** installieren: https://docs.astral.sh/uv/
2) Abhängigkeiten anhand des Lockfiles installieren:
```bash
uv sync --locked
```
3) Starten:
```bash
# Entry-Point (falls paketiert):
uv run elevator

# Immer verfügbar (modulbasiert):
uv run -m ..app
```

> Falls dein Entry-Point nicht erscheint, nutze den Modulstart (`uv run -m ..app`) – der funktioniert unabhängig von Packaging/Entry-Points.

### Ohne uv (nur pip)
```bash
python -m venv .venv
. .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
pip install -e .
elevator                    # oder: python -m ..app
```

> Eine `requirements.txt`, die exakt zu deinem Lock passt, kannst du mit `uv export --locked --format requirements.txt -o requirements.txt` erzeugen.

---

## 🧰 CLI-Optionen (Auszug)

Die App akzeptiert u. a. folgende Parameter (Beispiele):

```bash
uv run -m ..app   --floors 20   --speed 1.0   --door 1.0   --wait 3.0   --sim 1.0   --log INFO
```

- `--floors`  Anzahl Etagen (2–99)  
- `--speed`   Fahrzeit pro Etage in Sekunden  
- `--door`    Tür-Öffnen/-Schließen je in Sekunden  
- `--wait`    Wartezeit im Stand vor Abfahrt  
- `--sim`     Simulations-Multiplikator (z. B. `0.2` für 5× schneller)  
- `--log`     Log-Level (`DEBUG|INFO|WARNING|...`)

> Die UI-Variante wird im Code entschieden (CTk/Tk). Beide Views existieren:
> `elevator/ui_ctk.py` (CustomTkinter) und `elevator/ui_tk.py` (Tkinter).

---

## 🏗️ Architektur (FSM)

```mermaid
stateDiagram-v2
    [*] --> IDLE
    IDLE --> WAITING: NEW_REQ
    WAITING --> IDLE: CANCEL (keine Requests)
    WAITING --> MOVING_UP: WAIT_TIMER + target>cur
    WAITING --> MOVING_DOWN: WAIT_TIMER + target<cur
    WAITING --> DOORS_OPEN: WAIT_TIMER + target==cur
    MOVING_UP --> MOVING_UP: ARRIVED + weiter nach oben
    MOVING_UP --> WAITING: ARRIVED + Richtung flip
    MOVING_UP --> DOORS_OPEN: ARRIVED + stop
    MOVING_DOWN --> MOVING_DOWN: ARRIVED + weiter nach unten
    MOVING_DOWN --> WAITING: ARRIVED + Richtung flip
    MOVING_DOWN --> DOORS_OPEN: ARRIVED + stop
    DOORS_OPEN --> DOORS_CLOSING: DOOR_TIMER
    DOORS_CLOSING --> WAITING: DOOR_TIMER
    DOORS_CLOSING --> IDLE: DOOR_TIMER (keine Requests)
```

**Prioritäten & Tiebreaker**

- Innenziele **>** Außenanforderungen.  
- Gleichstand in beide Richtungen: **nächstgelegene Distanz**, bei Gleichheit `PREFER_UP_ON_TIE`.  
- Während Bewegung: Inside-Requests werden **hinzugefügt**, aber **kein Timer-Reset/Cancel**.

---

## 📦 Schichten & Module

- **Core (`elevator/core.py`)**  
  Reine Logik, UI-frei. Finite State Machine mit Transition-Tabelle.  
  Öffentliche API:
  ```python
  press_inside(floor: int) -> None
  press_outside_up(floor: int) -> None
  press_outside_down(floor: int) -> None
  tick() -> None
  snapshot -> Snapshot  # aktueller Zustand für die UI
  ```

- **FSM-Typen (`elevator/fsm.py`)**  
  `State`, `Direction`, `Event`.

- **Requests (`elevator/requests.py`)**  
  `RequestStore` kapselt Innen/Außen-Queues (add/toggle/clear + Queries).

- **Timer (`elevator/timers.py`)**  
  `PhaseTimer` für Warte-, Tür- und Bewegungsphasen.

- **Scheduler (`elevator/scheduler.py`)**  
  - `TkScheduler`: nutzt `.after(...)` für UI-Thread  
  - `TestScheduler`: deterministisch für Unit-Tests

- **Presenter (`elevator/presenter.py`)**  
  Pollt den Core deterministisch und ruft die View **nur bei Änderungen**.

- **UI**  
  - `ui_ctk.py`: CustomTkinter-View (runde Buttons, Statusleiste, Spalten-Separatoren)  
  - `ui_tk.py`: klassische Tkinter-View (Feature-Parität soweit möglich)  
  - `themes.py`: zentrales Farbschema/Theme

- **Konfiguration (`elevator/config.py`)**  
  `Timing` (per_floor, door_phase, base_wait, sim_mul) und Grenzen/Defaults.

---

## 🎨 UI-Details

- **Innenpanel**: Raster aus (gerade|ungerade)-Paaren; Anzeige von „E“ statt „0“.  
- **Außenpanel**: Spalten zu je 10 Etagen mit Separatoren; Up/Down-Buttons pro Etage.  
- **Statusleiste**: State-Text, Positionsanzeige, Progressbar (Wartezeit).  
- **Theming**: zentrales Palette in `themes.py` (Dracula-inspiriert).

> Tkinter bietet keine runden Ecken/Border-Breiten wie CustomTkinter.  
> Die Tk-View bildet die Funktionalität farblich/strukturell nach.

---

## ✅ Tests

Mit **pytest** (über `uv`):

```bash
uv sync --locked --extra dev
uv run -m pytest -q
```

Deterministisch dank `TestScheduler` und `tick()`-Polling. Beispieltests (Szenarien, Tiebreaker, Warte-Discount) liegen unter `elevator/tests/`.

**Hinweis zu Pytest-Warnungen:**  
Falls `TestScheduler` als Testklasse eingesammelt wurde, setze in `scheduler.py`:
```python
TestScheduler.__test__ = False  # pytest: nicht sammeln
```

---

## 📏 Code-Qualität (optional)

Empfohlene Tools:
- **radon/xenon** (Cyclomatic Complexity, MI)
- **flake8** + `flake8-mccabe` / `flake8-cognitive-complexity`
- **pylint`

Beispiel:
```bash
radon cc -s -a elevator/
radon mi -s elevator/
pytest -q
```

---

## 🛠️ Packaging-Hinweise (uv)

- Entry-Point ist in `[project.scripts]` als `elevator = "..app:main"` definiert.  
- Wenn dein Projekt nicht paketiert ist (kein Build-Backend), kann `uv` Entry-Points überspringen. Modulstart (`uv run -m ..app`) funktioniert immer.
- Für striktes Lock-Installieren verwende `uv sync --locked`.  
- `requirements.txt` aus dem Lock:
  ```bash
  uv export --locked --format requirements.txt -o requirements.txt
  uv export --locked --format requirements.txt --extra dev -o requirements-dev.txt
  ```

Viel Spaß beim Simulieren! 🎢
