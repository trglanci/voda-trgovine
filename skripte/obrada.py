"""Čitanje cjenika (CSV/XML) i prepoznavanje voda.

Preneseno iz skripti koje su se izvodile u pregledniku (common.js, classify.js,
bundle2.js, studenac.js), s istim pravilima.
"""
import math
import re
import unicodedata

A = re.A
I = re.I

INCL = re.compile(r'VOD[AEI]\b|MIN\.?\s?VOD|MINER|IZVORSK|\bJANA\b|JAMNICA|STUDENA\b|CETINA|R[OÖ]MERQUELLE|RADENSKA|DONAT\b|PELLEGRINO|PANNA|EVIAN|VITTEL|SMARTWATER|\bZALA\b|\bKALA\b|KALNI[CČ]K|LIPI[CČ]K|SVETI ROK|STUDENAC|PERRIER|MIVELA|KNJAZ|\bVOSS\b|\bFIJI\b', A | I)
EXCL = re.compile(r'TOALET|MICEL|KOLONJ|TERMAL|ZA LICE|GLA[CČ]|PEGL|ZA USTA|RU[ŽZ]IN|PARFEM|EAU DE|[ŠS]AMPON|\bGEL\b|KREMA|U VODI|SALAMUR|BOJLER|FILTER|ZA PSE|AKVARIJ|DETERD|OMEK[ŠS]|RUBLJ|SREDSTV|DEZODOR|OSVJE[ŽZ]|LED\.?\s?[CČ]AJ|LEDENI|[CČ]AJ\b|ICE ?TEA|CEDEVITA|\bSOK\b|NEKTAR|SIRUP|TONIK|TONIC|PIVO|\bVINO\b|SLADOLED|BOMBON|[CČ]OKOL|LIMUN|JAGOD|NARAN|VITAMIN|BAZG|KIWANO|MENT[AE]|BRESKV|MALIN|GUAV|LIMET|GREJP|SENSATION|BOTANICA|EMOTION|FUNCTION|IZOTON|ENERG|OKUS|AROM|ARONIJ|BOROVNIC|JABUK|MANGO|MARAKUJ|KOKOS|ALOE|LEMON|ORANGE|BERRY|PEACH|CHERRY|VI[ŠS]NJ|[ŠS]UMSK|DESTIL|DEMINERAL|PROTEIN|KOLAGEN|COLLAGEN|IMMUNO|HAPPY|REFRESH|DETOX|ANTIOX|FLAVO|KRASTAV|[ŠS]IPAK|\bNAR\b|GRO[ŽZ]|DINJ|LUBENIC|ANANAS|BANAN|KRU[ŠS]K|MARELIC|[ŠS]LJIV|RIBIZ|BRUSNIC|TROPIC|CITRUS|HIBISK|[ĐD]J?UMBIR|KAMILIC|ZELENI', A | I)


def dec(b):
    try:
        t = b.decode('utf-8')
    except UnicodeDecodeError:
        t = b.decode('cp1250', errors='replace')
    return t.lstrip('﻿')


def split_line(l, d):
    if '"' not in l:
        return l.split(d)
    o, c, q, i = [], '', False, 0
    while i < len(l):
        h = l[i]
        if q:
            if h == '"':
                if i + 1 < len(l) and l[i + 1] == '"':
                    c += '"'
                    i += 1
                else:
                    q = False
            else:
                c += h
        elif h == '"':
            q = True
        elif h == d:
            o.append(c)
            c = ''
        else:
            c += h
        i += 1
    o.append(c)
    return o


def nm(x):
    x = unicodedata.normalize('NFD', (x or '').lower())
    x = ''.join(ch for ch in x if not unicodedata.combining(ch))
    return re.sub(r'\s+', ' ', x).strip()


def num(s):
    if s is None:
        return None
    s = re.sub(r'[€\s]', '', str(s))
    if not s:
        return None
    if ',' in s and '.' in s:
        s = s.replace('.', '').replace(',', '.')
    else:
        s = s.replace(',', '.')
    m = re.match(r'^[+-]?(\d+\.?\d*|\.\d+)([eE][+-]?\d+)?', s)
    if not m:
        return None
    v = float(m.group(0))
    return v if math.isfinite(v) else None


def columns(H):
    h = [nm(x) for x in H]

    def f(inc, exc=None):
        for i, x in enumerate(h):
            if re.search(inc, x) and not (exc and re.search(exc, x)):
                return i
        return -1
    bc = next((i for i, x in enumerate(h) if re.match(r'^(barkod|barkod artikla|barkod_artikla|ean)$', x)), -1)
    if bc < 0:
        bc = f(r'barkod|ean')
    return dict(name=f(r'naziv', r'posebn|oblik'), brand=f(r'marka|brand'), qty=f(r'neto'), bc=bc,
                price=f(r'^(mpc|maloprod|mp\.? ?cijen)', r'jedinic|jm|mjer|posebn|poseb|akc|najniz|sidren|bazn|30|0205|1009'),
                spec=f(r'posebn|akc', r'naziv|jedinic|mjer|jm'), avail=f(r'dostup'), code=f(r'sifra'),
                unit=f(r'jedinic|^jm$|^j\.? ?mj|mjer', r'cijen|mpc|maloprod|naziv'))


