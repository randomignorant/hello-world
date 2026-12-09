# -*- coding: utf-8 -*-
"""Kur'an'da en sik gecen kelimeleri sayar, anlamlarla birlestirir, index.html'e gomer.

Girdi dosyalari (repoya konmadi, indirilir):
  1) PyPI 'qurancorpus' 0.2.1 egg'i icindeki qurancorpus/quranic-corpus-morpology.xml
     (Quranic Arabic Corpus morfoloji v0.1, Kais Dukes, GNU GPL; metin: Tanzil).
     Bu dosyada her surenin SON ayeti eksik (114 ayet).
  2) npm 'quran-search-engine' 0.4.0 paketindeki dist/index.mjs (icinde Tanzil tabanli
     quran.json var). Sadece eksik 114 ayetin kelimelerini tamamlamak icin kullanilir:
     her kelime, corpus'ta ayni yazilisla gecen kelimenin cozumlemesini alir.

Kullanim: python3 build.py <corpus.xml> <index.mjs>
Birim sayimi: on ekler (vav, fe, bi, li, le, e, ke, se, ya), govdeler ve zamir ekleri ayri
birimdir; 'el-' takisi ve hurufu mukattaa sayilmaz.
"""
import sys, os, re, json, html, collections, unicodedata
import xml.etree.ElementTree as ET
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from anlamlar import A, kategori

HERE = os.path.dirname(os.path.abspath(__file__))
XML, MJS = sys.argv[1], sys.argv[2]

# ---------- yazi normallestirme ----------
STRIP = set(range(0x0610, 0x061B)) | set(range(0x06D6, 0x06EE)) | {0x0670, 0x0653, 0x0654, 0x0655, 0x0640, 0x0305}
MAP = {0x0671: 'ا', 0x06CC: 'ي', 0x0649: 'ي', 0x06E1: 'ْ', 0x0672: 'ا', 0x0673: 'ا', 0x06A9: 'ك',
       0x08F0: 'ً', 0x08F1: 'ٌ', 0x08F2: 'ٍ'}
def norm(t):
    t = t.replace('َۢ', 'ً').replace('ُۢ', 'ٌ').replace('ِۭ', 'ٍ').replace('ِۢ', 'ٍ')
    out = []
    for ch in t:
        o = ord(ch)
        if o in MAP: out.append(MAP[o])
        elif o not in STRIP: out.append(ch)
    res, cur, marks = [], '', []
    for ch in ''.join(out):
        if unicodedata.combining(ch): marks.append(ch)
        else:
            if cur or marks: res.append(cur + ''.join(sorted(marks)))
            cur, marks = ch, []
    res.append(cur + ''.join(sorted(marks)))
    return ''.join(res)
def skel(t):
    t = ''.join(c for c in norm(t) if not unicodedata.combining(c))
    return t.replace('أ', 'ا').replace('إ', 'ا').replace('آ', 'ا')

# ---------- veri ----------
def load_corpus():
    r = ET.parse(XML).getroot(); out = []
    for ch in r.iter('chapter'):
        for v in ch.iter('verse'):
            for w in v.iter('word'):
                out.append((int(ch.get('number')), int(v.get('number')), w.get('token'), html.unescape(w.get('morphology'))))
    return out
def load_npm():
    s = open(MJS, encoding='utf-8').read()
    i = s.find('// src/data/quran.json'); j = s.find('// src/data/', i + 10)
    rows = re.findall(r'sura_id: (\d+),\s*aya_id_display: "(?:[^"\\]|\\.)*",\s*uthmani: "((?:[^"\\]|\\.)*)",\s*gid: \d+,\s*aya_id: (\d+),', s[i:j])
    return [(int(a), int(c), json.loads('"' + b + '"')) for a, b, c in rows]

def all_words():
    w = load_corpus(); have = {(c, a) for c, a, *_ in w}
    lk = collections.defaultdict(collections.Counter)
    for c, a, t, m in w: lk[norm(t)][m] += 1
    out = [(t, m, False) for c, a, t, m in w]; st = collections.Counter()
    for c, a, u in load_npm():
        if (c, a) in have: continue
        for tok in u.split():
            k = norm(tok)
            if not k.strip() or tok == '۩': continue
            m = None
            if k in lk: m = lk[k].most_common(1)[0][0]; st['tam'] += 1
            else:
                for p, tag in (('وَ', 'wa+'), ('فَ', 'fa+')):
                    if k.startswith(p) and k[len(p):] in lk:
                        m = tag + ' ' + lk[k[len(p):]].most_common(1)[0][0]; st['onek'] += 1; break
            if m is None: st['cozulemedi'] += 1
            out.append((tok, m, True))
    return out, st

