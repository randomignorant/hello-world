# -*- coding: utf-8 -*-
"""Kur'an'da en sik gecen kelimeleri sayar, anlamlarla birlestirir, index.html'e gomer.

Girdi dosyalari (repoya konmadi, indirilir):
  1) PyPI 'qurancorpus' 0.2.1 egg'i icindeki qurancorpus/quranic-corpus-morpology.xml
     (Quranic Arabic Corpus morfoloji v0.1, Kais Dukes, GNU GPL; metin: Tanzil).
     Bu dosyada her surenin SON ayeti eksik (114 ayet).
  2) npm 'quran-search-engine' 0.4.0 paketindeki dist/index.mjs (icinde Mushaf yazimli
     quran.json var). Eksik 114 ayetin kelimelerini tamamlamak icin kullanilir: her kelime,
     corpus'ta ayni yazilisla gecen kelimenin cozumlemesini alir. Okuma icin ayetleri durak
     (vakf) isaretlerinden bolmekte de bu metin kullanilir.
  3) npm 'quran-json' 3.1.2 paketindeki dist/quran_tr.json: Diyanet Isleri Baskanligi meali
     (tanzil.net/trans/tr.diyanet kaynakli) ve Turkce sure adlari. Okuma kartlarinda kullanilir.

Kullanim: python3 build.py <corpus.xml> <index.mjs> <quran_tr.json>
Birim sayimi: on ekler (vav, fe, bi, li, le, e, ke, se, ya), govdeler ve zamir ekleri ayri
birimdir; 'el-' takisi ve hurufu mukattaa sayilmaz.
"""
import sys, os, re, json, html, collections, unicodedata
import xml.etree.ElementTree as ET
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from anlamlar import A, kategori

HERE = os.path.dirname(os.path.abspath(__file__))
XML, MJS, MEAL = (sys.argv[1:4] + [None] * 3)[:3]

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
    rows = re.findall(r'sura_id: (\d+),\s*aya_id_display: "(?:[^"\\]|\\.)*",\s*uthmani: "((?:[^"\\]|\\.)*)",\s*gid: [\d.e+]+,\s*aya_id: (\d+),', s[i:j])
    return [(int(a), int(c), json.loads('"' + b + '"')) for a, b, c in rows]

def all_words():
    w = load_corpus(); have = {(c, a) for c, a, *_ in w}
    lk = collections.defaultdict(collections.Counter)
    for c, a, t, m in w: lk[norm(t)][m] += 1
    out = [(c, a, t, m, False) for c, a, t, m in w]; st = collections.Counter()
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
            out.append((c, a, tok, m, True))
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

# ---------- okuma: yalniz ogrenilen kelimelerden olusan ayet parcalari ----------
DURAK = set('\u06d6\u06d7\u06d8\u06da\u06db')   # durulabilecek yerler (vakf isaretleri): ۖ ۗ ۘ ۚ ۛ
# sik okunan yerler: Fatiha, Bakara 201/255/285-286, Al-i Imran 8, Ibrahim 40-41, Hasr 22-24; Yasin, Mulk, Amme cuzu
TANIDIK_AYET = {(1, a) for a in range(1, 8)} | {(2, 201), (2, 255), (2, 285), (2, 286), (3, 8), (14, 40), (14, 41), (59, 22), (59, 23), (59, 24)}
TANIDIK_SURE = {36, 67} | set(range(78, 115))
PENCERE = 5   # ogrenme sirasinda bir kelime en fazla PENCERE-1 basamak one alinir, PENCERE basamaktan fazla geri kalmaz

def harfler(t):
    """hizalama icin yalniz harf iskeleti"""
    return re.sub('[^\u0621-\u064a]', '', skel(t).replace('ؤ', 'و').replace('ئ', 'ي').replace('ء', ''))
def npm_belirtec(u):
    out = []
    for x in u.split():
        if harfler(x): out.append(x)
        elif out and any(ch in DURAK for ch in x): out[-1] += x   # tek basina duran durak isareti onceki kelimeye
    return out
