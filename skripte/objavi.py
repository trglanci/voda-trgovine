"""Složi mapu _site za GitHub Pages: stranica + podaci (zadnjih 10 dana) + sažeta povijest cijena."""
import datetime, glob, json, os, shutil

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = os.path.join(ROOT, '_site')


def povijest():
    dani = {}
    for f in sorted(glob.glob(os.path.join(ROOT, 'podaci', 'povijest', '*.json'))):
        dani.update(json.load(open(f, encoding='utf-8'))['dani'])
    D = sorted(dani)[-400:]
    s = {}
    for i, d in enumerate(D):
        for ch, per in dani[d].items():
            for k, v in per.items():
                s.setdefault(ch, {}).setdefault(k, [0] * len(D))[i] = v
    # stranica očekuje {dani: {dan: {lanac: {voda: [min, med, max, n]}}}}; sažeto u stupce pa raspakirano u pregledniku
    return {'d': D, 's': s}


def main():
    shutil.rmtree(SITE, ignore_errors=True)
    shutil.copytree(os.path.join(ROOT, 'stranica'), SITE)
    pd = os.path.join(SITE, 'podaci')
    os.makedirs(pd)
    shutil.copy(os.path.join(ROOT, 'izlaz', 'trgovine-vode.json'), pd)
    shutil.copy(os.path.join(ROOT, 'podaci', 'obris.json'), pd)
    bz = os.path.join(ROOT, 'izlaz', 'benzinske.json')
    if os.path.exists(bz):
        shutil.copy(bz, pd)
    json.dump(povijest(), open(os.path.join(pd, 'povijest.json'), 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    now = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=1)))
    json.dump({'osvjezeno': now.strftime('%-d. %-m. %Y. u %H:%M')}, open(os.path.join(pd, 'meta.json'), 'w', encoding='utf-8'), ensure_ascii=False)
    open(os.path.join(SITE, '.nojekyll'), 'w').close()
    for f in sorted(glob.glob(pd + '/*')):
        print(os.path.basename(f), os.path.getsize(f))


if __name__ == '__main__':
    main()
