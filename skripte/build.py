import json, re, os, math, statistics, sys
from parse import load, addr

RAW = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'podaci', 'geo')
OUT = os.environ.get('IZLAZ', os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'izlaz'))
DAYS = json.loads(os.environ.get('DANI_JSON', '[]')) or ['2026-11-%02d' % d for d in range(18, 28)]
ND = len(DAYS)

CHAINS = [
    ('kaufland', 'Kaufland', '#e10915', 'popis'),
    ('plodine', 'Plodine', '#f39200', 'oznaka'),
    ('ktc', 'KTC', '#6d3fa0', 'popis'),
    ('metro', 'Metro', '#003d7c', 'popis'),
    ('ribola', 'Ribola', '#00a0c6', 'popis'),
    ('roto', 'Roto', '#7a5c2e', 'popis'),
    ('spar', 'Spar', '#00843d', 'popis'),
    ('studenac', 'Studenac', '#c9a400', 'popis'),
    ('tommy', 'Tommy', '#d6006f', 'popis'),
]

DROP = {'Kala', 'Kala (staklena boca)', 'Kala (sportski čep)', 'Vodka', 'Gillette', 'Garnier', 'Nivea', 'Afrodita', 'Spar Enjoy', 'Surprise', 'Fructal', 'Krumpir', 'Paw', 'Amb', 'Case', 'Vistra', 'Axe', 'Dove', 'Iznenadjenje', 'Soofty', 'Silan', 'Maison Forine', 'Oshee', 'Alca - Loreal', 'Awt - Henkel Deterdženti',
        'Orbico D.o.o.', 'Narta Trgovina D.o.o.', 'Pohit D.o.o.', 'Jagoda Trgovina D.o.o.', 'Gillette', 'Garnier', 'Nivea', 'Afrodita',
        'Vichy', 'Listerine', 'Pierre Cardin', 'Mi', 'Min', 'Biobaza', 'Vit', 'Gnojivo', 'Asef', 'Aurora Kozmetika D.o.o.',
        'Fairyland Health D.o.o.', 'Spar Enjoy', 'Fructal'}
REN = {'Roemerquelle Still': 'Römerquelle', 'Nardum D.o.o.': 'Nardum', 'Viva D.o.o.': 'Viva', 'Živa Voda D.o.o.': 'Živa voda',
       'Matić D.o.o.': 'Matić', 'H2o Distribucija T.o.': 'H2O', 'Acqua Minerale San Benedetto S.p.a.': 'San Benedetto',
       'Ultra Gros D.o.o.': 'Ultra', 'Ultra-Vitea': 'Ultra Vitea', 'Voda': 'Voda bez marke', 'Voda (sportski čep)': 'Voda bez marke (sportski čep)',
       'Soda Voda (staklena boca)': 'Soda voda (staklena boca)', 'Dana Vode': 'Dana', 'Riva': 'Sara Riva', 'Ursu 9': 'Ursus 9', 'Stolna': 'Voda bez marke'}


def norm_key(ch, k):
    b, t, v, p = k.split('|')
    if ch == 'roto' and k == 'Jamnica|1|6|1':
        b, t = 'Sara', '0'
    if b in DROP:
        return None
    b = REN.get(b, b)
    v = float(v)
    if v < 0.2:
        return None
    return '%s|%s|%s|%s' % (b, t, ('%g' % v), p)


def series(s):
    out = []
    parts = s.split('|')
    cur = parts[0]
    seg = {0: cur}
    for x in parts[1:]:
        i, val = x.split(':', 1)
        seg[int(i)] = val
    val = None
    for d in range(ND):
        if d in seg:
            val = seg[d]
        out.append(val)
    res = []
    for x in out:
        ak = x.endswith('*')
        pr = float(x.rstrip('*'))
        res.append((pr if pr > 0.15 else None, ak))
    return res


def zones_full(head):
    Z = head['z']
    full = []
    for i, z in enumerate(Z):
        if i == 0:
            m = dict(z)
        else:
            b = z.get('b', 0)
            m = dict(full[b])
            m.update({k: v for k, v in z.items() if k != 'b'})
        full.append(m)
    return [{int(k): series(v) for k, v in m.items() if k != 'b'} for m in full]


def bits(h, n):
    out = []
    for c in h:
        v = int(c, 16)
        for b in range(4):
            out.append(bool(v & (8 >> b)))
    return out[:n]