def hizala(cw, nt):
    """corpus kelimelerini npm belirtecleriyle harf iskeletinden eslestirir (أَوَلَا = أَوَ + لَا gibi).
    Her kelime icin 'arkasinda durak isareti var mi' listesi; eslesmezse None."""
    out, i, j = [False] * len(cw), 0, 0
    while i < len(cw) and j < len(nt):
        i2, j2, a, b = i, j, harfler(cw[i]), harfler(nt[j])
        while a != b:
            if len(a) < len(b) and b.startswith(a) and i2 + 1 < len(cw): i2 += 1; a += harfler(cw[i2])
            elif len(b) < len(a) and a.startswith(b) and j2 + 1 < len(nt): j2 += 1; b += harfler(nt[j2])
            else: return None
        out[i2] = any(ch in DURAK for k in range(j, j2 + 1) for ch in nt[k])
        i, j = i2 + 1, j2 + 1
    return out if (i, j) == (len(cw), len(nt)) else None
ISARET = '\u064b-\u065f\u0670\u06d6-\u06ed'
def goster(t):
    """npm metnindeki (KFGQPC) yazimi corpus'taki Tanzil yazimina cevirir, durak isaretlerini atar"""
    t = re.sub('[\u06d6-\u06dc\u06de\u06e9\u0305]', '', t)
    t = t.translate({0x06E1: 0x0652, 0x06E4: 0x0653, 0x08F0: 0x064B, 0x08F1: 0x064C, 0x08F2: 0x064D, 0x0671: 0x0627})
    t = t.replace('\u064f\u06e2', '\u064c\u06e2').replace('\u064e\u06e2', '\u064b\u06e2').replace('\u0650\u06ed', '\u064d\u06ed')   # iklab tenvini
    return re.sub('\u06cc(?=[%s]*(?:$|\u0621))' % ISARET, '\u0649', t).replace('\u06cc', '\u064a')   # sonda ve ء onunde noktasiz ye
KISI = re.compile(r'[123][MF]?[SDP]')
def fiil_kodu(m):
    """fiilin sahibi (3MP = onlar), emir (e), edilgen (p): okuma kartinda kelimenin altina yazilir"""
    for s in parse(m)[1]:
        if s['pos'] == 'V':
            f = s['feat']
            return next((x for x in f if KISI.fullmatch(x)), '') + ('e' if 'IMPV' in f else '') + ('p' if 'PASS' in f else '')
    return ''

def load_meal():
    d = json.load(open(MEAL, encoding='utf-8'))
    return {(s['id'], v['id']): v['translation'] for s in d for v in s['verses']}, [s['translation'] for s in d]

