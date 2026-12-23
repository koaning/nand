# nand

Interactive widgets for teaching how a computer works, from a single NAND gate up to a working processor.

This repository is a demo of [Marimo Studio](https://marimo.io) and interactive Python widgets ([anywidget](https://anywidget.dev)) used together to build a course. Instead of handing students a raw notebook of cells, each chapter is a marimo notebook wrapped in a custom Studio view with a code editor, live grading table, and clickable circuit diagram, all running inside the browser.

You can try the live book at [koaning.github.io/nand](https://koaning.github.io/nand/).

![Interactive Xor level showing the code editor, live truth table, and clickable circuit diagram](shots/book/v2_06_xor_solved.png)

## What the widgets do

Everything in this repository sits on top of one Python package (`src/nand/`) and three interactive widgets:

- **Circuit viewer (`ChipView`, `src/nand/widget.py`).** Draws any chip as a clickable diagram. Students flip input pins, watch signals travel along wires, step a clock, and click any blue sub-chip to zoom inside it.
- **Level editor and grader (`Editor`, `Level`, `Saved`, `src/nand/levels.py`).** A small Python editor that autocompletes only the parts unlocked so far. As a student edits a chip, the truth table or timing trace updates row by row, and their code is saved in the browser.
- **Seven-segment display (`SevenSegment`, `src/nand/display.py`).** Lights up digits driven by real simulated wires, registers, or a memory-mapped screen so students can watch assembly programs produce visible output.

![ChipView showing an interactive Xor circuit and its truth table](shots/01_xor.png)

![Seven-segment display running a Fibonacci program in assembly](shots/09_screen_playing.png)

## How this repository is organized

The main entry point is the interactive book in `book/`, built with Marimo Studio. Alongside it are a self-hosted course wrapper and the earlier standalone notebooks that cover the rest of the syllabus.

```
src/nand/  (circuit simulator + interactive widgets)
  ├── book/ + book/studio/            Interactive book in Marimo Studio (main entry point, 4 of 9 chapters)
  │     └── course/                   Same Studio book + student accounts and a teacher dashboard
  └── 01_gates.py ... 09_display.py   9 exploratory notebooks (01-03 have Studio views; 04-09 in flight)
```

### 1. The interactive book (`book/` and `book/studio/`)

This is the centerpiece of the repo. Each chapter is a marimo notebook paired with a custom Marimo Studio view (`book/studio/<chapter>/play/`) that arranges the notebook's widgets into a playable lesson. Students write each chip themselves in `Editor`, get live row-by-row feedback from `Level`, and inspect their circuit with `ChipView`.

Four of the nine chapters are playable so far:

1. `book/gates.py` (Not, And, Or, Xor)
2. `book/mux.py` (Mux, DMux, and 16-bit buses)
3. `book/alu.py` (Adders and the ALU)
4. `book/memory.py` (Registers, RAM, and a program counter)

Chapters 5 through 9 (instructions, CPU, assembler, stack, display) are listed on the contents page as upcoming. `scripts/build_book.py` merges every ready chapter into one static single-page WebAssembly site. Python runs inside the student's browser, so nothing needs to be installed, and progress stays in `localStorage`.

### 2. The hosted course (`course/` and `scripts/launch_course.py`)

The course is the exact same Studio book, plus accounts. It adds one script (`course/account.js`) and runs on [PocketBase](https://pocketbase.io), a single binary that handles the web server, sign-in, and SQLite database. Students can sign in to keep their progress across devices, and an educator gets an admin dashboard at `/_/` listing students and completed chapters.

### 3. The 9 exploratory notebooks (`01_gates.py` to `09_display.py`)

These notebooks came first and cover the full nine-chapter syllabus, including the later topics (instructions, CPU, assembler, stack language, and seven-segment display) that do not have chapters in `book/` yet.

Each notebook already has working chip definitions alongside prose, checks, and live widgets to click around in. They are useful for lectures, demos, or looking ahead, and they are a separate track from `book/` (the book build does not read them).

The first three notebooks (`01_gates.py`, `02_mux_and_buses.py`, and `03_alu.py`) have their own Marimo Studio views under `studio/` with interactive "fix the bug" exercises (an editable wiring box, live unit tests, and a live circuit diagram below).

> **Note:** The remaining notebooks (`04_memory.py` through `09_display.py`) are still in flight. They run as standard marimo notebooks today, and do not have Studio views yet.

## Try it locally

You need [uv](https://docs.astral.sh/uv/) installed. `marimo-studio` is already part of the project environment, so opening a chapter in `book/` or any of the first three notebooks launches its custom Studio view directly:

```sh
uv run marimo edit book/gates.py
uv run marimo edit 01_gates.py
```

You can open the other Studio book chapters (`book/mux.py`, `book/alu.py`, `book/memory.py`) or Studio notebooks (`02_mux_and_buses.py`, `03_alu.py`) the same way, or run `uv run marimo edit` to browse all nine exploratory notebooks.

If you do not have Rust (`cargo`) installed on your machine, add `--no-group native` to run on the pure-Python simulator instead:

```sh
uv run --no-group native marimo edit book/gates.py
```

## Run a course for your own class

To host the interactive book with student accounts on a laptop or small VM, you only need Python 3:

```sh
git clone https://github.com/koaning/nand && cd nand
python3 scripts/launch_course.py                    # serves the course on port 8000
python3 scripts/launch_course.py admin you@example.com a-long-password
```

The first command downloads PocketBase and a copy of the published book, adds the sign-in script, and starts the server. Restarting it later pulls any updates from the published book automatically. The second command creates your admin account for the dashboard at `/_/`.

A few practical notes for running a class:

- **Backups.** Everything the course stores lives in `course/pb_data/` (a SQLite database). Copy that folder to back up or move the course.
- **Closed groups.** By default, anyone with the link can sign up. To restrict access, turn off sign-ups in the dashboard under Collections > users > API rules > Create, and add students yourself.
- **Grading.** Levels are checked inside the student's browser, so saved progress is a bookmark, not tamper-proof grading.
- **Password resets and HTTPS.** Email resets require an SMTP server under Settings in the dashboard. Put HTTPS in front of port 8000 before students type passwords over the internet.

## Technical details

For the optional Rust simulation backend, benchmarks, WebAssembly/Pyodide builds, and automated Playwright checks, see [DEVELOPMENT.md](DEVELOPMENT.md).