def titlec(s):
    small = {'i', 'u', 'na', 'od', 'kod', 'do', 'za', 'pod', 'iza'}
    out = []
    for j, w in enumerate(re.split(r'(\s+|-|/|\.)', s)):
        if not w or re.match(r'^(\s+|-|/|\.)$', w):
            out.append(w)
            continue
        lw = w.lower()
        if re.match(r'^(i{1,3}|iv|v|vi{0,3}|ix|x|xi{0,3}|hv|hrv|nor|bb)$', lw) and j > 0:
            out.append(w.upper() if lw != 'bb' else 'bb')
        elif lw in small and j > 0:
            out.append(lw)
        else:
            out.append(lw[:1].upper() + lw[1:])
    return ''.join(out)


SPAR_MULTI = ['donji stupnik', 'velika gorica', 'slavonski brod', 'kastel sucurac', 'sesvetski kraljevec', 'sv. ivan zelina',
              'krapinske toplice', 'marija bistrica', 'novi marof', 'ivanic grad', 'grubisno polje', 'donja stubica', 'dugo selo',
              'krapinske toplice']


def pretty(ch, s):
    lab = s['label']
    tip = ''
    if ch == 'kaufland':
        st = s['addr']
        tip = 'Hipermarket' if s.get('ty') == 'H' else 'Supermarket'
        p = st.split(', ')
        return tip, titlec(p[0]), titlec(p[-1]) if len(p) > 1 else ''
    if ch == 'spar':
        t = lab.split('_')
        tip = t[0].capitalize()
        if '87172' in lab:
            return 'Supermarket', 'Nikole Jurišića 2a', 'Zagreb'
        rest = ' '.join(t[1:]).replace('  ', ' ')
        city = None
        for m in SPAR_MULTI:
            if rest.startswith(m + ' '):
                city = m
                break
        if not city:
            city = t[1]
        street = rest[len(city):].strip()
        return tip, titlec(street), titlec(city)
    st, ci = s['street'], s['city']
    if ch == 'plodine':
        tip = lab.split('_')[0].capitalize()
    elif ch == 'tommy':
        tip = 'Supermarket'
    elif ch == 'krk':
        tip = lab.split('_')[0].replace('Klasicna prodavaonica', 'Prodavaonica')
    elif ch == 'studenac':
        tip = 'Prodavaonica'
    elif ch == 'ktc':
        u = lab.upper()
        tip = 'Samoposluga' if u.startswith('SAMOPOSLUGA') else ('Trgovački centar' if u.startswith('TRGOVACKI') else 'Robni centar')
        m = re.search(r'TRGOVINA-(.*)$', lab)
        st, ci = addr('ktc', lab)
    elif ch in ('metro', 'roto'):
        tip = 'Cash & Carry'
    elif ch == 'ribola':
        tip = 'Trgovina'
    return tip, titlec(st), titlec(ci)


def read_geo(fn):
    g = {}
    if not os.path.exists(fn):
        return g
    for x in open(fn, encoding='utf-8').read().strip().split(';'):
        if not x:
            continue
        k, v = x.rsplit(':', 1)
        if v:
            a, b, c = v.split(',')
            g[k] = (float(a), float(b), int(c))
        else:
            g[k] = None
    return g


def pip(pt, poly):
    x, y = pt
    ins = False
    for ring in poly:
        n = len(ring)
        j = n - 1
        for i in range(n):
            xi, yi = ring[i]
            xj, yj = ring[j]
            if ((yi > y) != (yj > y)) and (x < (xj - xi) * (y - yi) / ((yj - yi) or 1e-12) + xi):
                ins = not ins
            j = i
    return ins


def in_hr(lat, lon, hr):
    for poly in hr:
        if pip((lon, lat), poly):
            return True
    return False


def km(a, b):
    return math.hypot((a[0] - b[0]) * 111, (a[1] - b[1]) * 111 * math.cos(math.radians(a[0])))


def ncity(c):
    c = c.lower()
    for a, b in (('č', 'c'), ('ć', 'c'), ('ž', 'z'), ('š', 's'), ('đ', 'd'), ('dj', 'd')):
        c = c.replace(a, b)
    c = re.sub(r'[^a-z ]', ' ', c)
    return re.sub(r'\s+', ' ', c).strip()


OUTL = {}
FIX = []