def avail(v):
    v = nm(v)
    if not v:
        return ''
    return 0 if re.search(r'nedostup|^ne$|^n$|^0$|nema', v) else 1


def keep(name, brand, qty, bc, pr, spv, a, out, cat, code=''):
    """Doda redak (barkod, cijena, akcija, dostupnost) ako je artikl voda-kandidat."""
    if re.search(r'E\+', bc or '', I) and code:
        bc = 'R' + code.strip()  # Roto: barkod u Excel zapisu, koristi se šifra
    if not bc or not INCL.search(name + ' ' + brand) or EXCL.search(name):
        return
    p, s = num(pr), num(spv)
    if p is None and s is None:
        return
    ak = 0
    if s is not None and s > 0 and (p is None or s < p):
        p, ak = s, 1
    bc = re.sub(r'^0+(?=\d{8,})', '', bc)
    if bc not in cat:
        cat[bc] = '|'.join([name.strip(), brand.strip(), qty.strip()])
    out.append([bc, p, ak, a])


def _q(q, u):
    q = q or ''
    return q.strip() + ' ' + u.strip() if q and u and not re.search(r'[A-Za-z]', q) else q


def parse_csv(t, cat):
    L = re.split(r'\r?\n', t)
    h0 = L[0]
    d = sorted([';', '\t', ','], key=lambda x: -len(h0.split(x)))[0]
    c = columns(split_line(h0, d))
    out = []
    n = 0
    for l in L[1:]:
        if not l:
            continue
        n += 1
        if not INCL.search(l):
            continue
        x = split_line(l, d)
        g = lambda k: (x[c[k]] if 0 <= c[k] < len(x) else '') or ''
        q = g('qty') if c['qty'] >= 0 else ''
        if c['unit'] >= 0 and q and not re.search(r'[A-Za-z]', q):
            q = q.strip() + ' ' + g('unit').strip()
        keep(g('name'), g('brand') if c['brand'] >= 0 else '', q,
             g('bc').strip().strip("'").strip(), g('price'), g('spec') if c['spec'] >= 0 else None,
             avail(g('avail')) if c['avail'] >= 0 else '', out, cat, g('code') if c['code'] >= 0 else '')
    return n, out


def tg(b, k):
    m = re.search('<' + k + '>([^<]*)</' + k + '>', b)
    return m.group(1) if m else ''


def parse_xml(t, cat):
    out = []
    n = 0
    for m in re.finditer(r'<Proizvod>([\s\S]*?)</Proizvod>', t):
        n += 1
        b = m.group(1)
        if not INCL.search(b):
            continue
        name = tg(b, 'NazivProizvoda').replace('&amp;', '&')
        bc = tg(b, 'Barkod').strip() or ('S' + tg(b, 'SifraProizvoda').strip())
        keep(name, tg(b, 'MarkaProizvoda'), _q(tg(b, 'NetoKolicina'), tg(b, 'JedinicaMjere')), bc, tg(b, 'MaloprodajnaCijena'),
             tg(b, 'MaloprodajnaCijenaAkcija'), '', out, cat)
    return n, out


# ---------- prepoznavanje vode: marka|gazirana|volumen|pakiranje ----------
S_EXCL = re.compile(r'KUHAL|ČAŠ|CASA\b|POTISK|GURA[ČC]|ODVOD|ODČEP|ODCEP|UREĐ|UREDJ|SISTEM|OLOV|MINERVA|COTTA|DESERT|ČISTA[ČC]|CISTAC|POSTOLJ|TUNA|ARANCIATA|LIMONATA|GINGER|PRO-?SPORT|ROS\.|RU[ŽZ]|PLIN|BOCA ZA|TERMOS|FILTAR|SPREMNIK|PUMP|HLADNJAK|APARAT|DOZATOR|AUTOMAT|PRA[ŠS]AK|KREM|SAPUN|LOSION|TONIK|SPRAY|SPREJ|ULJE|OCAT|SOL\b|JUHA|KONZERV|GRAŠ|GRAH|KUKURUZ|MASLIN|PAPRIK|KAPAR|SIR\b|MOZZAR|BURRAT|LOPT|IGRAČ|PI[ŠS]TOL|BALON|HRAN[AE] ZA|ZA PSE|ZA MAČ|POSIP|SVIJE|MIRIS|ARTIČOK|GLJIV|KISELI|KRASTAVC|CIKL|PAPAR', A)
S_INCL = re.compile(r'VOD|MIN\.?\s?V|MINER|IZVOR|STOLN|KISELJ|JANA|JAMNICA|STUDEN|CETINA|R[OÖ]MERQ|RADENSKA|DONAT|PELLEGRINO|PANNA|EVIAN|VITTEL|SMARTWATER|ZALA|KALA\b|KALNI|LIPI[ČC]|SVETI ROK|PERRIER|MIVELA|KNJAZ|VOSS|FIJI|DINARA', A)


