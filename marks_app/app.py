"""Live multi-user marks entry server.

- SQLite persistence (no lost entries)
- WebSocket broadcast (everyone sees changes instantly)
- HTTP POST fallback for saving marks
"""
import asyncio
import json
import os
import sqlite3
import time

from aiohttp import web, WSMsgType

BASE = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE, 'marks.db')
SEED_PATH = os.path.join(BASE, 'seed.json')
INDEX_PATH = os.path.join(BASE, 'index.html')

SUBJECTS = ['ENG', 'TAM', 'MATH', 'SCI', 'SCI-II', 'SOC', 'CCT', 'LSR']
MAX_VALUE = {s: (30 if s == 'LSR' else 100) for s in SUBJECTS}

# connected websockets -> display name
CLIENTS = {}


def db():
    con = sqlite3.connect(DB_PATH, timeout=10)
    con.row_factory = sqlite3.Row
    con.execute('PRAGMA journal_mode=WAL')
    return con


def normalize_value(raw, subject):
    """Return normalized mark string or raise ValueError."""
    if subject not in MAX_VALUE:
        raise ValueError('unknown subject')
    if raw is None:
        return ''
    s = str(raw).strip()
    if s == '':
        return ''
    if s.lower() in ('ab', 'absent', 'a'):
        return 'AB'
    try:
        f = float(s)
    except ValueError:
        raise ValueError('mark must be a number or AB')
    if f < 0 or f > MAX_VALUE[subject]:
        raise ValueError(f'mark must be between 0 and {MAX_VALUE[subject]}')
    if f == int(f):
        return str(int(f))
    return str(round(f, 4))


def init_db():
    con = db()
    con.execute('''CREATE TABLE IF NOT EXISTS students(
        id INTEGER PRIMARY KEY, class TEXT, sno INTEGER,
        roll TEXT, name TEXT)''')
    con.execute('''CREATE TABLE IF NOT EXISTS marks(
        student_id INTEGER, subject TEXT, value TEXT,
        updated_by TEXT, updated_at REAL,
        PRIMARY KEY(student_id, subject))''')
    con.execute('''CREATE TABLE IF NOT EXISTS change_log(
        id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, by TEXT,
        student_id INTEGER, subject TEXT, old_value TEXT, new_value TEXT)''')
    n = con.execute('SELECT COUNT(*) c FROM students').fetchone()['c']
    if n == 0:
        seed = json.load(open(SEED_PATH, encoding='utf-8'))
        con.executemany(
            'INSERT INTO students(id,class,sno,roll,name) VALUES(?,?,?,?,?)',
            [(s['id'], s['class'], s['sno'], s['roll'], s['name'])
             for s in seed['students']])
        rows = []
        for sid, m in seed['marks'].items():
            for k, v in m.items():
                rows.append((int(sid), k, v, 'seed', time.time()))
        con.executemany(
            'INSERT INTO marks(student_id,subject,value,updated_by,updated_at)'
            ' VALUES(?,?,?,?,?)', rows)
        con.commit()
        print(f'seeded {len(seed["students"])} students, {len(rows)} marks')
    con.close()


def load_state():
    con = db()
    students = [dict(r) for r in con.execute(
        'SELECT id,class,sno,roll,name FROM students ORDER BY class,sno')]
    marks = {}
    for r in con.execute(
            'SELECT student_id,subject,value,updated_by,updated_at FROM marks'):
        sid = str(r['student_id'])
        marks.setdefault(sid, {})[r['subject']] = {
            'v': r['value'], 'by': r['updated_by'], 'ts': r['updated_at']}
    con.close()
    classes = sorted({s['class'] for s in students},
                     key=lambda c: (c[0], c[1:]))
    return {'classes': classes, 'students': students, 'marks': marks}


async def broadcast(msg):
    dead = []
    for ws in list(CLIENTS):
        try:
            await ws.send_json(msg)
        except Exception:
            dead.append(ws)
    for ws in dead:
        CLIENTS.pop(ws, None)
    await send_presence()