# ---------- Arapca ipuclari: okuma kartinda gosterilecek kisa bilgilerin cumledeki yeri ----------
GUNES = 'تثدذرزسشصضطظلن'   # gunes harfleri
HARF_ON = {'wa+', 'fa+', 'bi+', 'l:P+', 'l:PRP+', 'ka+'}
def ipuclari(ws, sifatlar=frozenset()):
    """ws: bir durak parcasinin kelimeleri [(yazilis, morfoloji, birim anahtarlari)]; sifatlar: corpus'ta sifat (ADJ) da olan lemmalar.
    Her kelime icin belirtec listesi doner: ad[.alt][:n]; n, isaretlenecek ardisik kelime sayisi (varsayilan 1).
    Her ipucu parcada bir kez, ilk gectigi yerde isaretlenir."""
    out, var = [[] for _ in ws], set()
    def ekle(i, ad, alt='', n=1):
        if ad in var: return
        var.add(ad); out[i].append(ad + ('.' + alt if alt else '') + (':%d' % n if n > 1 else ''))
    K = []
    for t, m, keys in ws:
        pre, st, suf = parse(m)
        K.append((t, set(pre), st, suf, keys))
    tek = lambda k, *pos: len(k[2]) == 1 and k[2][0]['pos'] in pos           # tek govdeli isim vb.
    hal = lambda k: next((c for c in ('NOM', 'ACC', 'GEN') if k[2] and c in k[2][-1]['feat']), None)
    eksiz = lambda k: not (k[1] - {'Al+'})                                   # ال disinda on eki yok
    zamirli = lambda k: any(x.startswith('S:') for x in k[4])
    for i, k in enumerate(K):
        t, P, st, suf, keys = k
        nx = K[i + 1] if i + 1 < len(K) else None
        F = [f for s in st for f in s['feat']]
        # harfler ve on ekler
        if P & HARF_ON: ekle(i, 'harf')
        if 'A+' in P or any(s['pos'] == 'INTG' and s['lem'] == 'hal' for s in st): ekle(i, 'soru')
        if 'sa+' in P: ekle(i, 'sin')
        if 'ya+' in P or any(s['pos'] == 'VOC' for s in st):
            ekle(i, 'nida', 'k' if '1S' in suf and not harfler(t).endswith('ي') else '')
        on = '(?:[وفبكلأ][\u064b-\u0652]*){%d}' % len(P & {'wa+', 'fa+', 'bi+', 'ka+', 'l:P+', 'l:PRP+', 'A+'})   # on ek harfleri
        if 'Al+' in P:
            ekle(i, 'el')
            if re.match('^%sا?ل(?:[%s][\u064b-\u0650\u0652]*)?\u0651' % (on, GUNES), t): ekle(i, 'sems')
        if (i > 0 or P & {'wa+', 'fa+', 'bi+', 'ka+'}) and not P & {'A+', 'l:P+', 'l:PRP+'} \
                and re.match('^%sا(?=[ء-ي])' % on, t): ekle(i, 'vasl')   # harekesiz bas elif = vasl elifi
        if 'INDEF' in F and re.search('[\u064b-\u064d]', t): ekle(i, 'tenvin')
        # Mushaf yazimi
        if 'و\u0670' in t: ekle(i, 'resm')
        if '\u0670' in t: ekle(i, 'ustelif')
        if '\u06df' in t: ekle(i, 'sessiz')
        if '\u06e5' in t or '\u06e6' in t: ekle(i, 'kucukharf')
        if '\u0653' in t: ekle(i, 'med')
        if 'ة' in t: ekle(i, 'temarbuta')
        # fiil
        for s in st:
            if s['pos'] != 'V': continue
            f = s['feat']; ki = next((x for x in f if KISI.fullmatch(x)), '')
            if 'IMPV' in f or 'l:IMPV+' in P: ekle(i, 'emir', 'l' if 'l:IMPV+' in P else '')
            elif 'PERF' in f: ekle(i, 'mazi')
            elif 'IMPF' in f: ekle(i, 'muzari')
            if 'PASS' in f: ekle(i, 'edilgen')
            if ki in ('3MP', '2MP') and not suf:
                sk = harfler(t)
                if sk.endswith('ون') and 'IMPF' in f and not any(x.startswith('MOOD:') for x in f): ekle(i, 'cogulfiil', 'n')
                elif sk.endswith('وا'): ekle(i, 'cogulfiil', 'a')
            if ki == '3FS' and 'PERF' in f and not suf and harfler(t).endswith('ت'): ekle(i, 'disil')
            if ki.endswith('D'): ekle(i, 'ikil')
            if s['form'] != 'I': ekle(i, 'bab', s['form'])
            if s['root'] == 'kwn' and s['form'] == 'I' and 'PERF' in f and nx and not nx[1] and any(x['pos'] == 'V' and 'IMPF' in x['feat'] for x in nx[2]) \
                    and not any(x['pos'] == 'COND' for k2 in K[:i + 1] for x in k2[2]):   # إِن كُنتُمْ تَعْلَمُونَ: 'biliyorsaniz'
                ekle(i, 'kane', n=2)
            break
        # isim
        for s in st:
            if s['pos'] not in ('N', 'ADJ'): continue
            f = s['feat']
            if 'ACT' in f and 'PCPL' in f: ekle(i, 'fail', 'm' if s['form'] != 'I' else '')
            if ('MP' in f or 'FP' in f) and not suf and s['lem'] not in ('<insa`n', "nisaA^'"):   # ناس, نساء: kendi kokunden tekili yok
                sk = harfler(t.replace('\u0670', 'ا'))
                ekle(i, 'cogulisim', 's' if ('MP' in f and sk[-2:] in ('ون', 'ين')) or ('FP' in f and sk.endswith('ات')) else 'k')
            if 'MD' in f or 'FD' in f: ekle(i, 'ikil')
        # zamirler, isaret, ilgi, soru kelimeleri
        if zamirli(k) and not any(s['pos'] in ('DEM', 'ACC') for s in st) and not ('S:1S' in keys and not harfler(t).endswith('ي')):
            ekle(i, 'zamir', 'f' if any(s['pos'] == 'V' for s in st) else 'i' if st and st[0]['pos'] in ('N', 'PN', 'ADJ', 'LOC', 'T') else 'h')
        if any(x.startswith('R:') for x in keys): ekle(i, 'zamirayri')
        if any(s['pos'] == 'DEM' for s in st): ekle(i, 'isaretzamir')
        if any(s['lem'] == '{l~a*iY' for s in st): ekle(i, 'ellezi')
        if any(s['pos'] == 'ACC' and s['lem'] == '<in~' for s in st) and any(s['pos'] == 'PREV' for s in st): ekle(i, 'innema')
        for s in st:
            if s['lem'] == 'maA' and s['pos'] in ('REL', 'NEG', 'INTG'): ekle(i, 'ma', {'REL': 'r', 'NEG': 'n', 'INTG': 'i'}[s['pos']])
            if s['lem'] == 'man' and s['pos'] in ('REL', 'INTG', 'COND'): ekle(i, 'men')
            if s['pos'] == 'ACC' and s['lem'] in ('<in~', '>an~') and not any(x['pos'] == 'PREV' for x in st):
                if zamirli(k): ekle(i, 'inne', 'z')
                elif nx and tek(nx, 'N', 'PN') and eksiz(nx) and hal(nx) == 'ACC': ekle(i, 'inne', n=2)
            if s['pos'] == 'NEG' and nx:
                v = next((x for x in nx[2] if x['pos'] == 'V'), None)
                if s['lem'] == 'laA':
                    # لَا رَيْبَ / لَآ إِلَٰهَ (üstünlü, tenvinsiz) ve لَا خَوْفٌ (ötreli, tenvinli): 'hiç ... yok'
                    if tek(nx, 'N') and not nx[1] and not nx[3] and ((hal(nx) == 'ACC' and 'INDEF' not in nx[2][0]['feat'])
                                                                    or (hal(nx) == 'NOM' and 'INDEF' in nx[2][0]['feat'])): ekle(i, 'la', 'c', 2)
                    elif v and 'IMPF' in v['feat'] and 'MOOD:JUS' in v['feat']: ekle(i, 'la', 'y', 2)
                    elif v and 'IMPF' in v['feat'] and not any(x.startswith('MOOD:') for x in v['feat']): ekle(i, 'la', 'n', 2)
                elif s['lem'] == 'lam' and v: ekle(i, 'lem', n=2)
                elif s['lem'] == 'lan' and v: ekle(i, 'len', n=2)
        # harf-i cer, tamlama, sifat, fiil cumlesi
        if P & {'bi+', 'l:P+', 'ka+'} and tek(k, 'N', 'PN', 'ADJ') and hal(k) == 'GEN': ekle(i, 'harfcer')
        elif tek(k, 'P') and not suf and nx and tek(nx, 'N', 'PN', 'ADJ') and eksiz(nx) and hal(nx) == 'GEN': ekle(i, 'harfcer', n=2)
        if nx and tek(k, 'N', 'LOC', 'T') and 'Al+' not in P and 'INDEF' not in F and not suf \
                and tek(nx, 'N', 'PN') and eksiz(nx) and hal(nx) == 'GEN': ekle(i, 'izafet', n=2)
        # الْعَلِيمُ الْحَكِيمُ gibi iki sifat (cogu zaman iki haber) sayilmaz: bastaki kelime sifat olarak hic gecmemeli
        if nx and len(st) == 1 and st[0]['pos'] in ('N', 'PN') and st[0]['lem'] not in sifatlar and tek(nx, 'ADJ') and eksiz(nx) and not nx[3] and hal(k) and hal(k) == hal(nx):
            if (('Al+' in P or st[0]['pos'] == 'PN' or suf) and 'Al+' in nx[1]) or ('INDEF' in F and 'INDEF' in nx[2][0]['feat']):
                ekle(i, 'sifat', n=2)
        if nx and any(s['pos'] == 'V' and 'IMPV' not in s['feat'] and set(s['feat']) & {'3MS', '3FS'} for s in st) \
                and tek(nx, 'N', 'PN') and eksiz(nx) and hal(nx) == 'NOM':
            ekle(i, 'fiilbasta', 'c' if set(nx[2][0]['feat']) & {'MP', 'FP'} else '', 2)
        # son hareke (i'rab): sonu harekeyle biten, harekesi haline uyan ilk tekil isim (cogul, ikil, gayri munsarif degil)
        sh = re.search('([\u064b-\u0650])[^ء-ي]*$', t)
        if tek(k, 'N', 'PN', 'ADJ') and not suf and sh and not set(F) & {'MP', 'FP', 'MD', 'FD'} \
                and hal(k) == {'\u064b': 'ACC', '\u064e': 'ACC', '\u064c': 'NOM', '\u064f': 'NOM', '\u064d': 'GEN', '\u0650': 'GEN'}[sh.group(1)]:
            ekle(i, 'son', {'NOM': 'u', 'ACC': 'a', 'GEN': 'i'}[hal(k)])
    # isim cumlesi: parcada fiil ve inne/kane yoksa, belirli bir ismin (ya da zamirin) ardindan belirsiz yalin isim
    if not any(s['pos'] in ('V', 'ACC') or (s['pos'] == 'NEG' and s['lem'] == 'maA') for k in K for s in k[2]):
        for i, k in enumerate(K):
            belirli = (tek(k, 'N', 'PN', 'ADJ') and hal(k) == 'NOM' and not (k[1] - {'Al+', 'wa+', 'fa+'})
                       and ('Al+' in k[1] or k[2][0]['pos'] == 'PN' or k[3])) \
                      or (any(x.startswith('R:') for x in k[4]) and not (k[1] - {'wa+', 'fa+'}))
            for j in range(i + 1, min(i + 5, len(K))) if belirli else ():
                b = K[j]
                if tek(b, 'N', 'ADJ') and eksiz(b) and 'Al+' not in b[1] and hal(b) == 'NOM' and 'INDEF' in b[2][0]['feat']:
                    ekle(i, 'isimcumle', n=j - i + 1); break
                if not (tek(b, 'P') or b[1] & {'bi+', 'l:P+'} or hal(b) == 'GEN'): break   # arada yalniz harf-i cerli kisim olabilir
            if 'isimcumle' in var: break
            nx = K[i + 1] if i + 1 < len(K) else None
            on = (tek(k, 'P') and k[3]) or (k[1] & {'l:P+', 'bi+'} and tek(k, 'PRON'))   # لَهُمْ، فِيهِ، عَلَيْهِمْ
            if on and nx and tek(nx, 'N') and eksiz(nx) and 'Al+' not in nx[1] and hal(nx) == 'NOM' and 'INDEF' in nx[2][0]['feat']:
                ekle(i, 'isimcumle', 'v', 2); break
    return out

