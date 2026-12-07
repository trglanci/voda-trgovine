"""Iz dnevnih sažetaka benzinskih složi povijest cijena voda: izlaz/benzinske.json.

Za svaku postaju i vodu čuva nizove [prvi dan, cijena, zadnji dan] (nova stavka samo kad se cijena promijeni)
i dane kad je postaja imala cjenik, pa stranica iz toga vidi kad je cijena promijenjena.
INA do 1. 12. 2026. u cjenicima nije iskazivala povratnu naknadu, pa se do tada dodaje 0,10 € po boci;
od 2. 12. INA ju sama uračunava (sve vode tada +0,10 €).
"""
import glob
import gzip
import json
import os

from obrada import water_key

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
IMENA = {'ina': 'INA', 'petrol': 'Petrol', 'tifon': 'Tifon', 'lukoil': 'Lukoil'}
NAKNADA = {'ina': (0.10, '2026-12-02')}  # iznos po boci, dan od kojega je lanac sam uračunava


def main():
    files = sorted(glob.glob(os.path.join(ROOT, 'podaci', 'benz', 'dani', '*.json.gz')))
    dani = [os.path.basename(f)[:10] for f in files]
    vode, postaje, cijene, imali = {}, {}, {}, {}
    for di, f in enumerate(files):
        snap = json.load(gzip.open(f))
        dan = dani[di]
        for ch, c in snap.items():
            keys = {}
            for bc, v in c['artikli'].items():
                k = water_key(*(v.split('|', 2) + ['', ''])[:3], ch)
                if k:
                    keys[bc] = k
            for sk, (lab, rows) in c['postaje'].items():
                postaje.setdefault(ch, {})[sk] = lab
                imali.setdefault(ch, {}).setdefault(sk, []).append(di)
                best = {}
                for r in rows:
                    k = keys.get(r[0])
                    if not k or r[1] is None or r[1] <= 0:
                        continue
                    nk = NAKNADA.get(ch)
                    p = float(r[1]) + (nk[0] * int(k.split('|')[3]) if nk and dan < nk[1] else 0)
                    p = round(p, 2)
                    if k not in best or p < best[k]:
                        best[k] = p
                for k, p in best.items():
                    vode[k] = vode.get(k, 0) + 1
                    s = cijene.setdefault(ch, {}).setdefault(sk, {}).setdefault(k, [])
                    if s and s[-1][1] == p:
                        s[-1][2] = di          # ista cijena: produži niz
                    else:
                        s.append([di, p, di])  # [prvi dan, cijena, zadnji dan]
    # zbijeni oblik: voda -> indeks
    vk = sorted(vode, key=lambda k: (float(k.split('|')[2]), int(k.split('|')[3]), k))
    vi = {k: i for i, k in enumerate(vk)}
    out = {'dani': dani, 'lanci': IMENA, 'naknada': {c: {'iznos': v[0], 'uracunava_od': v[1]} for c, v in NAKNADA.items()},
           'vode': [k.split('|') for k in vk],
           'postaje': {ch: {sk: [lab, ''.join('1' if i in set(imali[ch][sk]) else '0' for i in range(len(dani)))]
                            for sk, lab in st.items()} for ch, st in postaje.items()},
           'cijene': {ch: {sk: {vi[k]: s for k, s in w.items()} for sk, w in st.items()} for ch, st in cijene.items()}}
    os.makedirs(os.path.join(ROOT, 'izlaz'), exist_ok=True)
    fn = os.path.join(ROOT, 'izlaz', 'benzinske.json')
    json.dump(out, open(fn, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    print('dani', len(dani), 'vode', len(vk), 'postaje', {ch: len(v) for ch, v in postaje.items()}, 'KB', os.path.getsize(fn) // 1024)


if __name__ == '__main__':
    main()
