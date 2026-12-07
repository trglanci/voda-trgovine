"""Otkrivanje 3: INA arhiva i Lukoil CSV."""
import json, os, re
from urllib.parse import unquote
import requests
S = requests.Session()
S.headers['User-Agent'] = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36'
os.makedirs('out', exist_ok=True)
rez = {}
for q in ['date=20261201', 'date=20261206', 'date=20261201&page=2', 'date=20261120']:
    r = S.get('https://www.ina.hr/wp-json/ina/v1/price-lists?' + q, timeout=60)
    rez['ina ' + q] = r.text[:1200]
h = S.get('https://prices-lukoil-croatia.eu.lukoil.com/', timeout=60).text
href = [x for x in re.findall(r'HREF="(/[^"]+\.csv)"', h, re.I) if '%23ROBA%23' in x or '#ROBA#' in x][-1]
b = S.get('https://prices-lukoil-croatia.eu.lukoil.com' + href, timeout=60).content
rez['lukoil_url'] = href
rez['lukoil_head'] = b[:1500].decode('utf-8', 'replace')
t = b.decode('utf-8', 'replace')
rez['lukoil_voda'] = [l for l in t.splitlines() if re.search(r'JAMNICA|JANA|VODA|CETINA|STUDENA', l, re.I)][:15]
json.dump(rez, open('out/otkrij_benz3.json', 'w'), ensure_ascii=False, indent=1)