def is_water(name, brand, qty):
    U = (name or '').upper()
    if S_EXCL.search(U) or not S_INCL.search(U):
        return False
    return bool(re.search(r'\d\s*(L|LIT|LITR\w*|ML|CL)\b|\dL\b|\d,\d+\s*L', U, A) or re.search(r'\bL\b|ML|LIT', qty or '', A | I)
                or (re.search(r'(?<![\d.,])(0|[1-9]\d?)[.,]\d{1,3}(?![\d.,])', U, A)
                    and any(r.search(U.replace('Ö', 'O')) for _, r, _ in BR)))


BR = [('San Benedetto', r'BENEDETTO', 0), ('Hipp', r'\bHIPP\b', 0), ('Römerquelle', r'R(O|OE|Ö)MERQ', 0),
      ('San Pellegrino', r'PELLEGRINO|S\.\s?PELL', 1), ('Acqua Panna', r'PANNA', 0), ('Jamnica', r'JAMNICA', 1),
      ('Jana', r'\bJANA\b', 0), ('Lipički studenac', r'LIPI[CČ]K', 1), ('Studenac', r'STUDENAC', 1),
      ('Studena', r'STUDENA\b', 0), ('Cetina Dinara', r'DINARA', 1), ('Cetina', r'CETINA|CETI\.', 0),
      ('Radenska', r'RADENSKA', 1), ('Donat Mg', r'DONAT', 1), ('Perrier', r'PERRIER', 1), ('Evian', r'EVIAN', 0),
      ('Vittel', r'VITTEL', 0), ('Smartwater', r'SMARTWATER', 0), ('Fiji', r'FIJI', 0), ('Voss', r'\bVOSS\b', 0),
      ('Zala', r'\bZALA\b', 0), ('Kala', r'\bKALA\b', 0), ('Kalnička', r'KALNI[CČ]K', 1), ('Sveti Rok', r'SVETI ROK', 0),
      ('Mivela', r'MIVELA', 1), ('Knjaz Miloš', r'KNJAZ', 1), ('Sarajevski kiseljak', r'SARAJ', 1),
      ('Rioba', r'RIOBA', 0), ('Aro', r'\bARO\b', 0),
      ('Leda', r'\bLEDA\b', 0), ('Viva', r'\bVIVA\b', 0), ('Sara', r'\bSARA\b', 0), ('Santa', r'\bSANTA\b', 0),
      ('Goda', r'\bGODA\b', 0), ('Prolom', r'PROLOM', 0), ('Elan', r'\bELAN\b', 0), ('Vitea', r'VITEA', 0)]
BR = [(n, re.compile(p, A), g) for n, p, g in BR]


def pfloat(s):
    m = re.match(r'^\s*[+-]?(\d+\.?\d*|\.\d+)', s)
    return float(m.group(0)) if m else float('nan')


def title(b):
    return re.sub(r'(^|[\s\-])(\S)', lambda m: m.group(1) + m.group(2).upper(), b.lower())


COMPANY = re.compile(r'D\.?\s?O\.?\s?O\b|\bD\.D\b|\bJ\.D\.O\.O|\bDOO\b|\bGMBH\b|\bS\.P\.A|\bCMW\b|HBC|\bPLUS\b|TRADE|COMMERCE')