def parse(m):
    pre, stems, suf, cur = [], [], [], None
    for tk in m.split():
        if tk.startswith('POS:'): cur = {'pos': tk[4:], 'lem': None, 'root': None, 'form': 'I', 'feat': []}; stems.append(cur)
        elif cur is None and tk.endswith('+'): pre.append(tk)
        elif tk.startswith('PRON:'): suf.append(tk[5:])
        elif tk.startswith('LEM:'): cur['lem'] = tk[4:]
        elif tk.startswith('ROOT:'): cur['root'] = tk[5:]
        elif re.fullmatch(r'\((?:I|II|III|IV|V|VI|VII|VIII|IX|X|XI|XII)\)', tk): cur['form'] = tk[1:-1]
        elif cur is not None: cur['feat'].append(tk)
        else: pre.append(tk)
    return pre, stems, suf

STANDALONE = {'هو', 'هي', 'هم', 'هن', 'هما', 'انت', 'انتم', 'انتما', 'انا', 'نحن', 'انتن'}
PREFIX = {'wa+': 'P:wa', 'w:P+': 'P:wa', 'fa+': 'P:fa', 'bi+': 'P:bi', 'l:P+': 'P:li', 'l:PRP+': 'P:li', 'l:IMPV+': 'P:li',
          'l:EMPH+': 'P:la', 'A+': 'P:a', 'ka+': 'P:ka', 'ya+': 'L:yaA', 'sa+': 'P:sa'}
SUF = {'3MS': 'S:3MS', '3MP': 'S:3MP', '2MP': 'S:2MP', '1P': 'S:1P', '3FS': 'S:3FS', '2MS': 'S:2MS', '1S': 'S:1S', '3FP': 'S:3FP',
       '3D': 'S:3D', '3MD': 'S:3D', '3FD': 'S:3D', '2D': 'S:2D', '2MD': 'S:2D', '2FS': 'S:2FS', '2FP': 'S:2FP'}
MERGE = {'L:*a`l': 'L:*a`lik', "L:'aAyap": "L:'aAya`t", 'L:jan~a`t': 'L:jan~ap', 'L:S~a`liHa`t': 'L:Sa`liH', 'L:hudaY': 'L:hudFY',
         'L:ya`^>ay~uhaA': 'L:yaA', 'L:la`kin~': 'L:la`kin', 'L:bunaY~': 'L:{bon', 'V:nzl:II': 'V:nzl:IV'}

def units(t, m):
    """bir kelimenin birim anahtarlari: (onekler, govdeler, sonekler)"""
    pre, stems, suf = parse(m); P, G, S = [], [], []
    for p in pre:
        if p == 'Al+': continue
        P.append(PREFIX.get(p, '?' + p))
    for s in stems:
        if s['pos'] == 'INL': continue
        if s['pos'] == 'V': key = 'V:%s:%s' % (s['root'], s['form'])
        elif s['lem']:
            key = 'L:' + s['lem']
            if key == 'L:<insa`n' and 'ناس' in skel(t): key = 'X:naas'
        elif s['pos'] == 'PRON':
            pf = [f for f in s['feat'] if re.fullmatch(r'[123][MF]?[SDP]', f)][0]
            sk = skel(t)
            if sk[:1] in ('و', 'ف') and sk[1:] in STANDALONE: sk = sk[1:]
            key = ('R:' + pf) if sk in STANDALONE else SUF[pf]
        else: key = '?stem'
        G.append(MERGE.get(key, key))
    for x in suf: S.append(SUF[x])
    return P, G, S

BW = dict(zip("AbtvjHxd*rzs$SDTZEgfqklmnhwyY", "ابتثجحخدذرزسشصضطظعغفقكلمنهويى"))
def root_ar(r):
    return ' '.join('أ' if c == 'A' else BW.get(c, '') for c in r) if r else ''

