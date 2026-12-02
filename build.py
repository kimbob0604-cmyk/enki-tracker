"""tracker.db + data/*.json + benchmark/*.json → docs/index.html (탭형 대시보드, GitHub Pages)."""
import sqlite3, os, json, datetime as dt

BASE = os.path.dirname(os.path.abspath(__file__))
c = sqlite3.connect(os.path.join(BASE, 'tracker.db'))
KST = dt.timezone(dt.timedelta(hours=9))
J = lambda *p: json.load(open(os.path.join(BASE, *p), encoding='utf-8'))


def P(s):
    return dt.datetime.fromisoformat(s)


# 캐릭터별 7일 세션 (스냅샷 이력)
H = J('benchmark', 'topco_chars_hist.json'); ks = sorted(H); d7 = {}
if len(ks) > 1:
    last = ks[-1]; base = next((k for k in reversed(ks[:-1]) if (P(last) - P(k)).days >= 6), ks[0])
    days = max((P(last) - P(base)).total_seconds() / 86400, 1)
    d7 = {k: (v[0] - H[base][k][0]) * 7 / days for k, v in H[last].items() if k in H[base]}

# 앱스토어: 일자별 마지막 스냅샷
apps = {}
for ts, cc, tid, name, rc, rt, ver in c.execute('select * from appstore order by ts'):
    apps.setdefault(f'{tid}-{cc}', dict(tid=tid, cc=cc, name=name.strip(), pts={}))['pts'][ts[:10]] = [rc, rt, ver]
apps = [dict(a, pts=sorted([k] + v for k, v in a['pts'].items())) for a in apps.values()]

payload = dict(
    generated=dt.datetime.now(KST).strftime('%Y-%m-%d %H:%M'),
    topco=J('benchmark', 'toptoonchat.json'), topco_d7=d7, thumbs=J('benchmark', 'topco_thumbs.json'),
    price=J('data', 'price.json'), fin=J('data', 'finance.json'), rep=J('data', 'reports.json'), apps=apps,
    runs=[dict(ts=r[0], src=r[1], ok=r[2], note=r[3]) for r in c.execute('select * from runs order by ts desc limit 40')])
tpl = open(os.path.join(BASE, 'template.html'), encoding='utf-8').read()
out = tpl.replace('/*__DATA__*/null', json.dumps(payload, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/'))
os.makedirs(os.path.join(BASE, 'docs'), exist_ok=True)
open(os.path.join(BASE, 'docs', 'index.html'), 'w', encoding='utf-8').write(out)
print('built', len(out) // 1024, 'KB · topco', payload['topco']['snapshot'], '· apps', len(apps))