def meal_gruplari(meal):
    """Diyanet meali bazen ardisik ayetleri tek cumleyle cevirir ve ayni metni her birine yazar: (sure, ayet) -> (ilk ayet, son ayet)"""
    out, grp = {}, []
    for k in sorted(meal) + [None]:
        if k and grp and grp[-1][0] == k[0] and grp[-1][1] == k[1] - 1 and meal[grp[-1]] == meal[k]: grp.append(k); continue
        for g in grp: out[g] = (grp[0][1], grp[-1][1])
        grp = [k]
    return out

def okuma(words, top, cnt):
    idx = {k: i for i, k in enumerate(top)}
    ayet = collections.defaultdict(list)
    for c, a, t, m, patched in words: ayet[(c, a)].append((t, m, patched))
    npm = {(c, a): npm_belirtec(u) for c, a, u in load_npm()}
    meal, sure = load_meal(); mg = meal_gruplari(meal)
    segtab, segno, ayetler, need = [], {}, [], {}
    sifatlar = frozenset(s['lem'] for _, _, _, m, _ in words if m for s in parse(m)[1] if s['pos'] == 'ADJ')
    st = collections.Counter()
    for key in sorted(ayet):
        ws = ayet[key]
        flags = hizala([t for t, _, _ in ws], npm[key])
        if flags is None and len(npm[key]) == len(ws):   # yazim farki (يَٰصَىٰحِبَىِ / یَٰصَٰحِبَیِ): sayi ayniysa sirayla
            flags = [any(ch in DURAK for ch in x) for x in npm[key]]; st["sirayla"] += 1
        if flags is None: st['hizalanamadi'] += 1; flags = [False] * len(ws)
        kayit = []
        for t, m, patched in ws:
            ks = None
            if m is not None:
                P, G, S = units(t, m); ks = P + G + S
            if not ks or any(k not in idx for k in ks): kayit.append(None); continue
            kayit.append(((goster(t) if patched else t), tuple(idx[k] for k in ks), fiil_kodu(m), m, ks))
        parca, cur = [], []
        for kw, f in zip(kayit, flags):
            cur.append(kw)
            if f: parca.append(cur); cur = []
        if cur: parca.append(cur)
        ok = [(i, p) for i, p in enumerate(parca) if all(p)]
        # 250 kelimenin hepsi bilinince bile 2 kelimelik ardisik okunur parca cikmiyorsa ayet alinmaz
        en, run, prev = 0, 0, None
        for i, p in ok:
            run = run + len(p) if prev == i - 1 else len(p); prev = i; en = max(en, run)
        if en < 2: continue
        ref = []
        for i, p in ok:
            ip = [','.join(x) for x in ipuclari([(t, m, ks) for t, _, _, m, ks in p], sifatlar)]
            sk = tuple((t, u, v, x) for (t, u, v, _, _), x in zip(p, ip))
            if sk not in segno:
                segno[sk] = len(segtab); segtab.append([[t, list(u)] + ([v] if v or x else []) + ([x] if x else []) for t, u, v, x in sk])
                if len(p) >= 2: need[segno[sk]] = {top[x] for _, u, _, _ in sk for x in u}
                for x in ip:
                    for tk in filter(None, x.split(',')): st['ip:' + re.split('[.:]', tk)[0]] += 1
            ref.append([i, segno[sk]])
        c, a = key
        ayetler.append([c, a, len(parca), 1 if key in TANIDIK_AYET or c in TANIDIK_SURE else 0, meal[key], ref] + ([list(mg[key])] if mg[key][0] != mg[key][1] else []))
    # ogrenme sirasi: siklik sirasi, ama siradaki PENCERE kelimeden yeni ayet parcasi acani one al
    rem, known, sira = list(top), set(), []
    needs, r = list(need.values()), {k: i for i, k in enumerate(top)}
    while rem:
        best = None
        if r[rem[0]] + PENCERE > len(sira):   # hicbir kelime PENCERE basamaktan fazla geri kalmaz
            for k in rem[:PENCERE]:
                kn = known | {k}
                gain = sum(1 for n in needs if k in n and n <= kn)
                if gain and (best is None or gain > best[0]): best = (gain, k)
        k = best[1] if best else rem[0]
        sira.append(k); rem.remove(k); known.add(k)
    st['ayet'] = len(ayetler); st['parca'] = len(segtab)
    print('ipucu (parca sayisi):', ' '.join('%s=%d' % (k[3:], v) for k, v in sorted(st.items(), key=lambda x: -x[1]) if k.startswith('ip:')))
    for k in [k for k in st if k.startswith('ip:')]: del st[k]
    return {'sure': sure, 'parca': segtab, 'ayet': ayetler}, {k: i + 1 for i, k in enumerate(sira)}, st