def water_key(name, brand, qty, chain):
    U0 = (name or '').upper()
    if re.search(r'JOUET|BRUT\b|PLAVAC|ROKO\b|SAUVIGN|TRAMIN|SPARR|ZDJELA|MICE\.|MICEL|BIONSEN|OSHEE|GAJBA|NOSILJK|^BOCA\b|PALETA|\bSODA\b|HOT DOG|PJENU|NAPOLEON|^DEZ\.|PARF|SILAN|AQUARIUS|VIT\. VODA|FR\. PROT|\bMENI\b|\bMENU\b', U0, A):
        return None
    if not is_water(name, brand, qty):
        return None
    U = U0.replace('Ö', 'O')
    if re.search(r'\bLIM\b|LIM\.|LIM\d|LI\.|ZA ISP|USTA|KUH\.|ARANT|GINGER|\bAROM|TONIC|VR[ČC]|PRO[ČC]|\bMIC\.|NAPITAK|VITA\.|PI[ĆC]E\b|ANTISTRE|FOCUS|IMMUNIT|ALKALN|KISIK', U, A):
        return None
    use_brand = chain != 'studenac'  # Studenčeva robna marka "STUDENAC" nije voda Studenac
    BU = (brand or '').upper()
    b = d = None
    for n_, re_, g in BR:  # prvo po nazivu, pa tek onda po marki (marka je često distributer)
        if re_.search(U):
            b, d = n_, g
            break
    if not b and use_brand and not COMPANY.search(BU):
        for n_, re_, g in BR:
            if re_.search(BU):
                b, d = n_, g
                break
    if not b:
        br = (brand or '').strip()
        if use_brand and br and not re.match(r'^(VODA|PRIRODNA|MINERALNA)', br, I) and not COMPANY.search(br.upper()):
            b = br
        else:
            w = re.sub(r'^(VODA|MIN\.?|MINERALNA|PRIRODNA|IZVORSKA|STOLNA|GAZ\.?|NEGAZ\.?|GAZIRANA|NEGAZIRANA|G\.|N\.)\s+', '', U)
            w = re.sub(r'^(VODA|MIN\.?|MINERALNA|PRIRODNA|IZVORSKA|STOLNA|GAZ\.?|NEGAZ\.?|GAZIRANA|NEGAZIRANA|G\.|N\.)\s+', '', w)
            m = re.match(r'^[A-ZČĆŽŠĐ\-]+', w)
            b = m.group(0) if m else 'Voda'
        b = title(b)
    if re.search(r'NEGAZ|\bNEG\b|NEG\.|BEZ CO2|\bSTILL|NATUR|NEGAS|\bN\.', U, A):
        t = 0
    elif re.search(r'GAZ|CO2|SPARK|FRIZZ|PJENU|PERLAT|\bG\.', U, A):
        t = 1
    elif d is not None:
        t = d
    else:
        t = 0
    U2 = re.sub(r'(\d),(\d)', r'\1.\2', U)
    vm = re.search(r'(\d+(?:\.\d+)?)\s*(ML|CL|LIT|L)(?![A-Z])', U2)
    vol = None
    if vm:
        vol = float(vm.group(1))
        if vm.group(2) == 'ML':
            vol /= 1000
        if vm.group(2) == 'CL':
            vol /= 100
    if vol is None:
        dm = re.search(r'(?<![\d.])(0\.\d+|[1-9]\d?\.\d+)(?![\d.])', U2)
        if dm:
            vol = float(dm.group(1))
    q = str(qty or '')
    qn = pfloat(re.sub(r'^\.', '0.', q.replace(',', '.', 1)))
    ql = qn / 1000 if re.search('ML', q, I) else qn
    if vol is None and math.isfinite(ql) and 0 < ql <= 20:
        vol = ql
    if vol is None or vol < 0.1 or vol > 20:
        return None
    vol = round(vol * 1000) / 1000
    pack = 1
    for pat, f in ((r'(\d+)\s*\+\s*(\d+)', lambda m: int(m.group(1)) + int(m.group(2))),
                   (r'(\d+)\s*[X×*]\s*\d', lambda m: int(m.group(1))),
                   (r'\d\s*L?\s*[X×*]\s*(\d+)', lambda m: int(m.group(1))),
                   (r'(\d+)\s*/\s*1\b', lambda m: int(m.group(1))),
                   (r'(\d+)\s*-?\s*(KOM|PAK|PACK)\b', lambda m: int(m.group(1)))):
        m = re.search(pat, U2, A)
        if m:
            pack = f(m)
            break
    else:
        if chain != 'studenac' and math.isfinite(ql) and re.search('L', q, I) and ql / vol >= 1.9:
            pack = round(ql / vol)
    if pack < 1 or pack > 24:
        return None
    v = ''
    if 'PREMIUM' in U:
        v += ' Premium'
    if 'JUNIOR' in U:
        v += ' Junior'
    if 'KIDS' in U:
        v += ' Kids'
    if 'BLAGO' in U:
        v += ' blago gazirana'
    if re.search(r'S\.?\s?[ČC](?![A-ZČĆŽŠĐ])|SPORT|SP\.?\s?[ČC]EP', U, A):
        v += ' (sportski čep)'
    if re.search(r'\bNB\b|\bNEP\b|STAKL|\bPOV\b|POV\.|POVRATN|\bPB\b|\bGL\b|GLASS', U, A):
        v += ' (staklena boca)'
    k = '%s%s|%d|%s|%d' % (b, v, t, ('%g' % vol), pack)
    if 'NEPOVR' in U0 and 'staklena' not in k:
        p = k.split('|')
        p[0] += ' (staklena boca)'
        k = '|'.join(p)
    return k