def main():
    words, st = all_words()
    cnt = collections.Counter(); roots = collections.defaultdict(collections.Counter)
    forms = collections.defaultdict(collections.Counter); denom = 0; perword = []
    for t, m, patched in words:
        if m is None: denom += 1; perword.append(None); continue
        P, G, S = units(t, m)
        perword.append(P + G + S)
        for k in P + G + S:
            denom += 1
            if k.startswith('?'): continue
            cnt[k] += 1
            if not patched: forms[k][t] += 1
        for s in parse(m)[1]:
            if s['root'] and s['pos'] != 'INL':
                k = 'V:%s:%s' % (s['root'], s['form']) if s['pos'] == 'V' else ('L:' + s['lem'] if s['lem'] else None)
                if k: roots[MERGE.get(k, k)][s['root']] += 1
    roots['X:naas'] = roots['L:<insa`n']
    rank = sorted(cnt.items(), key=lambda x: -x[1])   # esitlikte Mushaf'taki ilk gecis sirasi
    top = [k for k, _ in rank[:250]]
    eksik = [k for k in top if k not in A]
    if eksik: raise SystemExit('anlami yazilmamis: %s' % eksik)
    topset = set(top)
    cum = lambda n: sum(v for _, v in rank[:n]) / denom
    # bir kelime, on ekleri + govdeleri + zamir ekleri listedeyse "tamamen kapsanir"
    kelime_kapsam = sum(1 for g in perword if g and all(k in topset for k in g)) / len(words)

    HARF_EK = {'S:3MS': 'ه', 'S:3MP': 'هم', 'S:2MP': 'كم', 'S:1P': 'نا', 'S:3FS': 'ها', 'S:2MS': 'ك', 'S:1S': 'ي',
               'S:3FP': 'هن', 'S:3D': 'هما', 'S:2D': 'كما', 'S:2FS': 'ك', 'S:2FP': 'كن'}
    def anahtar(f):
        # harekesiz iskelet, hemze yazimlari tek isaret: لَهُمْ / لَهُم, أَءِذَا / أَئِذَا ayni ornek sayilir;
        # kelime icindeki kucuk ye/vav harf sayilir: إِبْرَٰهِۦمَ = إِبْرَٰهِيمَ
        f = re.sub('\u06e6(?=[\u064b-\u0652\u0670\u06d6-\u06ed]*[\u0621-\u064a])', 'ي', f)
        f = re.sub('\u06e5(?=[\u064b-\u0652\u0670\u06d6-\u06ed]*[\u0621-\u064a])', 'و', f)
        return re.sub('[ءئؤأإآ]', 'ء', skel(f))
    def ornekler(k):
        fs = [f for f, c in forms[k].most_common() if c >= 3]
        if k in HARF_EK: fs = [f for f in fs if HARF_EK[k] in skel(f)]   # رَبِّ (= rabbî) gibi eki gorunmeyen sekiller ornek olmasin
        nset = {anahtar(f) for f in fs}
        gruplar = {}   # ayni kelimenin وَ / فَ almis hali ayni grupta; gosterilecek olan eksiz hali
        for f in fs:
            n = anahtar(f)
            core = n[1:] if k not in ('P:wa', 'P:fa') and n[:1] in ('و', 'ف') and n[1:] in nset else n
            gruplar.setdefault(core, []).append(f)
        out = []
        for core, lst in gruplar.items():
            yalin = [f for f in lst if anahtar(f) == core]
            ayni = [f for f in yalin if norm(f) == norm(lst[0])[2:]]   # فَأَخْرَجْنَا -> أَخْرَجْنَا (أَخْرِجْنَا degil)
            # fiilde harekesi farkli yalin sekil baska anlam olabilir (emir, edilgen): o zaman ekli sekli goster
            out.append((ayni or (yalin if not k.startswith('V:') else []) or lst)[0])
            if len(out) == 3: break
        return out

    items = []
    for i, k in enumerate(top, 1):
        ar, tr, m, x = A[k]
        rt = roots[k].most_common(1)[0][0] if roots[k] else ''
        items.append({'id': re.sub(r'[^A-Za-z0-9]', lambda c: '_%x' % ord(c.group()), k), 'r': i, 'ar': ar, 'tr': tr, 'm': m, 'x': x,
                      'n': cnt[k], 'k': kategori(k), 'kok': root_ar(rt) if k[0] in 'VLX' else '', 'f': ornekler(k)})
    meta = {'kelime': len(words), 'birim': denom, 'k250': round(cum(250) * 100, 1), 'k500': round(cum(500) * 100, 1),
            'k750': round(cum(750) * 100, 1), 'kelimeKapsam250': round(kelime_kapsam * 100, 1), 'tamamlama': dict(st)}
    data = {'meta': meta, 'kelimeler': items}
    json.dump(data, open(os.path.join(HERE, 'kelimeler.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
    page = os.path.join(HERE, '..', 'index.html')
    if os.path.exists(page):
        s = open(page, encoding='utf-8').read()
        blob = json.dumps(data, ensure_ascii=False, separators=(',', ':')).replace('<', '\\u003c')
        s2 = re.sub(r'(<script type="application/json" id="kelimeler">).*?(</script>)', lambda mm: mm.group(1) + blob + mm.group(2), s, count=1, flags=re.S)
        open(page, 'w', encoding='utf-8').write(s2)
    print(json.dumps(meta, ensure_ascii=False))
    print('ilk 12:', [(it['r'], it['ar'], it['m'], it['n']) for it in items[:12]])

main()