def okuma_ozet(ok, items, denom):
    """uygulamadaki okuma mantiginin aynisi: ardisik okunur parcalar birlesir, ayni metin bir kez sayilir"""
    SEG = ok['parca']
    def acik(kn):
        m = {}
        for v in ok['ayet']:
            run = None
            for i, s in v[5] + [[None, None]]:
                okunur = s is not None and all(u in kn for w in SEG[s] for u in w[1])
                if okunur and run and run[1] == i - 1: run[1] = i; run[2] += SEG[s]
                else:
                    if run and len(run[2]) >= 2: m.setdefault(' '.join(w[0] for w in run[2]), (v, run[0] == 0 and run[1] == v[2] - 1))
                    run = [i, i, list(SEG[s])] if okunur else None
        return m
    out = {}
    for ad in ('r', 'o'):
        sira = sorted(range(len(items)), key=lambda i: items[i][ad]); kn = set(); cov = 0; out[ad] = {'kapsam': []}
        for n, i in enumerate(sira, 1):
            kn.add(i); cov += items[i]['n']; out[ad]['kapsam'].append(cov / denom * 100)
            if 'ilk' not in out[ad] and acik(kn): out[ad]['ilk'] = n
            if n == 50: out[ad]['k50'] = len(acik(kn))
    son = acik(set(range(len(items))))
    return {'pencere': PENCERE, 'ilkSiklik': out['r']['ilk'], 'ilk': out['o']['ilk'], 'k50Siklik': out['r']['k50'], 'k50': out['o']['k50'],
            'kayip': round(max(a - b for a, b in zip(out['r']['kapsam'], out['o']['kapsam'])), 2),
            'parca': len(son), 'tam': sum(1 for v, tam in son.values() if tam), 'tanidik': sum(1 for v, tam in son.values() if v[3])}

