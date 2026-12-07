"""Otkrivanje: koje cjenike benzinske postaje drže na webu i za koje datume."""
import json, os, re
from urllib.parse import urljoin
import requests

S = requests.Session()
S.headers['User-Agent'] = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36'
IZ = {
    'ina': 'https://www.ina.hr/cjenici/',
    'petrol': 'https://www.petrol.hr/maloprodajni-cjenici',
    'tifon': 'https://tifon.hr/hr/vozite-se-s-nama/popis-maloprodajnih-cijena',
    'lukoil': 'https://prices-lukoil-croatia.eu.lukoil.com/',
    'adria': 'https://www.adriaoil.hr/objava-cjenika/',
    'crodux': 'https://www.crodux-derivati.hr/cjenici/',
}
os.makedirs('out', exist_ok=True)
rez = {}
for k, u in IZ.items():
    try:
        r = S.get(u, timeout=60)
        h = r.text
        open(f'out/{k}.html', 'w', encoding='utf-8').write(h)
        links = sorted({urljoin(r.url, x) for x in re.findall(r'''(?:href|src|data-url)=["']([^"']+)["']''', h)})
        files = [l for l in links if re.search(r'\.(csv|xlsx?|json|zip|xml|txt)(\?|$)', l, re.I) or re.search(r'cjen|price|download', l, re.I)]
        dates = sorted(set(re.findall(r'(20\d\d[-_.]?\d\d[-_.]?\d\d|\d\d[-_.]\d\d[-_.]20\d\d)', ' '.join(files))))
        rez[k] = {'status': r.status_code, 'len': len(h), 'url': r.url, 'n_links': len(links), 'files': files[:80], 'n_files': len(files), 'datumi': dates[:60],
                  'api': sorted(set(re.findall(r'''["'](/?api/[^"']+|https?://[^"']*api[^"']*)["']''', h)))[:30]}
    except Exception as e:
        rez[k] = {'greska': str(e)}
json.dump(rez, open('out/otkrij_benz.json', 'w'), ensure_ascii=False, indent=1)
print(json.dumps({k: {x: v.get(x) for x in ('status', 'n_files', 'datumi', 'greska')} for k, v in rez.items()}, ensure_ascii=False, indent=1))