async def send_presence():
    users = []
    for name in CLIENTS.values():
        if name and name not in users:
            users.append(name)
    payload = json.dumps({'type': 'presence', 'users': users,
                          'count': len(CLIENTS)})
    dead = []
    for ws in list(CLIENTS):
        try:
            await ws.send_str(payload)
        except Exception:
            dead.append(ws)
    for ws in dead:
        CLIENTS.pop(ws, None)


def save_mark(sid, subject, value, by):
    """Persist mark; return (old, new). Raises ValueError on bad input."""
    con = db()
    try:
        row = con.execute(
            'SELECT value FROM marks WHERE student_id=? AND subject=?',
            (sid, subject)).fetchone()
        old = row['value'] if row else None
        if old == value:
            con.close()
            return old, value
        now = time.time()
        con.execute(
            'INSERT INTO marks(student_id,subject,value,updated_by,updated_at)'
            ' VALUES(?,?,?,?,?)'
            ' ON CONFLICT(student_id,subject) DO UPDATE SET'
            ' value=excluded.value, updated_by=excluded.updated_by,'
            ' updated_at=excluded.updated_at',
            (sid, subject, value, by, now))
        con.execute(
            'INSERT INTO change_log(ts,by,student_id,subject,old_value,new_value)'
            ' VALUES(?,?,?,?,?,?)',
            (now, by, sid, subject, old, value))
        con.commit()
    finally:
        con.close()
    return old, value


# ---------------- HTTP handlers ----------------

async def index(request):
    with open(INDEX_PATH, encoding='utf-8') as f:
        return web.Response(text=f.read(), content_type='text/html')


async def api_state(request):
    return web.json_response(load_state())


async def api_mark(request):
    try:
        body = await request.json()
    except Exception:
        return web.json_response({'error': 'bad json'}, status=400)
    try:
        sid = int(body['student_id'])
        subject = str(body['subject'])
        value = normalize_value(body.get('value'), subject)
        by = str(body.get('by') or 'Guest')[:40]
    except (KeyError, ValueError, TypeError) as e:
        return web.json_response({'error': str(e)}, status=400)

    con = db()
    exists = con.execute('SELECT 1 FROM students WHERE id=?',
                         (sid,)).fetchone()
    con.close()
    if not exists:
        return web.json_response({'error': 'unknown student'}, status=404)

    old, new = save_mark(sid, subject, value, by)
    if old != new:
        await broadcast({'type': 'mark', 'student_id': sid,
                         'subject': subject, 'value': new,
                         'by': by, 'ts': time.time(),
                         'cid': str(body.get('client_id') or '')[:32]})
    return web.json_response({'ok': True, 'value': new})


async def api_log(request):
    con = db()
    rows = [dict(r) for r in con.execute(
        'SELECT ts,by,student_id,subject,old_value,new_value'
        ' FROM change_log ORDER BY id DESC LIMIT 50')]
    con.close()
    return web.json_response({'log': rows})


# ---------------- WebSocket ----------------

async def ws_handler(request):
    ws = web.WebSocketResponse(heartbeat=30)
    await ws.prepare(request)
    CLIENTS[ws] = ''
    await send_presence()
    try:
        async for msg in ws:
            if msg.type != WSMsgType.TEXT:
                continue
            try:
                data = json.loads(msg.data)
            except Exception:
                continue
            t = data.get('type')
            if t == 'hello':
                CLIENTS[ws] = str(data.get('name') or '')[:40]
                await send_presence()
            elif t == 'mark':
                # marks are saved via HTTP; this is only a fallback ping
                pass
    finally:
        CLIENTS.pop(ws, None)
        await send_presence()
    return ws


app = web.Application()
app.router.add_get('/', index)
app.router.add_get('/api/state', api_state)
app.router.add_post('/api/mark', api_mark)
app.router.add_get('/api/log', api_log)
app.router.add_get('/ws', ws_handler)

if __name__ == '__main__':
    init_db()
    print('Marks app listening on 0.0.0.0:8480')
    web.run_app(app, host='0.0.0.0', port=8480, print=None)
