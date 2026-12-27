<p align="center">
  <img src="docs/images/title.png" alt="TR Challenges - main menu" width="420">
</p>

<h1 align="center">TR Challenges</h1>

<p align="center">
  <a href="../../releases/latest"><b>⬇ Download the latest version</b></a>
</p>

**Stream challenge games for Tomb Raider.** Play Bingo, Ascend, Summit and Rush with 360+ ready-made tasks across TR1–TR5, built for streaming with OBS and controlled entirely from the numpad while your game stays in focus.

> More games are coming in the future (**Dronex**, a card game, is in development).

---

## Installation

1. Install **Python 3** from [python.org](https://www.python.org/downloads/). During setup, tick **"Add Python to PATH"**.
2. Download the latest version from **[Releases](../../releases)** and extract it.
3. Double-click **`install.bat`** once. It installs the `keyboard` package, which makes the global numpad hotkeys work.
4. Double-click **`run.bat`** to start the app.
5. In OBS, add a **Window Capture** source and pick the **"Game Hub"** window.

> If your game runs as Administrator, run the app as Administrator too, or the hotkeys won't reach it.

---

## Game modes

| Mode | Goal |
|---|---|
| **Bingo** | Complete a full row, column or diagonal (3×3 up to 10×10). Hit several lines at once for a **Dual**, **Triple** or **Quad Bingo**. |
| **Ascend** | Start at the bottom and climb to the top. Completing a task unlocks the tiles next to it. |
| **Summit** | Ascend in a pyramid shape: fewer options on every floor up. Reach the flag at the top. |
| **Rush** | Race the clock. Pick one of three tasks, complete it, get three new ones. Set the time (0:30–6:00) and the number of goals. |

The full rules are in the app: **main menu → Rulebook**.

---

## Screenshots

<p align="center"><img src="docs/images/title.png" width="100%"><br><sub>Main title: welcome to the game!</sub></p>
<p align="center"><img src="docs/images/options.png" width="100%"><br><sub>Game setup: size, difficulties and tags</sub></p>
<p align="center"><img src="docs/images/bingo.png" width="100%"><br><sub>Bingo: sample grid with the notes panel</sub></p>
<p align="center"><img src="docs/images/ascend.png" width="100%"><br><sub>Ascend: the start</sub></p>
<p align="center"><img src="docs/images/ascend2.png" width="100%"><br><sub>Ascend, a few floors up</sub></p>
<p align="center"><img src="docs/images/summit.png" width="100%"><br><sub>Summit: the pyramid</sub></p>
<p align="center"><img src="docs/images/summit2.png" width="100%"><br><sub>Summit, a few floors up</sub></p>
<p align="center"><img src="docs/images/rush.png" width="100%"><br><sub>Rush: pick one of three tasks</sub></p>
<p align="center"><img src="docs/images/task.png" width="100%"><br><sub>Task editor</sub></p>
<p align="center"><img src="docs/images/stats.png" width="100%"><br><sub>Stats and win-rate graph</sub></p>

---

## Features

- **361 Tomb Raider tasks**: races, pickups, kills, NLNM runs, randomizer challenges and more, in four difficulties (easy, normal, hard, extreme).
- **Random values**: race times and level counts are rolled every game (e.g. `TR2 Xian RACE {X}min` → 10, 12 or 14 min).
- **Tag filters**: switch off whole groups (a game, races, randomizer…) in the game setup.
- **Notes panel**: shows the full explanation of the selected task, for you and your viewers.
- **Task editor**: add, edit, search and delete tasks inside the app. Import tasks from a Lockout export (JSON).
- **Global numpad hotkeys**: control everything while your game is in focus. Num + − * / stay free for your OBS hotkeys.
- **Custom keybinds**: change any key in **Settings**.
- **Autosave & stats**: resume a run later; wins, best times and a win-rate graph per mode.
- **Text size** setting for small OBS windows.

---

## Controls (default)

| Bingo / Ascend / Summit | | Rush | |
|---|---|---|---|
| Num 8 / 2 / 4 / 6 | Move | Num 4 / 6 | Select card |
| Num 5 | Done | Num 5 | Done selected |
| Num 0 | Undo | Num 1 / 2 / 3 | Done that card |
| Num 7 | Pause / start | Num . | Skip |
| Num 1 | Notes on/off | Num 8 | Notes on/off |
| Num 9 ×2 | Menu | Num 9 ×2 | Menu |

The mouse works for everything too.

---

## Editing tasks

Tasks are stored in **`banks/tasks.csv`** (opens in Excel), or use **Bingos → Task editor** in the app.

| Column | Example |
|---|---|
| Difficulty | `normal` (easy / normal / hard / extreme) |
| Task | `TR2 Xian RACE {X}min` |
| Values | `10,12,14` = pick one · `25.30-31.59` = time range · `3-6` = number range |
| Tags | `tr2, race` |
| Tooltip | `Finish the level under given time.` |

---
## Special thanks

- **[Lockout](https://lockout.live)**: TR Challenges is inspired by their bingo game. Lockout didn't offer the modes I needed for Tomb Raider streams, so I built my own version tailored to the TR games. Thanks for the idea and the format!
- **[TR Rando](https://github.com/LostArtefacts/TR-Rando)** by LostArtefacts: many challenges in this app are built around their Tomb Raider randomizer.

---

## License

Released under the [MIT License](LICENSE).

This is a fan project and is not affiliated with Crystal Dynamics, Aspyr or the Lockout team. *Tomb Raider* is a trademark of its respective owners.

---

Made by **DroneQuadcopter**.
