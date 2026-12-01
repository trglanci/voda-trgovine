"""Iz dnevnih sažetaka (zadnjih 10 dana) složi podatke stranice i dopiše povijest cijena.

python izgradi.py            -> ../izlaz/trgovine-vode.json, ../podaci/povijest/YYYY-MM.json
"""
import datetime as dt
import glob
import gzip
import json
import os
import re
import statistics
import sys
import time

import requests

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, '..')
GEO = os.path.join(ROOT, 'podaci', 'geo')
OUT = os.environ.setdefault('IZLAZ', os.path.join(ROOT, 'izlaz'))
NDAYS = 10

from obrada import water_key  # noqa: E402
from parse import addr  # noqa: E402


def snapshots():
    fs = sorted(glob.glob(os.path.join(ROOT, 'podaci', 'dani', '*.json.gz')))
    if not fs:
        sys.exit('nema dnevnih sažetaka')
    last = dt.date.fromisoformat(os.path.basename(fs[-1])[:10])
    days = [(last - dt.timedelta(days=NDAYS - 1 - i)).isoformat() for i in range(NDAYS)]
    snaps = {}
    for d in days:
        fn = os.path.join(ROOT, 'podaci', 'dani', d + '.json.gz')
        snaps[d] = json.load(gzip.open(fn, 'rt', encoding='utf-8')) if os.path.exists(fn) else {}
    return days, snaps


def hexbits(bits):
    bits = list(bits) + [False] * ((-len(bits)) % 4)
    return ''.join('%x' % sum(8 >> b for b in range(4) if bits[i + b]) for i in range(0, len(bits), 4))


def kaufland_ref():
    ref = {}
    fn = os.path.join(GEO, 'kaufland.txt')
    if os.path.exists(fn):
        for l in open(fn, encoding='utf-8'):
            f = l.rstrip('\n').split('~')
            if len(f) >= 6:
                ref[f[0]] = dict(addr=f[1], lat=float(f[2]) if f[2] else None, lon=float(f[3]) if f[3] else None,
                                 lvl=int(f[4]) if f[4] else None, ty=f[5])
    return ref


def chain_data(ch, days, snaps):
    """Isti oblik kao parse.load(): (head, stores)."""
    nd = len(days)
    cat = {}
    for d in days:
        cat.update(snaps[d].get(ch, {}).get('artikli', {}))
    pk, P, bck = {}, [], {}
    for bc, v in cat.items():
        n, br, q = (v.split('|') + ['', ''])[:3]
        k = water_key(n, br, q, ch)
        if not k:
            continue
        if k not in pk:
            pk[k] = len(P)
            P.append(k)
        bck[bc] = pk[k]
    labels, per, have = {}, {}, {}
    for di, d in enumerate(days):
        for key, (lab, ty, n, rows) in snaps[d].get(ch, {}).get('trgovine', {}).items():
            labels[key] = (lab, ty)
            have.setdefault(key, [False] * nd)[di] = True
            o = per.setdefault(key, {})
            for bc, p, ak, av in rows:
                pi = bck.get(bc)
                if pi is None or p is None:
                    continue
                cur = o.setdefault(pi, {}).get(di)
                if not cur or p < cur[0]:
                    o[pi][di] = (p, ak, av)
    kref = kaufland_ref() if ch == 'kaufland' else {}
    Z, stores = [], []
    for key in sorted(per):
        o, hv = per[key], have[key]
        pis = sorted(o)
        if not pis:
            continue
        for di in range(nd):  # dan s više od 40 % nestalih voda = nepotpun cjenik
            if hv[di] and sum(1 for pi in pis if di not in o[pi]) / len(pis) > 0.4:
                hv[di] = False
                for pi in pis:
                    o[pi].pop(di, None)
        pis = [pi for pi in pis if any(r[2] != 0 for r in o[pi].values())]
        if not pis:
            continue
        z, exc = {}, []
        for pi in pis:
            a = [('%g' % o[pi][di][0] + ('*' if o[pi][di][1] else '')) if di in o[pi] and o[pi][di][2] != 0 else None
                 for di in range(nd)]
            f = next((i for i, x in enumerate(a) if x is not None), None)
            if f is None:
                continue
            for i in range(nd):
                if a[i] is None:
                    a[i] = a[f] if i < f else a[i - 1]
            s = a[0]
            for i in range(1, nd):
                if a[i] != a[i - 1]:
                    s += '|%d:%s' % (i, a[i])
            z[str(pi)] = s
            seq = ''.join('-' if not hv[di] else ('A' if di not in o[pi] else ('U' if o[pi][di][2] == 0 else 'P'))
                          for di in range(nd))
            if any(c in seq for c in 'AU'):
                exc.append('%d:%s' % (pi, seq))
        mask = [str(i) in z for i in range(len(P))]
        lab, ty = labels[key]
        st = dict(key=key, label=lab, have=hexbits(hv), zi=len(Z), mask=hexbits(mask), exc=','.join(exc))
        Z.append(z)
        if ch == 'kaufland':
            r = kref.get(key)
            if r:
                st.update(addr=r['addr'], lat=r['lat'], lon=r['lon'], lvl=r['lvl'], ty=r['ty'] or ty)
            else:
                s_, c_ = addr('kaufland', lab)
                st.update(addr=(s_ + ', ' + c_).strip(', '), lat=None, lon=None, lvl=None, ty=ty, street=s_, city=c_)
        else:
            st['street'], st['city'] = addr(ch, lab)
        stores.append(st)
    return {'c': ch, 'hv': '', 'p': P, 'z': Z}, stores


