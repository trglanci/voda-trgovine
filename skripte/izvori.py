"""Popisi datoteka s cjenicima po lancu za zadani dan.

Svaka funkcija vraća listu (ime_datoteke, url). Adrese i obrasci imena datoteka
provjereni su na javnim stranicama lanaca (za orijentaciju korišten je i otvoreni
projekt github.com/senko/cijene-api).
"""
import datetime as dt
import json
import re
from html import unescape
from urllib.parse import urljoin, unquote, quote

import requests

UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/131.0 Safari/537.36')
S = requests.Session()
S.headers.update({'User-Agent': UA, 'Accept-Language': 'hr,en;q=0.8'})


def get(url, **kw):
    r = S.get(url, timeout=kw.pop('timeout', 90), **kw)
    r.raise_for_status()
    return r


def hrefs(html, base, pat):
    out = []
    for h in re.findall(r'href="([^"]+)"', html):
        h = unescape(h)
        if re.search(pat, h, re.I):
            out.append(urljoin(base, h))
    return list(dict.fromkeys(out))


def ime(url):
    return unquote(url.split('/')[-1].split('?')[0])


def kaufland(d):
    base = 'https://www.kaufland.hr'
    html = get(base + '/akcije-novosti/popis-mpc.html').text
    m = re.search(r'data-component="AssetList"[^>]*data-props="([^"]+)"', html) or \
        re.search(r'data-props="([^"]+)"[^>]*data-component="AssetList"', html)
    props = json.loads(unescape(m.group(1)))
    lst = get(base + props['settings']['dataUrlAssets']).json()
    ds = (d.strftime('_%d_%m_%Y_'), d.strftime('_%d%m%Y_'), d.strftime('_%Y%m%d_'))
    return [(it['label'], base + it['path']) for it in lst
            if it.get('label') and it.get('path') and any(x in it['label'] for x in ds)]


def plodine(d):
    html = get('https://www.plodine.hr/info-o-cijenama').text
    zips = [u for u in hrefs(html, 'https://www.plodine.hr/', r'\.zip') if d.strftime('_%d_%m_%Y_') in u]
    return [(ime(u), u) for u in zips]


def ktc(d):
    base = 'https://www.ktc.hr/'
    html = get(base + 'cjenici').text
    stores = [urljoin(base, unescape(h)) for h in re.findall(r'href="(cjenici\?poslovnica=[^"]+)"', html)]
    out = []
    ds = d.strftime('%Y%m%d')
    for su in dict.fromkeys(stores):
        name = unquote(su.split('poslovnica=', 1)[1]).upper()
        if name.startswith(('RESTORAN ', 'PUTNICKA AGENCIJA', 'AUTOPRAONICA')):
            continue
        try:
            h = get(su).text
        except Exception:
            continue
        cand = []
        for u in hrefs(h, base, r'\.csv$'):
            m = re.search(r'-(\d{8})-(\d{6})\.csv$', u)
            if m and m.group(1) == ds and '-usluge-' not in u:
                cand.append((m.group(2), u))
        if cand:
            u = max(cand)[1]
            out.append((ime(u), u))
    return out


def metro(d):
    base = 'https://metrocjenik.com.hr/'
    html = get(base).text
    ds = d.strftime('%Y%m%d')
    return [(ime(u), u) for u in hrefs(html, base, r'\.csv') if '_' + ds + 'T' in ime(u)]


def ribola(d):
    base = 'https://ribola.hr/ribola-cjenici/'
    html = get(base + '?date=' + d.strftime('%d.%m.%Y')).text
    return [(ime(u), u) for u in hrefs(html, base, r'\.xml$')]


def roto(d):
    base = 'https://www.rotodinamic.hr/cjenici/'
    html = get(base).text
    ds = d.strftime('_%Y%m%d_')
    return [(ime(u), u) for u in hrefs(html, base, r'\.csv') if ds in ime(u)]


def spar(d):
    j = get('https://www.spar.hr/datoteke_cjenici/Cjenik' + d.strftime('%Y%m%d') + '.json').json()
    return [(f.get('name', ''), f.get('URL', '')) for f in j.get('files', []) if f.get('URL')]


def studenac(d):
    u = 'https://www.studenac.hr/cjenici/PROIZVODI-' + d.strftime('%Y-%m-%d') + '.zip'
    return [(ime(u), u)]


def tommy(d):
    base = 'https://spiza.tommy.hr/api/v2'
    j = get(base + '/shop/store-prices-tables?date=' + d.strftime('%Y-%m-%d') +
            '&page=1&itemsPerPage=200&channelCode=general').json()
    out = []
    for s in j.get('hydra:member', []):
        cid, fn = s.get('@id'), s.get('fileName')
        if cid and fn:
            if cid.startswith('/api/v2'):
                cid = cid[len('/api/v2'):]
            out.append((fn, base + cid))
    return out


LANCI = {'kaufland': kaufland, 'plodine': plodine, 'ktc': ktc, 'metro': metro, 'ribola': ribola,
         'roto': roto, 'spar': spar, 'studenac': studenac, 'tommy': tommy}
