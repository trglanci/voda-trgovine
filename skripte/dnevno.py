"""Preuzme cjenike svih lanaca za jedan dan i spremi sažetak voda.

python dnevno.py 2026-12-01  ->  ../podaci/dani/2026-12-01.json.gz

Sažetak: {lanac: {"trgovine": {oznaka: [naziv, vrsta, broj_artikala, [[barkod, cijena, akcija, dostupno], ...]]},
                  "artikli": {barkod: "naziv|marka|količina"}, "datoteka": n, "greske": [...]}}
Sirovi cjenici se ne spremaju.
"""
import datetime as dt
import gzip
import io
import json
import os
import re
import sys
import time
import zipfile
from concurrent.futures import ThreadPoolExecutor

import izvori
from izvori import get
from obrada import water_key, dec, parse_csv, parse_xml, tg

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')


def trgovina(ch, name):
    """Oznaka, naziv i vrsta trgovine iz imena datoteke (iste oznake kao dosadašnji izvozi)."""
    n = name
    if ch == 'kaufland':
        m = re.search(r'_(\d{4})_(?:cjenik|\d{2}_?\d{2}_?\d{4}_)', n) or re.search(r'_(\d{4})_', n)
        ty = 'H' if 'Hipermarket' in n else 'S'
        lab = re.sub(r'^\d{11}_', '', n)
        lab = re.split(r'_\d{4}_', lab)[0]
        return (m.group(1) if m else n), lab, ty
    if ch == 'plodine':
        p = n.rsplit('.', 1)[0].split('_')
        return p[-3], '_'.join(p[:-3]), ''
    if ch == 'ktc':
        m = re.match(r'^\d{11}_(.*)-(PJ\w+)-roba', n)
        if not m or not m.group(1).startswith('TRGOVINA'):
            return None
        return 'PJ-' + m.group(2)[2:], '| ' + m.group(1), ''
    if ch == 'metro':
        m = re.search(r'_\d{8}T\d{4}_(S\d+)_(.*)\.csv$', n)
        return m.group(1), m.group(2), ''
    if ch == 'roto':
        m = re.search(r'_Cash&Carry_(.*)_(D\d+)_roba_', n)
        return m.group(2), m.group(1), ''
    if ch == 'spar':
        m = re.match(r'^(.*?)_(\d{4,5})_', n)
        return m.group(2), m.group(1), ''
    if ch == 'tommy':
        p = [x.strip() for x in n.split(',')]
        return p[3], ', '.join(p[:3]), ''
    return None


def studenac_name(n):
    p = n.split('-')
    if len(p) < 10:
        return n, n
    code = p[len(p) - 9]
    adr = '-'.join(p[:len(p) - 9])
    adr = re.sub(r'^Prodavaonica-', '', adr).replace('_', ' ')
    return code, adr


def obradi(ch, files):
    cat, stores, err = {}, {}, []

    def one(f):
        name, url = f
        try:
            b = get(url).content
            return name, b, None
        except Exception as e:
            return name, None, repr(e)[:200]

    if ch == 'studenac':
        # dnevni ZIP sadrži ZIP-ove s XML-om po prodavaonici
        name, url = files[0]
        b = get(url, timeout=600).content
        outer = zipfile.ZipFile(io.BytesIO(b))
        for on in outer.namelist():
            inner = zipfile.ZipFile(io.BytesIO(outer.read(on))) if on.lower().endswith('.zip') else None
            names = inner.namelist() if inner else [on]
            for fn in names:
                if not fn.lower().endswith('.xml'):
                    continue
                t = dec((inner or outer).read(fn))
                key, adr = studenac_name(fn.rsplit('/', 1)[-1].rsplit('.', 1)[0])
                n, rows = parse_xml(t, cat)
                stores[key] = [adr, '', n, rows]
        return dict(trgovine=stores, artikli=cat, datoteka=len(stores), greske=err)

    if ch == 'plodine':
        for name, url in files:
            z = zipfile.ZipFile(io.BytesIO(get(url, timeout=300).content))
            for fn in z.namelist():
                if not fn.lower().endswith('.csv'):
                    continue
                k = trgovina(ch, fn.rsplit('/', 1)[-1])
                n, rows = parse_csv(dec(z.read(fn)), cat)
                stores[k[0]] = [k[1], k[2], n, rows]
        return dict(trgovine=stores, artikli=cat, datoteka=len(stores), greske=err)

    with ThreadPoolExecutor(6) as ex:
        res = list(ex.map(one, files))
    for name, b, e in res:
        if e:
            err.append(name + ' ' + e)
            continue
        t = dec(b)
        if ch == 'ribola':
            key, adr = tg(t, 'Oznaka'), tg(t, 'Adresa')
            n, rows = parse_xml(t, cat)
            stores[key] = [adr, '', n, rows]
            continue
        k = trgovina(ch, name)
        if not k:
            continue
        n, rows = parse_csv(t, cat)
        if k[0] in stores:  # ista trgovina više datoteka: spoji
            stores[k[0]][2] += n
            stores[k[0]][3] += rows
        else:
            stores[k[0]] = [k[1], k[2], n, rows]
    return dict(trgovine=stores, artikli=cat, datoteka=len(res), greske=err)


def samo_vode(ch, r):
    """Zadrži samo artikle koje water_key prepoznaje kao vodu (ostali kandidati ne trebaju)."""
    ok = {bc for bc, v in r['artikli'].items() if water_key(*(v.split('|', 2) + ['', ''])[:3], ch)}
    r['artikli'] = {bc: v for bc, v in r['artikli'].items() if bc in ok}
    for t in r['trgovine'].values():
        t[3] = [x for x in t[3] if x[0] in ok]
    return r



def main():
    d = dt.date.fromisoformat(sys.argv[1]) if len(sys.argv) > 1 else dt.date.today()
    only = sys.argv[2].split(',') if len(sys.argv) > 2 else list(izvori.LANCI)
    out_dir = os.path.join(ROOT, 'podaci', 'dani')
    os.makedirs(out_dir, exist_ok=True)
    fn = os.path.join(out_dir, d.isoformat() + '.json.gz')
    snap = json.load(gzip.open(fn, 'rt', encoding='utf-8')) if os.path.exists(fn) else {}
    ok = True
    for ch in only:
        t0 = time.time()
        try:
            files = izvori.LANCI[ch](d)
            if not files:
                print(f'{ch}: nema datoteka za {d}', flush=True)
                continue
            r = samo_vode(ch, obradi(ch, files))
            snap[ch] = r
            nrow = sum(len(s[3]) for s in r['trgovine'].values())
            print(f'{ch}: {len(r["trgovine"])} trgovina, {nrow} redaka voda, {len(r["greske"])} grešaka, {time.time() - t0:.0f}s', flush=True)
        except Exception as e:
            ok = False
            print(f'{ch}: GREŠKA {e!r}'[:400], flush=True)
    with gzip.open(fn, 'wt', encoding='utf-8') as f:
        json.dump(snap, f, ensure_ascii=False, separators=(',', ':'))
    print('spremljeno', fn, os.path.getsize(fn))
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