# ---------- geokodiranje novih trgovina (Nominatim, najviše 1 upit u sekundi) ----------
def read_geo(fn, prefix=''):
    g = {}
    if os.path.exists(fn):
        for x in open(fn, encoding='utf-8').read().strip().split(';'):
            if x:
                k, v = x.rsplit(':', 1)
                g[prefix + k] = v
    return g


_last = [0.0]


def nominatim(**params):
    w = _last[0] + 1.1 - time.time()
    if w > 0:
        time.sleep(w)
    _last[0] = time.time()
    r = requests.get('https://nominatim.openstreetmap.org/search',
                     params=dict(format='jsonv2', limit=1, countrycodes='hr', **params),
                     headers={'User-Agent': 'voda-trgovine (github.com/trglanci/voda-trgovine)'}, timeout=30)
    r.raise_for_status()
    j = r.json()
    return (float(j[0]['lat']), float(j[0]['lon'])) if j else None


def geocode_new(data, limit=300):
    known = {}
    known.update(read_geo(os.path.join(GEO, 'geo_spar.txt'), 'spar:'))
    known.update(read_geo(os.path.join(GEO, 'geo_studenac.txt'), 'studenac:'))
    for fn in ('geo_rest.txt', 'geo_pl.txt', 'geo_novo.txt'):
        known.update(read_geo(os.path.join(GEO, fn)))
    kref = kaufland_ref()
    new_geo, new_kauf, n = [], [], 0
    for ch, (head, stores) in data.items():
        for s in stores:
            if ch == 'kaufland':
                if s['key'] in kref or s.get('lat') is not None:
                    continue
            elif ch + ':' + s['key'] in known:
                continue
            if n >= limit:
                break
            n += 1
            street, city = s.get('street', ''), s.get('city', '')
            g, lvl = None, 0
            try:
                if street and city:
                    g, lvl = nominatim(street=street, city=city), 1
                if not g and city:
                    g, lvl = nominatim(city=city), 2
            except Exception as e:
                print('geokodiranje', ch, s['key'], e)
            print('nova trgovina', ch, s['key'], street, '/', city, '->', g)
            if ch == 'kaufland':
                new_kauf.append('~'.join([s['key'], s['addr'], '%.5f' % g[0] if g else '', '%.5f' % g[1] if g else '',
                                          str(lvl) if g else '', s.get('ty', '')]))
                if g:
                    s['lat'], s['lon'], s['lvl'] = g[0], g[1], lvl
            elif g:
                new_geo.append('%s:%s:%.5f,%.5f,%d' % (ch, s['key'], g[0], g[1], lvl))
    if new_geo:
        with open(os.path.join(GEO, 'geo_novo.txt'), 'a', encoding='utf-8') as f:
            f.write(';'.join(new_geo) + ';')
    if new_kauf:
        with open(os.path.join(GEO, 'kaufland.txt'), 'a', encoding='utf-8') as f:
            f.write('\n'.join(new_kauf) + '\n')
    print('geokodirano novih:', n)


# ---------- povijest cijena po lancu ----------
def update_history(fn_data):
    d = json.load(open(fn_data, encoding='utf-8'))
    days, vode = d['dani'], d['vode']
    acc = {}  # dan -> lanac -> voda -> [cijene]
    for c in d['lanci']:
        for t in c['trgovine']:
            cj = t[7]
            for pid, seq, ser in t[8]:
                seq = seq or ''.join('P' if h == '1' else '-' for h in cj)
                vals, cur, marks = [], None, {}
                for i, part in enumerate(ser.split('|')):
                    if i == 0:
                        marks[0] = part
                    else:
                        k, v = part.split(':', 1)
                        marks[int(k)] = v
                for di in range(len(days)):
                    if di in marks:
                        cur = marks[di]
                    if seq[di] == 'P' and cur:
                        acc.setdefault(days[di], {}).setdefault(c['id'], {}).setdefault(pid, []).append(float(cur.rstrip('*')))
    hdir = os.path.join(ROOT, 'podaci', 'povijest')
    os.makedirs(hdir, exist_ok=True)
    for day, per in acc.items():
        fn = os.path.join(hdir, day[:7] + '.json')
        h = json.load(open(fn, encoding='utf-8')) if os.path.exists(fn) else {'vode': {}, 'dani': {}}
        out = {}
        for ch, pv in per.items():
            out[ch] = {}
            for pid, xs in pv.items():
                key = '|'.join(f'{x:g}' if isinstance(x, float) else str(x) for x in vode[pid])
                out[ch][key] = [min(xs), round(statistics.median(xs), 3), max(xs), len(xs)]
        h['dani'][day] = out
        json.dump(h, open(fn, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'), sort_keys=True)
    print('povijest:', sorted(acc))


def main():
    days, snaps = snapshots()
    os.environ['DANI_JSON'] = json.dumps(days)
    os.makedirs(OUT, exist_ok=True)
    import build
    data = {}
    for cid, *_ in build.CHAINS:
        data[cid] = chain_data(cid, days, snaps)
        print(cid, 'trgovina', len(data[cid][1]), 'voda', len(data[cid][0]['p']))
    if os.environ.get('GEOKODIRAJ', '1') == '1':
        geocode_new(data)
    build.load = lambda ch: data[ch]
    build.main()
    update_history(os.path.join(OUT, 'trgovine-vode.json'))


if __name__ == '__main__':
    main()
