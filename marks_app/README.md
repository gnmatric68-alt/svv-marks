# 📚 Marks Register — Live

A real-time, multi-user web application for entering student marks.
Many teachers can use it **at the same time on any device** — every edit is
saved to the server instantly and appears on everyone's screen with no lag.

## Features

- **Live sync** — one teacher types a mark; all other open screens update instantly (WebSocket push).
- **No lost entries** — every keystroke is saved to a SQLite database on the server *before* it is acknowledged; refreshing or disconnecting never loses data.
- **17 classes** — 6A to 8F, **722 students**, seeded from your reference Google Sheet (names, rolls, and current marks).
- **8 mark columns** — ENG, TAM, MATH, SCI, SCI-II, SOC, CCT (0–100) and LSR (0–30). Type `AB` for absentees.
- **Auto calculations** — TOTAL, %, fail count and absent count update live for every row.
- **Class dashboard** — strength, class average %, pass/fail counts, search box.
- **Who's online** — every user sets a name; recent edits flash green on other screens.
- **Audit trail** — every change is logged (who, when, old value → new value) in `change_log`.
- **Export CSV** — download any class as a spreadsheet file that opens in Excel.
- **Keyboard entry** — `Enter` moves to the next student, `↑/↓` move between rows, `Esc` reverts.

## How users share it

There is **one shared link** (this app's URL) — do not copy the app to separate
computers. Everyone who opens the link sees the same live data. It works on
laptops, tablets and phones.

1. Open the link → enter **Your name** in the header.
2. Pick a class tab, type marks — they save automatically.
3. Keep the tab open to see other teachers' edits arrive live.

## Files

| File | Purpose |
|---|---|
| `app.py` | Server (aiohttp): HTTP API + WebSocket broadcast + SQLite storage |
| `index.html` | Single-page frontend (no external dependencies) |
| `seed.json` | Student data extracted from the reference Google Sheet |
| `marks.db` | Database with current marks and audit log (created on first run) |
| `extract_seed.py` | Re-extract seed data from `work/ref.xlsx` if needed |

## Setup on a new computer

1. Install **Python 3** from <https://www.python.org/downloads/>
   — during install, tick **"Add Python to PATH"**.
2. Copy this whole folder (or the zip) to the computer and unzip it.
3. **Windows:** double-click `start.bat` — it installs the one required
   package and starts the app.
   **Mac/Linux:** run these in a terminal inside the folder:
   ```bash
   pip install -r requirements.txt
   python3 app.py
   ```
4. Open <http://localhost:8480> in a browser. That's it — the database
   (`marks.db`) is created automatically and filled with all 722 students
   from `seed.json` on first run.

### Let other computers on the same network use it

The computer running the app becomes the server. Others open
`http://<that-computer's-IP>:8480` from any browser on the same
Wi-Fi/LAN (find the IP with `ipconfig` on Windows or `ifconfig` on Mac/Linux).

- Windows firewall: if others cannot connect, allow **Python** on
  **Private networks** when Windows asks.
- Everyone should bookmark the link and enter their name in the header.

### Backup / move the data

All entered marks live in `marks.db`. Copy that file to back up or move
progress — nothing else needs to be transferred.

## API

- `GET /api/state` — full state (classes, students, marks)
- `POST /api/mark` — `{student_id, subject, value, by, client_id}`
- `GET /api/log` — last 50 changes (audit trail)
- `WS /ws` — realtime channel (`hello`, `mark`, `presence` messages)

## Notes

- Marks are validated server-side: 0–100 (LSR 0–30) or `AB`.
- Simultaneous edits of the same cell: last write wins; everyone converges.
- Data comes from the reference sheet as of extraction; the app does **not**
  write back to Google Sheets (export CSV instead if you need the file).
