import json, re, os

RAW = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'sirovo')
CHAINS = ['kaufland', 'plodine', 'ktc', 'metro', 'ribola', 'roto', 'spar', 'studenac', 'tommy']


def sn(t):
    t = [x for x in t if x]
    i = -1
    for j in range(len(t) - 1, -1, -1):
        if re.match(r'^\d+[a-zA-Z]?$|^bb$', t[j], re.I):
            i = j
            break
    if i < 0:
        return ' '.join(t), ''
    k = i + 1
    while k < len(t) and re.match(r'^[a-zA-Z]$', t[k]):
        k += 1
    return ' '.join(t[:k]), ' '.join(t[k:])


def addr(ch, lab):
    st = ci = ''
    if ch == 'kaufland':
        st, ci = sn(re.sub(r'^(Hipermarket|Supermarket)_', '', lab).replace('__', '. ').split('_'))
    elif ch == 'spar':
        m = re.match(r'supermarket_zagreb_nikole_jurisica_2a', lab)
        if m:
            return 'nikole jurisica 2a', 'zagreb'
        t = lab.split('_')[1:]
        ci = t[0] if t else ''
        st = ' '.join(t)
    elif ch == 'tommy':
        p = lab.split(', ')
        st = p[1] if len(p) > 1 else ''
        ci = re.sub(r'^\d{5}\s*', '', p[2] if len(p) > 2 else '')
    elif ch == 'plodine':
        t = lab.split('_')[1:]
        i = next((j for j, x in enumerate(t) if re.match(r'^\d{5}$', x)), len(t))
        st = ' '.join(t[:i])
        ci = ' '.join(t[i + 1:])
    elif ch in ('ribola', 'roto'):
        fx = {'Blato 3a,Baška voda null': ('Blato 3a', 'Baška Voda'), 'Gat SV.Duje Split': ('Gat Sv. Duje', 'Split'),
              'Mazuranicevo setaliste 49-51 Split': ('Mažuranićevo šetalište 49-51', 'Split'), 'Perkovića vlaka 31, VRSI': ('Perkovića vlaka 31', 'Vrsi'),
              'TN Medena Seget donji': ('TN Medena', 'Seget Donji'), 'Trg zrtava Domovinskog rata Brela': ('Trg žrtava Domovinskog rata', 'Brela'),
              'Vojka Krstulovica Split': ('Vojka Krstulovića', 'Split'), 'Zagrebacka ul.50 Makarska': ('Zagrebačka ulica 50', 'Makarska'),
              'Sv.Martin 11 -13 Podstrana': ('Sv. Martin 11-13', 'Podstrana'), 'Bartola Kašića 8 Dubrovnik,Mokošica': ('Bartola Kašića 8', 'Mokošica')}
        if lab.strip() in fx:
            return fx[lab.strip()]
        st, ci = sn(lab.split())
    elif ch == 'ktc':
        st, ci = sn((lab.split('| TRGOVINA-') + [''])[1].split())
    elif ch == 'metro':
        p = lab.replace('_', ' ').split(',')
        st = p[0]
        ci = re.sub(r' - .*$', '', p[1] if len(p) > 1 else '')
    elif ch == 'studenac':
        t = lab.split()
        j = len(t)
        while j > 0 and re.match(r'^[A-ZČĆŽŠĐ.\-()]+$', t[j - 1]) and not re.match(r'^(BB|B\.B\.)$', t[j - 1]):
            j -= 1
        if j == len(t):
            st, ci = sn(t)
        else:
            st, ci = ' '.join(t[:j]), ' '.join(t[j:])
    elif ch == 'krk':
        p = lab.split('_')
        ci = p[-1]
        st = ' '.join(p[1:-1])
    return re.sub(r'\s+', ' ', st).strip(), re.sub(r'\s+', ' ', ci).strip()


def load(ch):
    txt = open(os.path.join(RAW, ch + '.txt'), encoding='utf-8').read()
    lines = txt.split('\n')
    head = json.loads(lines[0])
    stores = []
    for l in lines[1:]:
        if not l.strip():
            continue
        f = l.split('~')
        if ch == 'kaufland':
            key, ad, lat, lon, lvl, have, zi, mask, exc, ty = f
            stores.append(dict(key=key, label=ad, addr=ad, lat=float(lat) if lat else None, lon=float(lon) if lon else None,
                               lvl=int(lvl) if lvl else None, have=have, zi=int(zi), mask=mask, exc=exc, ty=ty))
        else:
            key, lab, have, zi, mask, exc = f
            if 'mk' in head and mask != '':
                mask = head['mk'][int(mask)]
            s, c = addr(ch, lab)
            stores.append(dict(key=key, label=lab, street=s, city=c, have=have, zi=int(zi), mask=mask, exc=exc))
    return head, stores


if __name__ == '__main__':
    out = []
    for ch in ['plodine', 'tommy', 'ribola', 'ktc', 'metro', 'roto']:
        h, ss = load(ch)
        for s in ss:
            out.append([ch + ':' + s['key'], s['street'], s['city']])
    print(len(out))
    for x in out[:3] + out[150:153] + out[-25:]:
        print(x)
    json.dump(out, open('/home/claude/trgovine/obrada/geo_list.json', 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    print(os.path.getsize('/home/claude/trgovine/obrada/geo_list.json'))
