"""Otkrivanje 2: INA API, Tifon arhiva, Petrol CSV, Adria."""
import json, os, re
import requests

S = requests.Session()
S.headers['User-Agent'] = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36'
os.makedirs('out', exist_ok=True)
rez = {}
def probe(k, u, n=3000, **kw):
    try:
        r = S.get(u, timeout=60, **kw)
        rez[k] = {'url': u, 'status': r.status_code, 'ct': r.headers.get('content-type'), 'len': len(r.content), 'head': r.text[:n]}
        return r
    except Exception as e:
        rez[k] = {'url': u, 'greska': str(e)}

r = probe('ina', 'https://www.ina.hr/wp-json/ina/v1/price-lists', 6000)
for q in ['?date=2026-12-01', '?date=01.12.2026', '?datum=2026-12-01', '?date=2026-11-01']:
    probe('ina' + q, 'https://www.ina.hr/wp-json/ina/v1/price-lists' + q, 2500)
for d in ['20261206', '20261201', '20261120', '20261107']:
    probe('tifon' + d, 'https://tifon.hr/images/tifon/price-lists/%s/products/' % d, 1500)
probe('tifon_page_date', 'https://tifon.hr/hr/vozite-se-s-nama/popis-maloprodajnih-cijena?date=2026-12-01', 500)
h = open('out/petrol.html', encoding='utf-8').read() if os.path.exists('out/petrol.html') else S.get('https://www.petrol.hr/maloprodajni-cjenici', timeout=60).text
m = re.search(r'https://www\.petrol\.si/cos/store-documents/[0-9a-f-]+\.csv\?api_key=noapikey', h)
if m:
    probe('petrol_csv', m.group(0), 1500)
i = h.find(m.group(0)) if m else -1
rez['petrol_ctx'] = h[max(0, i - 1500):i + 300] if i >= 0 else ''
rez['petrol_dates'] = sorted(set(re.findall(r'\d{1,2}\.\s?\d{1,2}\.\s?20\d\d', h)))[:40]
probe('adria', 'https://www.adriaoil.hr/objava-cjenika/', 2000)
probe('crodux', 'https://crodux-derivati.hr/', 500)
json.dump(rez, open('out/otkrij_benz2.json', 'w'), ensure_ascii=False, indent=1)
print(json.dumps({k: (v.get('status'), v.get('len'), v.get('greska')) if isinstance(v, dict) else len(v) for k, v in rez.items()}, ensure_ascii=False, indent=1))