def main():
    ob = json.load(open(os.path.join(RAW, '..', 'obris.json')))
    hrf = [f for f in ob['obris']['features'] if f['properties']['id'] == 'HR'][0]['geometry']
    hr = hrf['coordinates'] if hrf['type'] == 'MultiPolygon' else [hrf['coordinates']]
    # hr polygons are lists of rings with [lon,lat]
    hr = [[[(p[0], p[1]) for p in ring] for ring in poly] for poly in hr]
    nb = []
    for f in ob['obris']['features']:
        if f['properties']['id'] == 'HR':
            continue
        gg = f['geometry']
        ps = gg['coordinates'] if gg['type'] == 'MultiPolygon' else [gg['coordinates']]
        nb += [[[(p[0], p[1]) for p in ring] for ring in poly] for poly in ps]
    hrv = [p for poly in hr for ring in poly for p in ring[::3]]

    def valid(lat, lon):
        if in_hr(lat, lon, hr):
            return True
        if not (42.3 < lat < 46.6 and 13.4 < lon < 19.5):
            return False
        if not in_hr(lat, lon, nb):
            return True
        return min(km((lat, lon), (y, x)) for x, y in hrv) < 4

    geo = {}
    for ch in ('spar', 'studenac'):
        for k, v in read_geo(os.path.join(RAW, 'geo_%s.txt' % ch)).items():
            geo[ch + ':' + k] = v
    for fn in ('geo_rest.txt', 'geo_pl.txt', 'geo_novo.txt'):
        for k, v in read_geo(os.path.join(RAW, fn)).items():
            if v is not None or k not in geo:
                geo[k] = v

    vode = {}  # key -> pid
    vlist = []
    chains_out = []
    allst = []
    for cid, cname, color, method in CHAINS:
        head, stores = load(cid)
        P = head['p']
        Z = zones_full(head)
        nP = len(P)
        hv = bits(head['hv'], ND)
        gmap = {}
        for li, k in enumerate(P):
            nk = norm_key(cid, k)
            if nk is None:
                continue
            if nk not in vode:
                vode[nk] = len(vlist)
                vlist.append(nk)
            gmap[li] = vode[nk]
        # merge spar split store
        if cid == 'spar':
            grp = [s for s in stores if '87172' in s['key']]
            if grp:
                base = dict(grp[0])
                hb = [False] * ND
                for s in grp:
                    for d, b in enumerate(bits(s['have'], ND)):
                        hb[d] = hb[d] or b
                base['have'] = ''.join('%x' % sum((8 >> b) for b in range(4) if i * 4 + b < ND and hb[i * 4 + b]) for i in range(3))
                base['key'] = '87172'
                stores = [s for s in stores if '87172' not in s['key']] + [base]
        st_out = []
        for s in stores:
            have = bits(s['have'], ND) if s['have'] else hv
            zi = s['zi']
            mask = bits(s['mask'], nP)
            exc = {}
            if s['exc']:
                for e in s['exc'].split(','):
                    pi, seq = e.split(':')
                    exc[int(pi)] = seq
            items = {}
            for li in range(nP):
                if not mask[li] or li not in gmap:
                    continue
                gp = gmap[li]
                seq = exc.get(li) or ''.join('P' if have[d] else '-' for d in range(ND))
                ser = Z[zi].get(li)
                prices = [None] * ND
                aks = [False] * ND
                if ser:
                    for d in range(ND):
                        if seq[d] == 'P':
                            prices[d], aks[d] = ser[d]
                if gp in items:  # duplicate after normalization: keep the more available
                    old = items[gp]
                    if old[0].count('P') >= seq.count('P'):
                        continue
                items[gp] = (seq, prices, aks)
            if not items:
                continue
            tip, street, city = pretty(cid, s)
            sid = cid + ':' + s['key']
            if cid == 'kaufland':
                g = (s['lat'], s['lon'], s['lvl']) if s['lat'] is not None else None
            else:
                g = geo.get(sid)
            st_out.append(dict(id=sid, chain=cid, tip=tip, street=street, city=city, geo=g, have=have, items=items,
                               qcity=ncity(s.get('city') or city)))
        chains_out.append(dict(id=cid, name=cname, color=color, method=method, stores=st_out))
        allst += st_out

    # ---- price outliers: per product, compare to the usual price of that water
    # (svaki lanac jedan glas: medijan medijana po lancu, da veliki lanac ne odredi "uobičajenu" cijenu sam)
    allp = {}
    for s in allst:
        for gp, (seq, pr, ak) in s['items'].items():
            b, t, v, p = vlist[gp].split('|')
            lit = float(v) * int(p)
            for x in pr:
                if x is not None and x / lit <= 12:
                    allp.setdefault(gp, {}).setdefault(s['chain'], []).append(x)
    med = {gp: statistics.median([statistics.median(v) for v in byc.values()]) for gp, byc in allp.items()}
    nout = 0
    for s in allst:
        for gp, (seq, pr, ak) in s['items'].items():
            b, t, v, p = vlist[gp].split('|')
            lit = float(v) * int(p)
            for d in range(ND):
                x = pr[d]
                if x is None:
                    continue
                if x / lit > 12 or gp not in med or x > med[gp] * 3.2 or x < med[gp] / 3.2:
                    mk = (s['chain'], vlist[gp], x, round(med.get(gp, 0), 2))
                    OUTL[mk] = OUTL.get(mk, 0) + 1
                    pr[d] = None
                    nout += 1
    for s_ in allst:
        for gp in [g for g, (seq, pr, ak) in s_['items'].items() if 'P' in seq and all(x is None for x in pr)]:
            del s_['items'][gp]
    allst[:] = [s_ for s_ in allst if s_['items']]
    for c in chains_out:
        c['stores'] = [s_ for s_ in c['stores'] if s_['items']]
    print('outlier prices removed', nout)
    for k, v in sorted(OUTL.items(), key=lambda x: -x[1])[:40]:
        print('  ', k, v)

    # ---- geo validation
    for s in allst:
        s['qcity'] = ncity(s['city'])
    # lokacije provjerene ručno (istoimena mjesta, granica): ne diraju se
    kp = os.path.join(RAW, 'geo_provjereno.txt')
    KEEP = set(open(kp).read().split()) if os.path.exists(kp) else set()
    bycity = {}
    for s in allst:
        if s['id'] in KEEP:
            continue
        if s['geo'] and s['qcity'] and valid(s['geo'][0], s['geo'][1]):
            bycity.setdefault(s['qcity'], []).append(s)
    fixed = bad = 0
    for s in allst:
        if s['id'] in KEEP and s['geo']:
            continue
        g = s['geo']
        ok = g is not None and valid(g[0], g[1])
        others = [o['geo'] for o in bycity.get(s['qcity'], []) if o is not s] if s['qcity'] else []
        cm = None
        if others:
            cm = (statistics.median([o[0] for o in others]), statistics.median([o[1] for o in others]))
            if len(others) >= 2 and sum(1 for o in others if km(o, cm) < 10) < len(others) / 2:
                cm = None
        if ok and cm and len(others) >= 2 and km(g, cm) > 18:
            ok = False
        if ok and cm and len(others) == 1 and g[2] == 2 and others[0][2] == 1 and km(g, cm) > 25:
            ok = False
        if not ok:
            FIX.append((s['id'], s['street'], s['city'], g, cm))
            if cm:
                s['geo'] = (cm[0], cm[1], 2)
                fixed += 1
            else:
                s['geo'] = None
                bad += 1
    print('geo fixed', fixed, 'no geo', bad)
    for x in FIX:
        print('   FIX', x)
    # jitter identical points
    seen = {}
    for s in allst:
        if not s['geo']:
            continue
        k = (round(s['geo'][0], 4), round(s['geo'][1], 4))
        n = seen.get(k, 0)
        seen[k] = n + 1
        if n:
            a = n * 2.39996
            r = 0.0011 * math.sqrt(n)
            s['geo'] = (s['geo'][0] + r * math.sin(a), s['geo'][1] + r * math.cos(a) / math.cos(math.radians(s['geo'][0])), s['geo'][2])

    # ---- encode output
    def ser_enc(pr, ak):
        out = []
        last = None
        for d in range(ND):
            v = None if pr[d] is None else ('%g' % pr[d]) + ('*' if ak[d] else '')
            if d == 0 or v != last:
                out.append((d, v))
            last = v
        return '|'.join(('' if d == 0 else str(d) + ':') + ('' if v is None else v) for d, v in out)

    vode_out = []
    for k in vlist:
        b, t, v, p = k.split('|')
        vode_out.append([b, int(t), float(v), int(p)])
    lanci = []
    stats = []
    for c in chains_out:
        tr = []
        for s in c['stores']:
            g = s['geo']
            its = []
            for gp in sorted(s['items']):
                seq, pr, ak = s['items'][gp]
                dflt = ''.join('P' if h else '-' for h in s['have'])
                its.append([gp, '' if seq == dflt else seq, ser_enc(pr, ak)])
            tr.append([s['id'].split(':', 1)[1], s['tip'], s['street'], s['city'],
                       round(g[0], 5) if g else None, round(g[1], 5) if g else None, g[2] if g else 0,
                       ''.join('1' if h else '0' for h in s['have']), its])
        lanci.append({'id': c['id'], 'ime': c['name'], 'boja': c['color'], 'dostupnost': c['method'], 'trgovine': tr})
        stats.append((c['id'], len(tr), sum(len(t[8]) for t in tr)))
    data = {'dani': DAYS, 'vode': vode_out, 'lanci': lanci}
    s = json.dumps(data, ensure_ascii=False, separators=(',', ':'))
    fn = os.path.join(OUT, 'trgovine-vode.json')
    open(fn, 'w', encoding='utf-8').write(s)
    print(stats, 'products', len(vlist), 'bytes', len(s.encode()))
    # unused products
    used = set()
    for c in lanci:
        for t in c['trgovine']:
            for it in t[8]:
                used.add(it[0])
    print('unused products', len(vlist) - len(used))


if __name__ == '__main__':
    main()