# ---------- uzun metinler: belli araliklarla acilan, ardisik ayetlerden olusan metinler ----------
# (acildigi ogrenilmis kelime sayisi, en az kelime, en cok kelime): uzunluk adim adim artar (Mushaf'ta bir sayfa ~128 kelime)
UZUN = [(40, 12, 20), (60, 16, 26), (80, 20, 32), (100, 26, 40), (125, 32, 48), (150, 38, 56), (175, 44, 62), (200, 50, 70), (225, 58, 82), (250, 66, 96)]
TUR = {'V': 'f', 'N': 'i', 'ADJ': 'i', 'NUM': 'i', 'T': 'i', 'LOC': 'i', 'PN': 'o', 'PRON': 'z', 'DEM': 'z', 'REL': 'z'}

def uzun_metinler(words, top, sira):
    """Her esik icin, o sayida kelime ogrenme sirasiyla bilinince kelimelerinin en cogu bilinen ardisik ayetler secilir.
    250 kelimenin hepsi bilinse de tamamen bilinen ardisik ayet dizisi en cok 3 ayet oldugundan bilinmeyen kelimeye izin verilir.
    Metin meal gruplarinin sinirinda baslar ve biter; ayni sureden ikinci metin ve ortusen ayet secilmez.
    Kelime: [yazilis, birimler, fiil kisisi]; birim listedeyse kelime no, degilse 'tur:kok' (f fiil, i isim, o ozel isim, z zamir, h edat)."""
    idx = {k: i for i, k in enumerate(top)}
    meal, sure = load_meal(); mg = meal_gruplari(meal)
    ayet = collections.defaultdict(list)
    for c, a, t, m, patched in words: ayet[(c, a)].append((t, m, patched))
    # eksik ayetlerden cozulemeyen kelime (دِينُكُمْ): ayni harf iskeletli butun ornekler ayni birimleri veriyorsa o cozumleme alinir
    iskelet = collections.defaultdict(collections.Counter)
    for c, a, t, m, patched in words:
        if m and not patched: iskelet[harfler(t)][m] += 1
    def tamamla(t):
        aday = iskelet.get(harfler(t))
        if aday and len({tuple(sum(units(t, m), [])) for m in aday}) == 1: return aday.most_common(1)[0][0]
    def kelime(t, m, patched):
        if m is None and patched: m = tamamla(t)
        ks, refs = [], []
        if m is not None:
            P, G, S = units(t, m); ks = P + G + S
            stems = [s for s in parse(m)[1] if s['pos'] != 'INL']
            refs += [idx[k] if k in idx else 'h:' for k in P]
            refs += [idx[k] if k in idx else '%s:%s' % (TUR.get(s['pos'], 'h'), root_ar(s['root'])) for k, s in zip(G, stems)]
            refs += [idx[k] if k in idx else 'z:' for k in S]
        if not refs: refs = ['m:' if m and 'POS:INL' in m else '?:']
        v = fiil_kodu(m) if m else ''
        return [(goster(t) if patched else t), refs] + ([v] if v else []), (max(sira.get(k, 999) for k in ks) if ks else 999)
    V = []
    for key in sorted(ayet):
        ws = [kelime(*x) for x in ayet[key]]
        V.append((key, [w for w, _ in ws], [n for _, n in ws]))
    kullanilan, sureler, out, onceki = set(), set(), [], 0
    for esik, lo, hi in UZUN:
        best, lo = None, max(lo, onceki)   # metin bir oncekinden kisa olmaz (tam sure haric)
        for i in range(len(V)):
            c, a = V[i][0]
            if mg[(c, a)][0] != a or V[i][0] in kullanilan: continue
            n = kn = ln = bilinmez = 0
            for j in range(i, len(V)):
                cj, aj = V[j][0]
                if cj != c or V[j][0] in kullanilan: break
                nd = V[j][2]; n += len(nd); kn += sum(1 for x in nd if x <= esik); ln += sum(1 for x in nd if x <= len(top))
                bilinmez += sum(1 for w in V[j][1] if w[1] == ['?:'])
                if n > hi: break
                if j == i or mg[(cj, aj)][1] != aj: continue
                tanidik = all(V[x][0] in TANIDIK_AYET or V[x][0][0] in TANIDIK_SURE for x in range(i, j + 1))
                tam = a == 1 and (j + 1 == len(V) or V[j + 1][0][0] != c)   # surenin tamami
                if n < lo and not (tam and tanidik and n >= 15): continue
                sc = kn / n + .25 * ln / n + (.05 if tanidik else 0) + (.10 if tam and tanidik and kn / n >= .8 else 0) - (.08 if c in sureler else 0) - .05 * bilinmez
                if best is None or sc > best[0]: best = (sc, i, j, n, kn)
        sc, i, j, n, kn = best
        c = V[i][0][0]
        if n >= lo: onceki = n
        kullanilan |= {V[x][0] for x in range(i, j + 1)}; sureler.add(c)
        ml, gor = [], set()
        for x in range(i, j + 1):
            g = mg[V[x][0]]
            if g not in gor: gor.add(g); ml.append([g[0], g[1], meal[V[x][0]]])
        out.append([esik, c, [[V[x][0][1], V[x][1]] for x in range(i, j + 1)], ml])
        print('uzun metin %3d kelimede: %s %d-%d, %d kelime, bilinen %%%d, listede %%%d' % (esik, sure[c - 1], V[i][0][1], V[j][0][1], n, 100 * kn / n,
              100 * sum(1 for x in range(i, j + 1) for y in V[x][2] if y <= len(top)) / n))
    return out

