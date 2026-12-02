"""엔키AX(134580) 공개 지표 일일 스냅샷: 탑툰챗 공개 트래커·캐릭터 상세(썸네일·좋아요)·앱스토어·주가.
요청은 엔드포인트당 하루 1회, 요청 사이 1.5초 간격."""
import json, os, re, sqlite3, time, urllib.request, datetime as dt
BASE = os.path.dirname(os.path.abspath(__file__)); DB = os.path.join(BASE, 'tracker.db')
UA = {'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36'}
KST = dt.timezone(dt.timedelta(hours=9))
# 앱스토어: 탑툰(1516985741)·탑톡(6812217914, 2026-11-03 출시)·DAYcomics(6470585655), 판매자 TOPCO CO.,LTD
APPS = '1516985741,6812217914,6470585655'


def get(url, headers=None, raw=False):
    b = urllib.request.urlopen(urllib.request.Request(url, headers={**UA, **(headers or {})}), timeout=30).read(); time.sleep(1.5)
    return b.decode('utf-8', 'ignore') if raw else json.loads(b)


def db():
    c = sqlite3.connect(DB)
    c.executescript('''
    create table if not exists appstore(ts text,country text,track_id int,name text,rating_count int,rating real,version text);
    create table if not exists runs(ts text,source text,ok int,note text);''')
    return c


def main():
    ts = dt.datetime.now(KST).strftime('%Y-%m-%dT%H:%M:%S'); day = ts[:10]
    rawdir = os.path.join(BASE, 'raw', day); os.makedirs(rawdir, exist_ok=True)
    c = db()

    def run(src, fn):
        try: n = fn(); c.execute('insert into runs values(?,?,?,?)', (ts, src, 1, str(n)))
        except Exception as e: c.execute('insert into runs values(?,?,?,?)', (ts, src, 0, repr(e)[:300]))

    def price():
        t = get('https://fchart.stock.naver.com/sise.nhn?symbol=134580&timeframe=day&count=800&requestType=0', raw=True)
        rows = [r.split('|') for r in re.findall(r'data="([^"]*)"', t)]
        d = dict(d=[r[0] for r in rows], c=[float(r[4]) for r in rows], vol=[float(r[5]) for r in rows])
        json.dump(d, open(os.path.join(BASE, 'data', 'price.json'), 'w')); return len(rows)

    def topco():
        t = get('https://rsm0kk.github.io/toptoonchat/', raw=True)
        i = t.find('const D=') + 8; D, _ = json.JSONDecoder().raw_decode(t[i:])
        json.dump(D, open(os.path.join(rawdir, 'toptoonchat.json'), 'w'), ensure_ascii=False)
        m = D['meta']['main']; A = D['agg'][m]
        out = dict(source='https://rsm0kk.github.io/toptoonchat/', snapshot=D['meta']['snapshot'], base=m, dates=D['dates'],
                   regions={r: {k: A[r][k] for k in ('cumS', 'cumV', 'dS', 'dV', 'convDay')} for r in A},
                   chars=D.get('chars', []), digest=D.get('digest', '')[:4000])
        json.dump(out, open(os.path.join(BASE, 'benchmark', 'toptoonchat.json'), 'w'), ensure_ascii=False)
        hf = os.path.join(BASE, 'benchmark', 'topco_chars_hist.json'); H = json.load(open(hf)) if os.path.exists(hf) else {}
        H[D['meta']['snapshot']] = {f"{x['r']}-{x['id']}": [x['cumS'], x['cumV']] for x in D.get('chars', [])}
        json.dump(H, open(hf, 'w'), ensure_ascii=False); return len(out['dates'])

    def thumbs(limit=40):
        f = os.path.join(BASE, 'benchmark', 'topco_thumbs.json'); cache = json.load(open(f)) if os.path.exists(f) else {}
        T = json.load(open(os.path.join(BASE, 'benchmark', 'toptoonchat.json')))
        todo = [i for i in sorted({str(x['id']) for x in T.get('chars', [])}) if i not in cache][:limit]
        for i in todo:
            try:
                t = get(f'https://chat.toptoon.com/detail/character/{i}', raw=True)
                s2 = ''.join(json.loads('"' + p + '"') for p in re.findall(r'self\.__next_f\.push\(\[1,"(.*?)"\]\)', t, re.S))
                m = re.search(r'"thumbnail":"(https://showcase\.chat\.toptoon\.com/character/' + i + r'/[^"]+)"', s2)
                cc = re.search(r'"chatCount":(\d+),"likeCount":(\d+)', s2)
                cache[i] = dict(img=m.group(1) if m else None, like=int(cc.group(2)) if cc else None)
            except Exception as e: cache[i] = dict(img=None, err=repr(e)[:80])
        json.dump(cache, open(f, 'w'), ensure_ascii=False); return f'{len(todo)} new / {len(cache)}'

    def appstore():
        n = 0
        for cc in ('kr', 'jp', 'tw', 'us'):
            d = get(f'https://itunes.apple.com/lookup?id={APPS}&country={cc}')
            for x in d.get('results', []):
                c.execute('insert into appstore values(?,?,?,?,?,?,?)', (ts, cc, x.get('trackId'), x.get('trackName'), x.get('userRatingCount'), x.get('averageUserRating'), x.get('version'))); n += 1
        return n

    run('price', price); run('topco', topco); run('topco_thumbs', thumbs); run('appstore', appstore)
    c.commit(); print(ts, [r for r in c.execute('select source,ok,note from runs where ts=?', (ts,))])


if __name__ == '__main__':
    main()
