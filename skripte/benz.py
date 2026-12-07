"""Benzinske postaje: preuzmi cjenike za jedan dan i spremi samo vode.

python benz.py 2026-12-07 [lanci...]  ->  ../podaci/benz/dani/2026-12-07.json.gz
{lanac: {"postaje": {oznaka: [naziv, [[barkod, cijena, akcija, dostupno], ...]]}, "artikli": {barkod: "naziv|marka|količina"},
         "datoteka": n, "greske": [...]}}
"""
import datetime as dt
import gzip
import json
import os
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from html import unescape
from urllib.parse import quote, unquote

from izvori import get, S
from obrada import dec, parse_csv, water_key

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
LANCI = ['ina', 'petrol', 'tifon', 'lukoil']


def ina(d):
    out, page, pages = [], 1, 1
    while page <= pages:
        j = get('https://www.ina.hr/wp-json/ina/v1/price-lists?date=%s&page=%d' % (d.strftime('%Y%m%d'), page)).json()
        if j.get('date') != d.strftime('%Y%m%d'):
            print('  ina: traženi datum', d, 'odgovor', j.get('date'))
            return []
        pages = j.get('pages', 1)
        for f in j.get('files', []):
            n = f['name']
            if '_USLUGE_' not in n and re.search(r'_S\d+_', n):  # noviji nazivi imaju _ROBA_, stariji ne
                out.append((n, f['url']))
        page += 1
    return out


def ina_postaja(n):
    m = re.match(r'^(?:\d{11}_)?(.*?)_(S\d+)_', n)
    if not m:
        return None
    lab = re.sub(r'^(Benzinska_postaja_i_prodavaonica|Benzinska_postaja|MPM|FC)_', '', m.group(1)).replace('_', ' ')
    return m.group(2), lab


def lukoil(d):
    base = 'https://prices-lukoil-croatia.eu.lukoil.com/'
    h = get(base).text
    ds = d.strftime('%Y%m%d')
    out = []
    for href in re.findall(r'HREF="(/[^"]+\.csv)"', h, re.I):
        n = unquote(href[1:])
        if '#ROBA#' in n and n.split('#')[-1].startswith(ds):
            out.append((n, base + href[1:]))
    return out


def lukoil_postaja(n):
    p = n.split('#')
    return (p[3], p[2].replace('_', ' ')) if len(p) > 5 else None


TIFON_PAGE = 'https://tifon.hr/hr/vozite-se-s-nama/popis-maloprodajnih-cijena/'


def tifon(d):
    h = get(TIFON_PAGE).text
    links = sorted({unescape(x) for x in re.findall(r'href="([^"]*/price-lists/\d{8}/products/[^"]+\.csv)"', h)})
    links = [l if l.startswith('http') else 'https://tifon.hr' + ('' if l.startswith('/') else '/') + l for l in links]
    ds, dd = d.strftime('%Y%m%d'), d.strftime('%d-%m-%Y')
    out = []
    for l in links:
        m = re.search(r'/price-lists/(\d{8})/products/(.*)-(\d{2}-\d{2}-\d{4})-(\d{4})\.csv$', l)
        if not m:
            continue
        if m.group(1) == ds:
            out.append((m.group(2), l))
        else:  # starija arhiva: ista postaja, drugi datum (vrijeme objave pokušavamo nekoliko)
            for hhmm in [m.group(4), '0600', '0500', '0700', '0000']:
                out.append((m.group(2), l[:m.start(1)] + ds + '/products/' + m.group(2) + '-' + dd + '-' + hhmm + '.csv'))
    return out


def tifon_postaja(n):
    m = re.match(r'^benzinska-postaja-(.*)-(\d{3}t)-\d{3}$', n)
    return (m.group(2).upper(), m.group(1).replace('-', ' ')) if m else (n, n)


def petrol(d):
    if d != dt.datetime.now(dt.timezone(dt.timedelta(hours=1))).date():
        return []  # Petrol objavljuje samo današnji cjenik
    h = get('https://www.petrol.hr/maloprodajni-cjenici').text
    out = []
    for blk in re.split(r'data-location-item', h)[1:]:
        m = re.search(r'data-location-search="([^"]+)"', blk)
        u = re.search(r'href="\s*(https://www\.petrol\.si/cos/store-documents/[^"\s]+\.csv[^"\s]*)\s*"', blk)
        if m and u:
            out.append((unescape(m.group(1)), unescape(u.group(1))))
    return out


def petrol_postaja(n):
    p = [x.strip() for x in n.split('|')]
    return (p[-1], p[0]) if len(p) > 1 else (n, n)


IZ = {'ina': (ina, ina_postaja), 'lukoil': (lukoil, lukoil_postaja), 'tifon': (tifon, tifon_postaja), 'petrol': (petrol, petrol_postaja)}


def preuzmi(url):
    try:
        r = S.get(url, timeout=120)
        if r.status_code != 200:
            return None, 'HTTP %d' % r.status_code
        return r.content, None
    except Exception as e:
        return None, repr(e)[:150]


def obradi(ch, d):
    lst, post = IZ[ch][0](d), IZ[ch][1]
    cat, st, err = {}, {}, []
    with ThreadPoolExecutor(8) as ex:
        res = list(ex.map(lambda f: (f, preuzmi(f[1])), lst))
    for (name, url), (b, e) in res:
        k = post(name)
        if not k or k[0] in st:
            continue
        if e:
            if ch != 'tifon':
                err.append(name[:80] + ' ' + e)
            continue
        n, rows = parse_csv(dec(b), cat)
        st[k[0]] = [k[1], rows]
    ok = {bc for bc, v in cat.items() if water_key(*(v.split('|', 2) + ['', ''])[:3], ch)}
    for v in st.values():
        v[1] = [r for r in v[1] if r[0] in ok]
    return dict(postaje=st, artikli={bc: v for bc, v in cat.items() if bc in ok}, datoteka=len(lst), greske=err[:30])


def main():
    d = dt.date.fromisoformat(sys.argv[1])
    lanci = sys.argv[2:] or LANCI
    fn = os.path.join(ROOT, 'podaci', 'benz', 'dani', d.isoformat() + '.json.gz')
    os.makedirs(os.path.dirname(fn), exist_ok=True)
    snap = json.load(gzip.open(fn)) if os.path.exists(fn) else {}
    for ch in lanci:
        try:
            r = obradi(ch, d)
        except Exception as e:
            print(ch, 'GREŠKA', repr(e)[:200])
            continue
        n = len(r['postaje'])
        print('%s %s: %d postaja, %d voda, %d redaka, %d grešaka' % (d, ch, n, len(r['artikli']), sum(len(v[1]) for v in r['postaje'].values()), len(r['greske'])))
        if n:
            snap[ch] = r
    if snap:
        with gzip.open(fn, 'wt', encoding='utf-8') as f:
            json.dump(snap, f, ensure_ascii=False, separators=(',', ':'))


if __name__ == '__main__':
    main()
