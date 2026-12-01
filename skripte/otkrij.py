import datetime as dt, io, json, sys, zipfile, os
from izvori import LANCI, get
d = dt.date.fromisoformat(sys.argv[1]) if len(sys.argv) > 1 else dt.date.today()
os.makedirs('out', exist_ok=True)
rep = {}
for nm_, u_ in [('kaufland', 'https://www.kaufland.hr/akcije-novosti/popis-mpc.html'), ('ribola', 'https://ribola.hr/ribola-cjenici/?date=' + d.strftime('%d.%m.%Y'))]:
    try:
        open('out/' + nm_ + '.html', 'w').write(get(u_).text)
    except Exception as e:
        print(nm_, e)

for ch, fn in LANCI.items():
    try:
        files = fn(d)
        info = {'n': len(files), 'primjeri': [f[0] for f in files[:4]], 'sve': [f[0] for f in files]}
        if files and ch not in ('studenac',):
            b = get(files[0][1]).content
            if b[:2] == b'PK':
                z = zipfile.ZipFile(io.BytesIO(b)); nm = z.namelist(); info['zip'] = nm[:4] + ['...', len(nm)]
                b = z.read(nm[0])
            try:
                t = b.decode('utf-8')
            except UnicodeDecodeError:
                t = b.decode('cp1250')
            info['pocetak'] = t[:700]
        rep[ch] = info
    except Exception as e:
        rep[ch] = {'greska': repr(e)[:300]}
    print(ch, json.dumps(rep[ch], ensure_ascii=False)[:300], flush=True)
json.dump(rep, open('out/otkrij.json', 'w'), ensure_ascii=False, indent=1)
