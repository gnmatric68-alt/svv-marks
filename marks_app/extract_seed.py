import openpyxl, json

wb = openpyxl.load_workbook('/home/user/work/ref.xlsx', data_only=True)
tabs = [' 6A', '6B', '6C', '6D', '6E', '7A', '7B', '7C', '7D', '7E', '7F',
        '8A', '8B', '8C', '8D', '8E', '8F']
SUBJ = {'ENG': 15, 'TAM': 20, 'MATH': 25, 'SCI': 30, 'SCI-II': 35,
        'SOC': 40, 'CCT': 45, 'LSR': 47}


def norm(v):
    if v is None:
        return None
    if isinstance(v, (int, float)):
        f = float(v)
        return str(int(f)) if f == int(f) else str(round(f, 4))
    s = str(v).strip()
    if s == '':
        return None
    if s.lower() in ('ab', 'absent'):
        return 'AB'
    return s


classes, students, marks = [], [], {}
roll_count = 0
for t in tabs:
    cls = t.strip().upper()
    classes.append(cls)
    ws = wb[t]
    r = 8
    while True:
        sno = ws.cell(r, 1).value
        name = ws.cell(r, 3).value
        if not isinstance(sno, (int, float)) or name is None or str(name).strip() == '':
            break
        name = ' '.join(str(name).split())
        roll = norm(ws.cell(r, 2).value) or ''
        if roll:
            roll_count += 1
        sid = len(students) + 1
        students.append({'id': sid, 'class': cls, 'sno': int(sno),
                         'roll': roll, 'name': name})
        m = {}
        for k, c in SUBJ.items():
            v = norm(ws.cell(r, c).value)
            if v is not None:
                m[k] = v
        marks[str(sid)] = m
        r += 1
    print(cls, 'students', r - 8)

json.dump({'classes': classes, 'students': students, 'marks': marks},
          open('/home/user/marks_app/seed.json', 'w'),
          ensure_ascii=False, indent=1)
print('TOTAL students', len(students), 'with roll', roll_count)
print('6A', sum(1 for s in students if s['class'] == '6A'),
      '8F', sum(1 for s in students if s['class'] == '8F'))