def main():
    words, st = all_words()
    cnt = collections.Counter(); roots = collections.defaultdict(collections.Counter)
    forms = collections.defaultdict(collections.Counter); denom = 0; perword = []
    for _, _, t, m, patched in words:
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

    ok_data, sira, ok_st = okuma(words, top, cnt)
    ok_data['uzun'] = uzun_metinler(words, top, sira)
    items = []
    for i, k in enumerate(top, 1):
        ar, tr, m, x = A[k]
        rt = roots[k].most_common(1)[0][0] if roots[k] else ''
        items.append({'id': re.sub(r'[^A-Za-z0-9]', lambda c: '_%x' % ord(c.group()), k), 'r': i, 'o': sira[k], 'ar': ar, 'tr': tr, 'm': m, 'x': x,
                      'n': cnt[k], 'k': kategori(k), 'kok': root_ar(rt) if k[0] in 'VLX' else '', 'f': ornekler(k)})
    meta = {'kelime': len(words), 'birim': denom, 'k250': round(cum(250) * 100, 1), 'k500': round(cum(500) * 100, 1),
            'k750': round(cum(750) * 100, 1), 'kelimeKapsam250': round(kelime_kapsam * 100, 1), 'tamamlama': dict(st)}
    data = {'meta': meta, 'kelimeler': items}
    ok_data['meta'] = okuma_ozet(ok_data, items, denom)
    json.dump(data, open(os.path.join(HERE, 'kelimeler.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
    json.dump(ok_data, open(os.path.join(HERE, 'okuma.json'), 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    page = os.path.join(HERE, '..', 'index.html')
    if os.path.exists(page):
        s = open(page, encoding='utf-8').read()
        for tag, d in (('kelimeler', data), ('okuma', ok_data)):
            blob = json.dumps(d, ensure_ascii=False, separators=(',', ':')).replace('<', '\\u003c')
            s, n = re.subn(r'(<script type="application/json" id="%s">).*?(</script>)' % tag, lambda mm: mm.group(1) + blob + mm.group(2), s, count=1, flags=re.S)
            if not n: raise SystemExit('index.html icinde %s etiketi yok' % tag)
        open(page, 'w', encoding='utf-8').write(s)
    print(json.dumps(meta, ensure_ascii=False))
    print('okuma:', dict(ok_st), ok_data['meta'])
    print('ilk 12:', [(it['r'], it['ar'], it['m'], it['n']) for it in items[:12]])

if __name__ == '__main__':
    main()
