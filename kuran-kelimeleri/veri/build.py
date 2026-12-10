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
import okunus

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

# Namaz surelerinin ve dualarinin elle cozumlenen kelimeleri (Quranic Arabic Corpus lemma adlariyla). Anahtar: (sure, ayet, harf iskeleti).
# Corpus v0.1'de her surenin son ayeti yok; npm metninden eslesemeyen kelimeler ile corpus'ta yanlis cozumlenmis iki kelime.
ELLE = {(1, 7, 'صرط'): 'POS:N LEM:Sira`T ROOT:SrT M ACC',
        (1, 7, 'المغضوب'): 'Al+ POS:N PASS PCPL LEM:magoDuwb ROOT:gDb M GEN',
        (105, 5, 'كعصف'): 'ka+ POS:N LEM:EaSof ROOT:ESf M INDEF GEN',
        (105, 5, 'ماكول'): 'POS:N PASS PCPL LEM:ma>okuwl ROOT:Akl M INDEF GEN',
        (106, 4, 'اطعمهم'): 'POS:V PERF (IV) ROOT:TEm 3MS PRON:3MP',
        (106, 4, 'وامنهم'): 'wa+ POS:V PERF (IV) ROOT:Amn 3MS PRON:3MP',
        (107, 7, 'ويمنعون'): 'wa+ POS:V IMPF ROOT:mnE 3MP',
        (107, 7, 'الماعون'): 'Al+ POS:N LEM:maAEuwn ROOT:mEn M ACC',
        (108, 3, 'شانيك'): 'POS:N ACT PCPL LEM:$aAni} ROOT:$nA M ACC PRON:2MS',
        (108, 3, 'الابتر'): 'Al+ POS:N LEM:>aboTar ROOT:btr M NOM',
        (109, 6, 'دينكم'): 'POS:N LEM:diyn ROOT:dyn M NOM PRON:2MP',
        (110, 3, 'واستغفره'): 'wa+ POS:V IMPV (X) ROOT:gfr 2MS PRON:3MS',
        (111, 5, 'جيدها'): 'POS:N LEM:jiyd ROOT:jyd M GEN PRON:3FS',
        (111, 5, 'حبل'): 'POS:N LEM:Habol ROOT:Hbl M INDEF NOM',
        (111, 5, 'مسد'): 'POS:N LEM:masad ROOT:msd M INDEF GEN',
        (112, 4, 'كفوا'): 'POS:N LEM:kufuw ROOT:kfA M INDEF ACC',
        (113, 5, 'حاسد'): 'POS:N ACT PCPL LEM:HaAsid ROOT:Hsd M INDEF GEN',
        (113, 5, 'حسد'): 'POS:V PERF ROOT:Hsd 3MS',
        (111, 2, 'اغني'): 'POS:V PERF (IV) ROOT:gny 3MS',            # corpus'ta (IV) eksik: أَغْنَىٰ fayda verdi
        (2, 201, 'اتنا'): 'POS:V IMPV (IV) ROOT:Aty 2MS PRON:1P'}    # corpus'ta "gelmek" sanilmis: ءَاتِنَا bize ver
# Dualar, kisa sureler ve Yasin (METINLER): corpus'ta kalibi ya da kisisi yanlis olan, son ayetlerde eslesemeyen kelimeler. Yalniz bu
# metinlerdeki kelimeler duzeltildi. Listenin ilk 359 kartinin sirasi bu duzeltmelerden once sayilan siklikla kalir (main: cnt_sira).
ELLE_METIN = {
        (2, 127, 'تقبل'): 'POS:V IMPV (V) ROOT:qbl 2MS',              # corpus: mazi 3MS (kalipsiz); تَقَبَّلْ kabul et
        (14, 40, 'وتقبل'): 'wa+ POS:V IMPV (V) ROOT:qbl 2MS',
        (36, 59, 'وامتزوا'): 'wa+ POS:V IMPV (VIII) ROOT:myz 2MP',    # corpus: mazi (kalipsiz); وَامْتَازُوا ayrilin
        (102, 1, 'الهيكم'): 'POS:V PERF (IV) ROOT:lhw 3MS PRON:2MP',  # corpus'ta (IV) eksik: أَلْهَاكُمُ sizi oyaladi
        (103, 3, 'وتواصوا'): 'wa+ POS:V PERF (VI) ROOT:wSy 3MP',      # (VI) eksik: تَوَاصَوْا birbirine tavsiye ettiler
        (9, 129, 'تولوا'): 'POS:V PERF (V) ROOT:wly 3MP',             # (V) eksik: تَوَلَّوْا yuz cevirdiler
        (3, 8, 'تزغ'): 'POS:V IMPF (IV) ROOT:zyg 2MS MOOD:JUS',      # corpus'ta ت ile baslayan cezimli fiil 3FS (o, disil) sanilmis
        (7, 23, 'وترحمنا'): 'wa+ POS:V IMPF ROOT:rHm 2MS MOOD:JUS PRON:1P',
        (36, 10, 'تنذرهم'): 'POS:V IMPF (IV) ROOT:n*r 2MS MOOD:JUS PRON:3MP',
        (36, 54, 'تظلم'): 'POS:V IMPF PASS ROOT:Zlm 3FS',             # corpus: cezimli, etken; لَا تُظْلَمُ zulmedilmez (yasak degil)
        (2, 286, 'اكتسبت'): 'POS:V PERF (VIII) ROOT:ksb 3FS',
        (2, 286, 'تواخذنا'): 'POS:V IMPF (III) ROOT:Ax* 2MS MOOD:JUS PRON:1P',
        (2, 286, 'نسينا'): 'POS:V PERF ROOT:nsy 1P',
        (2, 286, 'اخطانا'): 'POS:V PERF (IV) ROOT:xTA 1P',
        (2, 286, 'اصرا'): 'POS:N LEM:<iSor ROOT:ASr M INDEF ACC',
        (2, 286, 'حملته'): 'POS:V PERF ROOT:Hml 2MS PRON:3MS',
        (2, 286, 'تحملنا'): 'POS:V IMPF (II) ROOT:Hml 2MS MOOD:JUS PRON:1P',
        (2, 286, 'واعف'): 'wa+ POS:V IMPV ROOT:Efw 2MS',
        (2, 286, 'فانصرنا'): 'fa+ POS:V IMPV ROOT:nSr 2MS PRON:1P',
        (23, 118, 'وارحم'): 'wa+ POS:V IMPV ROOT:rHm 2MS',
        (59, 24, 'الخلق'): 'Al+ POS:N ACT PCPL LEM:xa`liq ROOT:xlq M NOM',
        (59, 24, 'الباري'): 'Al+ POS:N ACT PCPL LEM:baAri} ROOT:brA M NOM',
        (59, 24, 'المصور'): 'Al+ POS:N ACT PCPL (II) LEM:muSaw~ir ROOT:Swr M NOM',
        (94, 8, 'فارغب'): 'fa+ POS:V IMPV ROOT:rgb 2MS',
        (97, 5, 'مطلع'): 'POS:N LEM:maToliE ROOT:TlE M GEN',           # Kehf 90'daki مَطْلِعَ ile ayni kelime
        (102, 8, 'لتسلن'): 'l:EMPH+ POS:V IMPF PASS ROOT:sAl 2MP MOOD:ENG',
        # أَرْحَمُ الرَّاحِمِينَ merhamet edenlerin en merhametlisi: corpus'ta "merhamet ederim" (fiil) sanilmis; رَحِمَ kartinda sekil olarak cikmasin
        (7, 151, 'ارحم'): 'POS:ADJ LEM:>aroHam ROOT:rHm MS NOM', (12, 64, 'ارحم'): 'POS:ADJ LEM:>aroHam ROOT:rHm MS NOM',
        (12, 92, 'ارحم'): 'POS:ADJ LEM:>aroHam ROOT:rHm MS NOM', (21, 83, 'ارحم'): 'POS:ADJ LEM:>aroHam ROOT:rHm MS NOM'}

def all_words(metin=True):
    """metin=False: METINLER icin yapilan duzeltmeler (ELLE_METIN) olmadan; listenin ilk kartlarinin siklik sirasi icin"""
    E = {**ELLE, **ELLE_METIN} if metin else ELLE
    w = load_corpus(); have = {(c, a) for c, a, *_ in w}
    lk = collections.defaultdict(collections.Counter)
    for c, a, t, m in w: lk[norm(t)][m] += 1
    st = collections.Counter(); kul = set()
    def elle(c, a, t):
        k = (c, a, harfler(t))
        if k in E: kul.add(k); st['elle'] += 1; return E[k]
    out = [(c, a, t, elle(c, a, t) or m, False) for c, a, t, m in w]
    for c, a, u in load_npm():
        if (c, a) in have: continue
        for tok in u.split():
            k = norm(tok)
            if not k.strip() or tok == '۩': continue
            m = elle(c, a, tok)
            if m: out.append((c, a, tok, m, True)); continue
            if k in lk: m = lk[k].most_common(1)[0][0]; st['tam'] += 1
            else:
                for p, tag in (('وَ', 'wa+'), ('فَ', 'fa+')):
                    if k.startswith(p) and k[len(p):] in lk:
                        m = tag + ' ' + lk[k[len(p):]].most_common(1)[0][0]; st['onek'] += 1; break
            if m is None: st['cozulemedi'] += 1
            out.append((c, a, tok, m, True))
    if kul != set(E): raise SystemExit('kullanilmayan elle cozumleme: %s' % sorted(set(E) - kul))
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
         'L:ya`^>ay~uhaA': 'L:yaA', 'L:la`kin~': 'L:la`kin', 'L:bunaY~': 'L:{bon', 'V:nzl:II': 'V:nzl:IV',
         'L:>ayod': 'L:yad',   # أَيْدِي: يَد'in cogulu (corpus'ta hepsi ROOT:ydy)
         'L:waAlid': 'L:wa`liday', 'L:wa`lidap': 'L:wa`liday', 'L:wa`lida`t': 'L:wa`liday',   # baba, anne, anne baba
         'L:*ur~iy~a`t': 'L:*ur~iy~ap', 'L:mayotap': 'L:m~ay~it'}   # ذُرِّيَّات (cogul) -> ذُرِّيَّة; مَيْتَة (disil, olu) -> مَيِّت
# kartta gosterilmeyen sekil (harf iskeleti): Rahman suresindeki تُكَذِّبَانِ (yalanlarsiniz, II) corpus'ta kalipsiz yazilmis
SEKIL_DISI = {'V:k*b:I': {'تكذبان'}}

# fiilin kendi parcalari (ayri kart, Kur'an'daki pay hesabina katilmaz): simdiki/genis zamanin kisi harfi (K:) ve
# uc harfli kokten turemis fiilin kalibi (B:, II-X). Dort harfli kokler (وَسْوَسَ) corpus'ta (II) yazilsa da kalip sayilmaz.
ONEK = {'1S': 'K:a', '1MS': 'K:a', '1P': 'K:na', '1MP': 'K:na', '1FP': 'K:na'}
def onek(feat):
    """simdiki/genis zaman fiilinin basindaki kisi harfi: أَ ben, نَـ biz, تَـ sen/siz/o (disil), يَـ o/onlar"""
    p = next((x for x in feat if re.fullmatch(r'[123][MF]?[SDP]', x)), '')
    if p in ONEK: return ONEK[p]
    return 'K:ta' if p[:1] == '2' or p in ('3FS', '3FD') else 'K:ya'
def ekkalip(k): return k[:2] in ('K:', 'B:')

def units(t, m):
    """bir kelimenin birim anahtarlari: (onekler, govdeler, sonekler); fiilin kisi harfi ve kalibi oneklerin sonunda"""
    pre, stems, suf = parse(m); P, G, S = [], [], []
    for p in pre:
        if p == 'Al+': continue
        P.append(PREFIX.get(p, '?' + p))
    for s in stems:
        if s['pos'] == 'V':
            if 'IMPF' in s['feat']: P.append(onek(s['feat']))
            if s['form'] != 'I' and s['root'] and len(s['root']) == 3: P.append('B:' + s['form'])
    for s in stems:
        if s['pos'] == 'INL': continue
        if s['pos'] == 'V': key = 'V:%s:%s' % (s['root'], s['form'])
        elif s['lem']:
            key = 'L:' + s['lem']
            if key == 'L:<insa`n' and 'ناس' in skel(t): key = 'X:naas'
            if key == 'L:*aA' and s['pos'] != 'DEM': key = 'L:*uw'   # ذَا / ذَوَا: ذُو'nun -i hali ve ikili (sahibi); مَنْ ذَا'daki ذَا isaret
            if key == 'L:<iy~aA':   # إِيَّاكَ corpus'ta tek zamir (LEM:iyyâ 2MS); sonundaki ek ayri birim: إِيَّا + ـكَ (seni)
                S += [SUF[f] for f in s['feat'] if f in SUF][:1]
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
# ---------- Turk Mushafi yazimi: gosterilen metin ----------
# Medine Mushafi (Tanzil) idgam ve ihfadaki sessiz harfi harekesiz birakir (مِن قَبْلِ، مِن رَّبِّهِمْ، عَبَدتُّمْ), iklabda küçük mim
# koyar (مِنۢ بَعْدِ). Turkiye'de basilan Mushaflarda bu harfler cezimli yazilir, sonraki harfe idgam seddesi konmaz:
# مِنْ قَبْلِ، مِنْ رَبِّهِمْ، عَبَدْتُمْ، مِنْ بَعْدِ. Okunus (Latin harfli) bu yazima uyar: min rabbihim, abedtüm.
IKLAB = '\u06e2\u06ed'
UNSUZ = set('بتثجحخدذرزسشصضطظعغفقكلمنهوية') | set('ءؤئ')
def harf_birimleri(t):
    """[harf, [isaretler]]; küçük vav/ye (ۥ ۦ) onceki harfin isareti sayilir"""
    out = []
    for ch in t:
        if out and (unicodedata.combining(ch) or ch in '\u06e5\u06e6'): out[-1][1].append(ch)
        else: out.append([ch, []])
    return out
def turk_yazimi(t, m=None):
    if m and 'POS:INL' in m: return t                         # hurûf-ı mukattaa (كٓهيعٓصٓ) oldugu gibi
    U = harf_birimleri(t)
    for u in U: u[1] = [x for x in u[1] if x not in IKLAB]
    cez = [False] * len(U)
    for i, (h, ms) in enumerate(U):
        if ms or h not in UNSUZ: continue
        if h == 'ة' and i == len(U) - 1: continue               # sondaki harekesiz ة cezim almaz (durakta h okunur)
        on = U[i - 1] if i else None
        if h == 'و' and on and '\u064f' in on[1]: continue      # uzun u: قَالُوا
        if h == 'ي' and on and '\u0650' in on[1]: continue      # uzun i: فِيهِ
        if h == 'ل' and i + 1 < len(U) and '\u0651' in U[i + 1][1] and on and (on[0] == 'ا' and not set(on[1]) - {'\u0653'} or (on[0] == 'ل' and set(on[1]) & {'\u064e', '\u0650'})):
            continue                                               # takının lâmı güneş harfinden once: الرَّحْمَٰنِ، لِلنَّاسِ، وَلَلدَّارُ، ءَآلذَّكَرَيْنِ
        ms.append('\u0652'); cez[i] = True
    for i, (h, ms) in enumerate(U):
        if '\u0651' in ms and (i == 0 or cez[i - 1]): ms.remove('\u0651')   # idgam seddesi: مِن رَّبِّ -> مِنْ رَبِّ
    return ''.join(h + ''.join(ms) for h, ms in U)
BAS_SESLI = {'e': '\u064e', 'a': '\u064e', 'i': '\u0650', 'u': '\u064f'}
def bas_sesli(t, m=None):
    """okumaya bu kelimeyle baslanirsa vasl elifine baslangic harekesi: اَلْحَمْدُ، اِهْدِنَا، اُدْعُوا، اَللَّهُ"""
    if not t.startswith('ا') or len(t) < 2 or unicodedata.combining(t[1]): return t
    k = okunus.Kelime(t, m)
    return 'ا' + BAS_SESLI[k.bas] + t[1:] if k.vasl_basli() and k.bas in BAS_SESLI else t
def gosterim(t, m, patched, basta=False):
    """uygulamada gosterilen yazilis: npm metni Tanzil yazimina, sonra Turk Mushafi yazimina; okumanin basindaysa vasl elifi harekeli"""
    t = goster(t) if patched else t
    return bas_sesli(turk_yazimi(t, m), m) if basta else turk_yazimi(t, m)

# ---------- elle yazilan Arapca: kelime kartindaki yazilis (ar) ve notlar (x) ----------
ARAP = re.compile('[\u0600-\u06ff\u08a0-\u08ff\ufb50-\ufdff\ufe70-\ufeff](?:[\u0600-\u06ff\u08a0-\u08ff\ufb50-\ufdff\ufe70-\ufeff\\s]*'
                  '[\u0600-\u06ff\u08a0-\u08ff\ufb50-\ufdff\ufe70-\ufeff])?')   # index.html'deki AR ile ayni parcalar
HAREKELI = re.compile('[\u064b-\u0652\u0670]')
def el_anahtar(t):
    """imlai (elle yazilan) kelimeyi Mushaf yazilisiyla eslestirmek icin: آ = ءَا, ٰ = ا, ا onundeki üstün, cezim ve küçük harfler sayilmaz"""
    t = re.sub('\u0640([\u064b-\u0652]*)\u0654([\u064b-\u0652]*)', 'ء\\1\\2', t)   # بِـَٔايَٰتِنَا: kursusuz hemze
    t = norm(t.replace('آ', 'ءَا').replace('\u0670', 'ا')).replace('\u0652', '')
    return re.sub('\u064e([\u064b-\u065f]*)(?=ا)', r'\1', t)
class ElleYazi:
    """notlardaki ve kelime kartindaki Arapca: Turk Mushafi yazimi (sondaki harekesiz harfe cezim, okumanin basindaki vasl elifine hareke)
    ve her parcanin okunusu. Morfoloji, ayni yazilisla Kur'an'da gecen kelimeden alinir."""
    def __init__(self, words):
        self.lk = collections.defaultdict(collections.Counter)
        for _, _, t, m, patched in words:
            if m: self.lk[el_anahtar(goster(t) if patched else t)][m] += 1
        self.okunus, self.st = {}, collections.Counter()
        self.kart = {}   # listedeki kelimenin kartindaki yazilisi -> kartindaki okunusu: notta ayni yazilisla gecen kelime ayni okunur
    def morf(self, w):
        c = self.lk.get(el_anahtar(w)); self.st['morf' if c else 'morfsuz'] += 1
        return c.most_common(1)[0][0] if c else None
    def ornek(self, part):
        """virgulsuz bir ornek: (gosterim, okunus)"""
        ws = part.split(); ms = [self.morf(w.strip('ـ')) for w in ws]
        disp = ' '.join(w if 'ـ' in w else (bas_sesli(turk_yazimi(w, m), m) if j == 0 else turk_yazimi(w, m)) for j, (w, m) in enumerate(zip(ws, ms)))
        oku = [(w.strip('ـ'), m) for w, m in zip(ws, ms)]
        sesli = re.match('\u0640[\u064b-\u0652]', ws[0])   # sesliyle baslayan ek (ـُونَ, ـِي): ipucundaki gibi gecici bir ب ile okunur
        if sesli: oku[0] = ('\u0628' + ws[0][1:].rstrip('\u0640'), None)
        ok = okunus.birlestir(okunus.okunuslar(oku), False, False)   # yazildigi gibi, durmadan
        if sesli: ok = ok[1:] if ok.startswith('b') else ''
        if ws[0].startswith('ـ'): ok = '-' + ok           # ek: ـهُمْ -hüm, ـُونَ -ûne
        elif len(ws) == 1 and not ws[0].endswith('ـ') and disp in self.kart: ok = self.kart[disp]   # نِعْمَة ni’met (kartindaki gibi; ni’meh degil)
        if ws[-1].endswith('ـ'): ok += '-'               # on ek: سَـ se-
        return disp, ok
    def parca(self, run):
        if not HAREKELI.search(run): return run          # kok harfleri (ق و م), ال, يـ تـ نـ: oldugu gibi
        out, oks = [], []
        for part in re.split('(\\s*،\\s*)', run):
            if '،' in part or not part.strip(): out.append(part); continue
            d, o = self.ornek(part); out.append(d); oks.append(o)
        d = ''.join(out)
        if all(oks): self.okunus[d] = ', '.join(oks)
        return d
    def metin(self, x):
        return ARAP.sub(lambda mm: self.parca(mm.group()), x)

def ipucu_okunuslari(EY, sayfa):
    """index.html'deki Arapca ipuclarinin (TIPS) metninde her Arapca parcanin okunusu, metindeki sirayla (AR ile ayni parcalar).
    Harf ya da isaret gosteren parcada (ع ل م، ـّ), tek basina harf-i tarifte (اَلْ) ve hemen ardindan okunusu elle yazilmis parcada (رَبِّ الْعَٰلَمِينَ rabbil-âlemîn,
    وَ (ve)) bos kalir. Ipucu metni Turk Mushafi yazimindadir: vasl elifindeki baslangic harekesi morfoloji aramasi icin kaldirilir
    (اَلْكِتَٰبُ -> الْكِتَٰبُ: el-kitâbü). Sesliyle baslayan ek (ـُونَ) gecici bir ب ile okunur: -ûne."""
    i, j = sayfa.find('const TIPS=['), sayfa.find('\nconst TIP={};')
    if i < 0 or j < 0: raise SystemExit('index.html icinde TIPS bulunamadi')
    latin = lambda x: ''.join(c for c in x.replace('İ', 'i').lower() if c.isalpha() and c < '\u0590')
    out = {}
    for m in re.finditer(r"\{id:'(\w+)'.*?,t:'((?:[^'\\]|\\.)*)'", sayfa[i:j]):
        t, oks = m.group(2), []
        for r in ARAP.finditer(t):
            run, ok = r.group(), ''
            if re.search('[\u0621-\u063a\u0641-\u064a]', run) and HAREKELI.search(run):
                if re.match('\u0640[\u064b-\u0652]', run):
                    o = okunus.birlestir(okunus.okunuslar([('\u0628' + run[1:].rstrip('\u0640'), None)]), False, False)
                    ok = '-' + o[1:] if o.startswith('b') else ''
                elif re.sub('[^\u0621-\u064a]', '', run) != '\u0627\u0644':   # tek basina harf-i tarif (اَلْ): okunusu elle yazili (el-)
                    ok = EY.okunus.get(EY.parca(re.sub('(^|\\s)\u0627[\u064e\u064f\u0650]', '\\1\u0627', run)), '')
                sonra = latin(ARAP.split(t[r.end():], 1)[0])
                if ok and sonra.startswith(latin(ok)[:4]): ok = ''
            oks.append(ok)
        if any(oks): out[m.group(1)] = oks
    return out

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

def duraklar(words):
    """her ayet icin kelime basina 'ardinda durak (vakf) isareti var mi' listesi; npm metniyle harf iskeletinden hizalanir"""
    npm = {(c, a): npm_belirtec(u) for c, a, u in load_npm()}
    ayet = collections.defaultdict(list)
    for c, a, t, m, patched in words: ayet[(c, a)].append(t)
    out, st = {}, collections.Counter()
    for key, ts in ayet.items():
        f = hizala(ts, npm[key])
        if f is None and len(npm[key]) == len(ts):   # yazim farki (يَٰصَىٰحِبَىِ / یَٰصَٰحِبَیِ): sayi ayniysa sirayla
            f = [any(ch in DURAK for ch in x) for x in npm[key]]; st['sirayla'] += 1
        if f is None: st['hizalanamadi'] += 1; f = [False] * len(ts)
        out[key] = f
    return out, st

KELIME_OK = {}   # kelime kelime cozumde ve ipucunda tek tek gosterilen yazilis -> okunus
def kelime_ok(disp, ws):
    """disp: ekranda gosterilen yazilis (bir kelime ya da ipucunun anlattigi kelimeler); ws: [(yazilis, morfoloji)].
    Tek kelime basta okunur, son harekesi korunur (sekil: el-âlemîne); birden cok kelime aradaki baglanmayla okunur (resûlullâhi)."""
    if disp not in KELIME_OK:
        KELIME_OK[disp] = okunus.sekil(*ws[0]) if len(ws) == 1 else okunus.birlestir(okunus.okunuslar(ws), False, False)

def okunus_satiri(ws, flags=None, buyuk=True):
    """ws: [(Tanzil yazilisi, morfoloji)] -> tek satir Turkce okunus (durak isaretinde virgul)"""
    return okunus.birlestir(okunus.okunuslar(ws, flags), buyuk)

def meal_gruplari(meal):
    """Diyanet meali bazen ardisik ayetleri tek cumleyle cevirir ve ayni metni her birine yazar: (sure, ayet) -> (ilk ayet, son ayet)"""
    out, grp = {}, []
    for k in sorted(meal) + [None]:
        if k and grp and grp[-1][0] == k[0] and grp[-1][1] == k[1] - 1 and meal[grp[-1]] == meal[k]: grp.append(k); continue
        for g in grp: out[g] = (grp[0][1], grp[-1][1])
        grp = [k]
    return out

def okuma(words, top, DUR):
    idx = {k: i for i, k in enumerate(top)}
    ayet = collections.defaultdict(list)
    for c, a, t, m, patched in words: ayet[(c, a)].append((t, m, patched))
    meal, sure = load_meal(); mg = meal_gruplari(meal)
    segtab, segok, segno, ayetler, need = [], [], {}, [], {}
    sifatlar = frozenset(s['lem'] for _, _, _, m, _ in words if m for s in parse(m)[1] if s['pos'] == 'ADJ')
    st = collections.Counter()
    for key in sorted(ayet):
        ws = ayet[key]
        flags = DUR[key]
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
        # listedeki kelimelerin hepsi bilinince bile 2 kelimelik ardisik okunur parca cikmiyorsa ayet alinmaz
        en, run, prev = 0, 0, None
        for i, p in ok:
            run = run + len(p) if prev == i - 1 else len(p); prev = i; en = max(en, run)
        if en < 2: continue
        ref = []
        for i, p in ok:
            ip = [','.join(x) for x in ipuclari([(t, m, ks) for t, _, _, m, ks in p], sifatlar)]
            # parca ayetin basinda ya da durak isaretinden sonra baslar, ayet sonunda ya da durakta biter: okunusu tek basina gecerli
            okn = okunus_satiri([(t, m) for t, _, _, m, _ in p], buyuk=False)
            sk = (tuple((turk_yazimi(t, m) if j else bas_sesli(turk_yazimi(t, m), m), u, v, x) for j, ((t, u, v, m, _), x) in enumerate(zip(p, ip))), okn)
            if sk not in segno:
                segno[sk] = len(segtab); segok.append(okn)
                for j, (t, _, _, m, _) in enumerate(p): kelime_ok(sk[0][j][0], [(t, m)])
                for j, x in enumerate(ip):   # ipucunun anlattigi birden cok kelime (index.html'deki tipsIn ile ayni: id.alt:n)
                    for tk in filter(None, x.split(',')):
                        n = min(int(re.fullmatch(r'\w+(?:\.\w+)?(?::(\d+))?', tk).group(1) or 1), len(p) - j)
                        if n > 1: kelime_ok(' '.join(d[0] for d in sk[0][j:j + n]), [(t, m) for t, _, _, m, _ in p[j:j + n]])
                segtab.append([[t, list(u)] + ([v] if v or x else []) + ([x] if x else []) for t, u, v, x in sk[0]])
                if len(p) >= 2: need[segno[sk]] = {top[x] for _, u, _, _ in sk[0] for x in u}
                for x in ip:
                    for tk in filter(None, x.split(',')): st['ip:' + re.split('[.:]', tk)[0]] += 1
            ref.append([i, segno[sk]])
        c, a = key
        ayetler.append([c, a, len(parca), 1 if key in TANIDIK_AYET or c in TANIDIK_SURE else 0, meal[key], ref] + ([list(mg[key])] if mg[key][0] != mg[key][1] else []))
    st['ayet'] = len(ayetler); st['parca'] = len(segtab)
    print('ipucu (parca sayisi):', ' '.join('%s=%d' % (k[3:], v) for k, v in sorted(st.items(), key=lambda x: -x[1]) if k.startswith('ip:')))
    for k in [k for k in st if k.startswith('ip:')]: del st[k]
    return {'sure': sure, 'parca': segtab, 'parcaOkunus': segok, 'ayet': ayetler}, list(need.values()), st

def ogrenme_sirasi(nz_sira, kalan, needs):
    """1. asama: namaz metinlerinin kelimeleri (nz_sira, hazir sira). 2. asama: kalanlar siklik sirasiyla, ama siradaki
    PENCERE kelimeden yeni ayet parcasi acani one al; hicbir kelime 2. asamadaki siklik yerinden PENCERE basamaktan fazla geri kalmaz."""
    sira, known = list(nz_sira), set(nz_sira)
    rem, r, p1 = list(kalan), {k: i for i, k in enumerate(kalan)}, len(nz_sira)
    while rem:
        best = None
        if r[rem[0]] + PENCERE > len(sira) - p1:
            for k in rem[:PENCERE]:
                kn = known | {k}
                gain = sum(1 for n in needs if k in n and n <= kn)
                if gain and (best is None or gain > best[0]): best = (gain, k)
        k = best[1] if best else rem[0]
        sira.append(k); rem.remove(k); known.add(k)
    return {k: i + 1 for i, k in enumerate(sira)}

# ---------- namaz sureleri ve dualari: once bunlarin kelimeleri ogrenilir ----------
# (ad, [(sure, ayet, namazda okunan kismin ilk kelimesi (harf iskeleti) ya da None)])
def _sure(c, n): return [(c, a, None) for a in range(1, n + 1)]
# metinler en az yeni kelimesi kalan once gelecek sekilde siralanir; esitlikte bu listedeki sira (Kâfirûn Kevser'den once:
# iyyâke'deki ـكَ Fatiha'ya alininca da ilk surumdeki sira Fatiha, Kâfirûn, İhlâs, Kevser kalsin)
NAMAZ = [('Fâtiha', _sure(1, 7)), ('Fîl', _sure(105, 5)), ('Kureyş', _sure(106, 4)), ('Mâûn', _sure(107, 7)), ('Kâfirûn', _sure(109, 6)),
         ('Kevser', _sure(108, 3)), ('Nasr', _sure(110, 3)), ('Tebbet', _sure(111, 5)), ('İhlâs', _sure(112, 4)), ('Felak', _sure(113, 5)),
         ('Nâs', _sure(114, 6)), ('Rabbenâ duaları', [(2, 201, 'ربنا'), (14, 41, None)]), ('Âyetü’l-Kürsî', [(2, 255, None)])]
# Bakara 201'in namazda okunan kismi رَبَّنَا ile baslar; Diyanet mealinin sonundaki '" diyenler vardır' bu kisma ait degil
MEAL_KIRP = {(2, 201): ('" diyenler vardır', '.')}

# ---------- dualar, kisa sureler ve Yasin: listenin ilk 359 kartindan sonra (3. asama) bunlarin kelimeleri gelir ----------
def _ayet(c, a, b): return [(c, x, None) for x in range(a, b + 1)]
YASIN = [(1, 7), (8, 12), (13, 19), (20, 25), (26, 32), (33, 36), (37, 40), (41, 44), (45, 54), (55, 64), (65, 68), (69, 76), (77, 83)]   # konu bolumleri; meal gruplarini bolmez
# her adimda en az yeni kelimesi kalan metin secilir (esitlikte bu listedeki sira); Yasin bolumleri sirayla gelir
METINLER = [('Salavât âyeti', [(33, 56, None)]), ('Rabbiğfir verham', [(23, 118, 'رب')]), ('Rabbenâ zalemnâ', [(7, 23, 'ربنا')]),
            ('Rabbenâ tekabbel minnâ', [(2, 127, 'ربنا')]), ('Rabbenâ lâ tuziğ', [(3, 8, None)]), ('Rabbic’alnî', [(14, 40, None)]),
            ('Rabbenâ heb lenâ', [(25, 74, 'ربنا')]), ('Ve in yekâdü', _ayet(68, 51, 52)), ('Asr', _sure(103, 3)),
            ('Rabbişrah lî', [(20, 25, 'رب')] + _ayet(20, 26, 28)), ('Sübhâne rabbike', _ayet(37, 180, 182)), ('Tekâsür', _sure(102, 8)),
            ('Kadir', _sure(97, 5)), ('Zilzâl', _sure(99, 8)), ('İnşirâh', _sure(94, 8)), ('Lekad câeküm', _ayet(9, 128, 129)),
            ('Kulillâhümme', _ayet(3, 26, 27)), ('Lâ ilâhe illâ ente', [(21, 87, 'لا')]), ('Hüvallâhüllezî', _ayet(59, 22, 24)),
            ('Âmenerrasûlü', _ayet(2, 285, 286))] + [('Yâsîn %d–%d' % (a, b), _ayet(36, a, b)) for a, b in YASIN]
# metin ayetin ortasindan basliyorsa ya da meal grubu metnin disina tasiyorsa meal kirpilir: (sure, ayet) -> (baslangic, bitis ya da None)
MEAL_KES = {(23, 118): ('Rabbim!', None), (7, 23): ('Rabbimiz!', '" dediler'), (2, 127): ('Rabbimiz!', None),
            (25, 74): ('Rabbimiz!', '" derler'), (68, 51): ('Doğrusu inkar', None), (20, 25): ('Rabbim!', '. Ailemden'),
            (21, 87): ('Senden başka', '" diye')}

def namaz_birimleri(words, tanimlar=NAMAZ):
    """metinlerdeki (namaz metinleri ya da METINLER) birimler, ilk gectikleri sirayla"""
    ayet = collections.defaultdict(list)
    for c, a, t, m, patched in words: ayet[(c, a)].append((t, m))
    out = []
    for ad, ayetler in tanimlar:
        for c, a, bas in ayetler:
            ws = ayet[(c, a)]
            if bas: ws = ws[next(i for i, (t, _) in enumerate(ws) if harfler(t) == bas):]
            for t, m in ws:
                if m: out += [k for k in sum(units(t, m), []) if k not in out]
    return out

def metin_verisi(words, liste, DUR, tanimlar):
    """Her metin: [ad, [[sure, ayet, kelimeler, okunus]...], [[sure, ilk ayet, son ayet, meal]...]]; kelime: [yazilis, birimler, fiil kisisi].
    Birimler listedeki kelimelerin numarasi (hepsi listede). Ayrica her metnin birimleri, ilk gectikleri sirayla.
    Meal grubu metnin disina tasiyorsa (Taha 25-35) metnin ayetleriyle sinirlanir ve meal MEAL_KES ile kirpilir."""
    idx = {k: i for i, k in enumerate(liste)}
    meal, _ = load_meal(); mg = meal_gruplari(meal)
    ayet = collections.defaultdict(list)
    for c, a, t, m, patched in words: ayet[(c, a)].append((t, m, patched))
    metinler, birimler = [], []
    for ad, ayetler in tanimlar:
        V, ml, gor, bs = [], [], set(), []
        for c, a, bas in ayetler:
            ws, fl = ayet[(c, a)], DUR[(c, a)]
            if not ws: raise SystemExit('metinde ayet yok: %d:%d' % (c, a))
            if bas:
                j0 = next(i for i, (t, _, _) in enumerate(ws) if harfler(t) == bas); ws, fl = ws[j0:], fl[j0:]
            kel = []
            for j, (t, m, patched) in enumerate(ws):
                if m is None: raise SystemExit('metinde cozumlenmemis kelime: %d:%d %s' % (c, a, t))
                ks = sum(units(t, m), [])
                if any(k not in idx for k in ks): raise SystemExit('metin kelimesi listede yok: %d:%d %s %s' % (c, a, t, ks))
                bs += [k for k in ks if k not in bs]
                v = fiil_kodu(m)
                d = gosterim(t, m, patched, j == 0 or fl[j - 1]); kelime_ok(d, [((goster(t) if patched else t), m)])
                kel.append([d, [idx[k] for k in ks]] + ([v] if v else []))
            V.append([c, a, kel, okunus_satiri([((goster(t) if p else t), m) for t, m, p in ws], fl)])
            sa = [x for cc, x, _ in ayetler if cc == c]
            g0 = mg[(c, a)]; g = (max(g0[0], min(sa)), min(g0[1], max(sa)))
            if (c, g) not in gor:
                gor.add((c, g)); mt = meal[(c, a)]
                if (c, a) in MEAL_KIRP:
                    eski, yeni = MEAL_KIRP[(c, a)]
                    if not mt.endswith(eski): raise SystemExit('meal kirpilamadi: %d:%d' % (c, a))
                    mt = mt[:-len(eski)].lstrip('"') + yeni
                elif (c, a) in MEAL_KES:
                    b, e = MEAL_KES[(c, a)]; i0 = mt.find(b); i1 = mt.find(e, i0) if e else len(mt)
                    if i0 < 0 or i1 < 0: raise SystemExit('meal kirpilamadi: %d:%d' % (c, a))
                    mt = mt[i0:i1]
                elif bas or g != g0: raise SystemExit('meal metnin disina tasiyor (MEAL_KES gerekli): %d:%d' % (c, a))
                ml.append([c, g[0], g[1], mt])
        metinler.append([ad, V, ml]); birimler.append(bs)
    return metinler, birimler

def metin_sirasi(birimler, bilinen=(), ilk=None, zincir=None):
    """metinlerin ogrenme sirasi: ilk (varsa) once, sonra her adimda en az yeni kelimesi kalan metin, esitlikte tanim sirasi.
    Siralamada yalniz yeni kelimeler sayilir; fiilin kisi harfi ve kalibi metinle birlikte gelir ama sayilmaz.
    zincir: metin -> ondan once bitmesi gereken metin (Yasin bolumleri sirayla). Doner: [(metin, yeni kart sayisi)], kart sirasi"""
    sira, known, kalan, mo, zincir = [], set(bilinen), list(range(len(birimler))), [], zincir or {}
    while kalan:
        if ilk is not None and not mo: i = ilk
        else: i = min((j for j in kalan if zincir.get(j) not in kalan),
                      key=lambda j: (sum(1 for k in birimler[j] if k not in known and not ekkalip(k)), j))
        yeni = [k for k in birimler[i] if k not in known]
        sira += yeni; known |= set(yeni); kalan.remove(i); mo.append((i, len(yeni)))
    return mo, sira

def namaz_metinleri(words, liste, DUR):
    """namaz metinleri (metin_verisi) ve ogrenme sirasi: once Fatiha, sonra her adimda en az yeni kelimesi kalan metin"""
    metinler, birimler = metin_verisi(words, liste, DUR, NAMAZ)
    mo, sira = metin_sirasi(birimler, ilk=0)
    return metinler, birimler, mo, sira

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
    kb = {i for i, it in enumerate(items) if it['k'] in ('onek', 'kalip')}
    for ad in ('r', 'o'):
        # siklik sirasinda kisi harfleri ve kaliplar bastan bilinir sayilir (sira onlarsiz karsilastirilir)
        sira = sorted((i for i in range(len(items)) if ad == 'o' or i not in kb), key=lambda i: items[i][ad])
        kn = set() if ad == 'o' else set(kb); cov = 0; out[ad] = {'kapsam': []}
        for n, i in enumerate(sira, 1):
            kn.add(i); cov += items[i]['n']; out[ad]['kapsam'].append(cov / denom * 100)
            if 'ilk' not in out[ad] and acik(kn): out[ad]['ilk'] = n
            if n == 50: out[ad]['k50'] = len(acik(kn))
    son = acik(set(range(len(items))))
    return {'pencere': PENCERE, 'ilkSiklik': out['r']['ilk'], 'ilk': out['o']['ilk'], 'k50Siklik': out['r']['k50'], 'k50': out['o']['k50'],
            'kayip': round(max(a - b for a, b in zip(out['r']['kapsam'], out['o']['kapsam'])), 2),
            'parca': len(son), 'tam': sum(1 for v, tam in son.values() if tam), 'tanidik': sum(1 for v, tam in son.values() if v[3])}

# ---------- uzun metinler: belli araliklarla acilan, ardisik ayetlerden olusan metinler ----------
# uzunluk adim adim artar (Mushaf'ta bir sayfa ~128 kelime)
# namaz metinleri bitince (Ayetu'l-Kursi ~50 kelime) uzun metinler ~30 kelimeden baslar
UZUN = [(26, 40), (30, 44), (34, 50), (38, 56), (44, 62), (50, 70), (54, 76), (58, 82), (62, 88), (66, 96)]   # (en az, en cok kelime)
def uzun_esikleri(p1, n):
    """namaz metinleri bittikten sonra (p1) listenin sonuna (n) kadar esit araliklarla UZUN kadar esik"""
    adim = (n - p1) / len(UZUN)
    return [(p1 + round(adim * (i + 1)), lo, hi) for i, (lo, hi) in enumerate(UZUN)]
TUR = {'V': 'f', 'N': 'i', 'ADJ': 'i', 'NUM': 'i', 'T': 'i', 'LOC': 'i', 'PN': 'o', 'PRON': 'z', 'DEM': 'z', 'REL': 'z'}

def uzun_metinler(words, top, sira, esikler, haric, DUR, n_liste=None):
    """Her esik icin, o sayida kelime ogrenme sirasiyla bilinince kelimelerinin en cogu bilinen ardisik ayetler secilir.
    250 kelimenin hepsi bilinse de tamamen bilinen ardisik ayet dizisi en cok 3 ayet oldugundan bilinmeyen kelimeye izin verilir.
    Metin meal gruplarinin sinirinda baslar ve biter; ayni sureden ikinci metin ve ortusen ayet secilmez.
    Kelime: [yazilis, birimler, fiil kisisi]; birim listedeyse kelime no, degilse 'tur:kok' (f fiil, i isim, o ozel isim, z zamir, h edat).
    n_liste: secimde 'listede' sayilan ilk kartlar (ogrenme sirasinda); METINLER'in kelimeleri secimi degistirmesin diye ilk 359 kart."""
    idx = {k: i for i, k in enumerate(top)}
    n_liste = n_liste or len(top)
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
    def kelime(t, m, patched, basta=False):
        if m is None and patched: m = tamamla(t)
        ks, refs = [], []
        if m is not None:
            P, G, S = units(t, m); ks = P + G + S
            stems = [s for s in parse(m)[1] if s['pos'] != 'INL']
            refs += [idx[k] if k in idx else 'h:' for k in P if k in idx or not ekkalip(k)]   # listede olmayan kalip (VI, VII...) gosterilmez
            refs += [idx[k] if k in idx else '%s:%s' % (TUR.get(s['pos'], 'h'), root_ar(s['root'])) for k, s in zip(G, stems)]
            refs += [idx[k] if k in idx else 'z:' for k in S]
        if not refs: refs = ['m:' if m and 'POS:INL' in m else '?:']
        v = fiil_kodu(m) if m else ''
        d = gosterim(t, m, patched, basta); kaynak.setdefault(d, ((goster(t) if patched else t), m))
        return [d, refs] + ([v] if v else []), (max(sira.get(k, 999) for k in ks) if ks else 999), m
    V, kaynak = [], {}
    for key in sorted(ayet):
        fl = DUR[key]
        ws = [kelime(*x, basta=j == 0 or fl[j - 1]) for j, x in enumerate(ayet[key])]
        okn = okunus_satiri([((goster(t) if p else t), w[2]) for (t, _, p), w in zip(ayet[key], ws)], fl)
        V.append((key, [w for w, _, _ in ws], [n for _, n, _ in ws], okn))
    kullanilan, sureler, out, onceki = set(haric), set(), [], 0
    for esik, lo, hi in esikler:
        best, lo = None, max(lo, onceki)   # metin bir oncekinden kisa olmaz (tam sure haric)
        for i in range(len(V)):
            c, a = V[i][0]
            if mg[(c, a)][0] != a or V[i][0] in kullanilan: continue
            n = kn = ln = bilinmez = 0
            for j in range(i, len(V)):
                cj, aj = V[j][0]
                if cj != c or V[j][0] in kullanilan: break
                nd = V[j][2]; n += len(nd); kn += sum(1 for x in nd if x <= esik); ln += sum(1 for x in nd if x <= n_liste)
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
        out.append([esik, c, [[V[x][0][1], V[x][1], V[x][3]] for x in range(i, j + 1)], ml])
        for x in range(i, j + 1):
            for w in V[x][1]: kelime_ok(w[0], [kaynak[w[0]]])
        print('uzun metin %3d kelimede: %s %d-%d, %d kelime, bilinen %%%d, listede %%%d' % (esik, sure[c - 1], V[i][0][1], V[j][0][1], n, 100 * kn / n,
              100 * sum(1 for x in range(i, j + 1) for y in V[x][2] if y <= n_liste) / n))
    return out

def sekil_anlamlari():
    """kartlardaki 'Kur'an'daki sekilleri' icin anlamlar (sekil_anlamlari.tsv): (birim, sekil) -> anlam"""
    out = {}
    for l in open(os.path.join(HERE, 'sekil_anlamlari.tsv'), encoding='utf-8'):
        if not l.strip() or l.startswith('#'): continue
        k, _, f, _, m = l.rstrip('\n').split('\t')
        if ARAP.search(m) or not m.strip(): raise SystemExit('sekil anlami bos ya da Arapcali: %s %s %s' % (k, f, m))
        if (k, f) in out: raise SystemExit('sekil anlami iki kez: %s %s' % (k, f))
        out[(k, f)] = m
    return out

def main():
    words, st = all_words()
    cnt = collections.Counter(); roots = collections.defaultdict(collections.Counter)
    forms = collections.defaultdict(collections.Counter); denom = 0; perword = []
    cntkb = collections.Counter()   # fiilin kisi harfi ve kalibi: kac kelimede (pay hesabina girmez)
    kbsekil = {}                     # (ek/kalip, yazilis) -> (fiil, baska on ya da son eki var mi): kartta her ornek baska fiilden
    fm = collections.defaultdict(collections.Counter)   # yazilis -> morfoloji (kelime sekillerinin okunusu icin)
    for _, _, t, m, patched in words:
        if m is None: denom += 1; perword.append(None); continue
        fm[goster(t) if patched else t][m] += 1
        P, G, S = units(t, m)
        perword.append([k for k in P + G + S if not ekkalip(k)])
        for k in P + G + S:
            if ekkalip(k):
                cntkb[k] += 1
                if not patched:
                    forms[k][t] += 1
                    kbsekil[(k, t)] = (next((g for g in G if g.startswith('V:')), ''), any(not ekkalip(x) for x in P) or bool(S))
                continue
            denom += 1
            if k.startswith('?'): continue
            cnt[k] += 1
            if not patched: forms[k][t] += 1
        for s in parse(m)[1]:
            if s['root'] and s['pos'] != 'INL':
                k = 'V:%s:%s' % (s['root'], s['form']) if s['pos'] == 'V' else ('L:' + s['lem'] if s['lem'] else None)
                if k == 'L:*aA' and s['pos'] != 'DEM': k = 'L:*uw'
                if k: roots[MERGE.get(k, k)][s['root']] += 1
    roots['X:naas'] = roots['L:<insa`n']
    rank = sorted(cnt.items(), key=lambda x: -x[1])   # esitlikte Mushaf'taki ilk gecis sirasi
    # listenin ilk 359 karti METINLER icin yapilan duzeltmelerden (ELLE_METIN) onceki sayimla siralanir: o kartlarin sirasi degismez
    cnt_sira = collections.Counter(k for _, _, t, m, _ in all_words(metin=False)[0] if m for k in sum(units(t, m), [])
                                   if not ekkalip(k) and not k.startswith('?'))
    top = [k for k, _ in sorted(cnt_sira.items(), key=lambda x: -x[1])[:250]]
    topset = set(top)
    # liste: en sik 250 + namaz metinlerinin (Fatiha, namaz sureleri, Rabbena dualari, Ayetu'l-Kursi) geri kalan kelimeleri, siklik sirasiyla
    ek = sorted([k for k in namaz_birimleri(words) if k not in topset and not ekkalip(k)], key=lambda k: -cnt_sira[k])
    # fiil -> o fiille gecen kisi harfleri ve kaliplar; listeye yalniz listedeki fiillerinkiler girer
    bagli = collections.defaultdict(set)
    for _, _, t, m, patched in words:
        if m is None: continue
        P, G, S = units(t, m)
        for g in G:
            if g.startswith('V:'): bagli[g] |= {k for k in P if ekkalip(k)}
    EKKALIP = ['K:ya', 'K:ta', 'K:na', 'K:a', 'B:II', 'B:III', 'B:IV', 'B:V', 'B:VI', 'B:VII', 'B:VIII', 'B:IX', 'B:X']
    kullanilan = set().union(*(bagli[k] for k in top + ek))
    kbl = [k for k in EKKALIP if k in kullanilan]
    eski = top + ek + kbl   # ilk 359 kart (namaz metinleri, sonra en sik kelimeler)
    # sonra dualarin, kisa surelerin ve Yasin'in (METINLER) listede olmayan kelimeleri, siklik sirasiyla; yeni kaliplar en sonda
    yeni = sorted([k for k in namaz_birimleri(words, METINLER) if k not in set(eski) and not ekkalip(k)], key=lambda k: -cnt[k])
    kullanilan2 = set().union(*(bagli[k] for k in yeni))
    kbl2 = [k for k in EKKALIP if k in kullanilan2 and k not in kbl]
    if (kullanilan | kullanilan2) - set(kbl + kbl2): raise SystemExit('bilinmeyen ek/kalip: %s' % ((kullanilan | kullanilan2) - set(kbl + kbl2)))
    liste = eski + yeni + kbl2
    eksik = [k for k in liste if k not in A]
    if eksik: raise SystemExit('anlami yazilmamis: %s' % eksik)
    fazla = [k for k in A if k not in set(liste)]
    if fazla: raise SystemExit('listede olmayan anlam: %s' % fazla)
    lset = set(liste)
    cum = lambda n: sum(v for _, v in rank[:n]) / denom
    # bir kelime, on ekleri + govdeleri + zamir ekleri listedeyse "tamamen kapsanir"
    kelime_kapsam = sum(1 for g in perword if g and all(k in topset for k in g)) / len(words)
    kelime_kapsam_l = sum(1 for g in perword if g and all(k in lset for k in g)) / len(words)

    HARF_EK = {'S:3MS': 'ه', 'S:3MP': 'هم', 'S:2MP': 'كم', 'S:1P': 'نا', 'S:3FS': 'ها', 'S:2MS': 'ك', 'S:1S': 'ي',
               'S:3FP': 'هن', 'S:3D': 'هما', 'S:2D': 'كما', 'S:2FS': 'ك', 'S:2FP': 'كن'}
    def anahtar(f):
        # harekesiz iskelet, hemze yazimlari tek isaret: لَهُمْ / لَهُم, أَءِذَا / أَئِذَا ayni ornek sayilir;
        # kelime icindeki kucuk ye/vav harf sayilir: إِبْرَٰهِۦمَ = إِبْرَٰهِيمَ
        f = re.sub('\u06e6(?=[\u064b-\u0652\u0670\u06d6-\u06ed]*[\u0621-\u064a])', 'ي', f)
        f = re.sub('\u06e5(?=[\u064b-\u0652\u0670\u06d6-\u06ed]*[\u0621-\u064a])', 'و', f)
        return re.sub('[ءئؤأإآ]', 'ء', skel(f))
    def ornekler(k):
        fs = [f for f, c in forms[k].most_common() if c >= 3 and harfler(f) not in SEKIL_DISI.get(k, ())]
        if ekkalip(k):   # kisi harfi ve kalip: uc ayri fiil, mumkunse baska eki olmayan sekliyle
            out, gor = [], set()
            for f in sorted(fs, key=lambda f: kbsekil[(k, f)][1]):
                v = kbsekil[(k, f)][0]
                if v not in gor: gor.add(v); out.append(f)
                if len(out) == 3: break
            return out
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
            out.append((ayni or (yalin if k[:2] not in ('V:', 'K:', 'B:') else []) or lst)[0])
            if len(out) == 3: break
        return out

    DUR, dst = duraklar(words)
    ok_data, needs, ok_st = okuma(words, liste, DUR); ok_st.update(dst)
    nz, nz_birim, nz_mo, nz_sira = namaz_metinleri(words, liste, DUR)
    kalan = [k for k in eski if k not in set(nz_sira) and not ekkalip(k)]
    for u in [k for k in kbl if k not in set(nz_sira)]:
        kalan.insert(next(i for i, k in enumerate(kalan) if u in bagli[k]), u)
    sira = ogrenme_sirasi(nz_sira, kalan, needs)
    p2 = len(sira)
    # 3. asama: dualar, kisa sureler ve Yasin; her adimda en az yeni kelimesi kalan metin, Yasin bolumleri sirayla
    mt, mt_birim = metin_verisi(words, liste, DUR, METINLER)
    ys = [i for i, (ad, _) in enumerate(METINLER) if ad.startswith('Yâsîn')]
    mt_mo, mt_sira = metin_sirasi(mt_birim, bilinen=eski, zincir=dict(zip(ys[1:], ys)))
    for k in mt_sira: sira[k] = len(sira) + 1
    if set(sira) != set(liste) or p2 != len(eski): raise SystemExit('ogrenme sirasinda eksik ya da fazla kart: %s' % (set(sira) ^ set(liste)))
    for v, us in bagli.items():   # turemis fiil kalibindan sonra ogrenilir (kisi harfi her kelimede ayri: okuma parcasi ikisini birden ister)
        if v in sira:
            for u in us:
                if u.startswith('B:') and sira[u] > sira[v]: raise SystemExit('kalip fiilden sonra geliyor: %s %d > %s %d' % (u, sira[u], v, sira[v]))
    if [k for k in kbl if k.startswith('K:') and k not in set(nz_sira)]: raise SystemExit('namaz metinlerinde gecmeyen kisi harfi')
    p1 = len(nz_sira)
    # metinler ogrenme sirasiyla: namaz metinleri, sonra METINLER (6. alan 1: Okuma sekmesinde ayri baslik)
    ok_data['namaz'] = [[nz[i][0], max(sira[k] for k in nz_birim[i]), n, nz[i][1], nz[i][2]] for i, n in nz_mo] \
                     + [[mt[i][0], max(sira[k] for k in mt_birim[i]), n, mt[i][1], mt[i][2], 1] for i, n in mt_mo]
    ilk_metin = {}
    for j, us in enumerate([nz_birim[i] for i, _ in nz_mo] + [mt_birim[i] for i, _ in mt_mo]):
        for k in us: ilk_metin.setdefault(k, j)
    haric = {(c, a) for _, ayetler in NAMAZ for c, a, _ in ayetler}
    # uzun metinler ilk 359 karta gore secilir (ayni kalsinlar diye)
    ok_data['uzun'] = uzun_metinler(words, liste, sira, uzun_esikleri(p1, p2), haric, DUR, n_liste=p2)
    def sekiller(k):
        """kelime kartindaki 'Kur'an'daki sekilleri': Turk Mushafi yaziminda, tek basina okunur gibi; yaninda okunusu"""
        out = {}
        for f in ornekler(k):
            m = fm[f].most_common(1)[0][0] if fm[f] else None
            out.setdefault(gosterim(f, m, False, True), okunus.sekil(f, m))
        return list(out), list(out.values())
    items = []
    EY = ElleYazi(words)
    lidx = {k: i for i, k in enumerate(liste)}
    SA, sa_yok = sekil_anlamlari(), []
    for k in liste:   # kartlardaki yazilis ve okunus (eklerin '-hüm / -him' gibi aciklamali okunuslari haric)
        if '/' not in A[k][1]: EY.kart[EY.metin(A[k][0])] = A[k][1]
    for i, k in enumerate(liste, 1):
        ar, tr, m, x = A[k]
        if ARAP.search(m): raise SystemExit('anlamda Arapca var, ornegi nota yazin (okunusu orada gosterilir): %s %s' % (k, m))
        ar, x = EY.metin(ar), EY.metin(x)
        rt = roots[k].most_common(1)[0][0] if roots[k] else ''
        f, fo = sekiller(k)
        fa = [SA.get((k, x)) for x in f]; sa_yok += [(k, x) for x, a in zip(f, fa) if not a]
        items.append({'id': re.sub(r'[^A-Za-z0-9]', lambda c: '_%x' % ord(c.group()), k), 'r': i, 'o': sira[k], 'ar': ar, 'tr': tr, 'm': m, 'x': x,
                      'n': 0 if ekkalip(k) else cnt[k], 'k': kategori(k), 'kok': root_ar(rt) if k[0] in 'VLX' else '', 'f': f, 'fo': fo, 'fm': fa}
                     | ({'nz': ilk_metin[k]} if sira[k] <= p1 or sira[k] > p2 else {}) | ({'nf': cntkb[k]} if ekkalip(k) else {})
                     | ({'b': lidx['B:' + k.split(':')[2]]} if k.startswith('V:') and len(rt) == 3 and 'B:' + k.split(':')[2] in lidx else {}))
    if sa_yok: raise SystemExit('anlami yazilmamis sekil (sekil_anlamlari.tsv): %s' % sa_yok)
    fazla = set(SA) - {(k, x) for k in liste for x in sekiller(k)[0]}
    if fazla: raise SystemExit('kartta olmayan sekil anlami (sekil_anlamlari.tsv): %s' % sorted(fazla))
    meta = {'kelime': len(words), 'birim': denom, 'k250': round(cum(250) * 100, 1), 'k500': round(cum(500) * 100, 1),
            'k750': round(cum(750) * 100, 1), 'kelimeKapsam250': round(kelime_kapsam * 100, 1),
            'liste': len(liste) - len(kbl) - len(kbl2), 'ekKalip': len(kbl) + len(kbl2), 'ek': len(ek),
            'ilkKart': p2, 'metinKelime': len(yeni), 'metinKart': len(liste) - p2,
            'namazKelime': sum(1 for k in nz_sira if not ekkalip(k)), 'namazKart': p1, 'kListe': round(sum(cnt[k] for k in liste) / denom * 100, 1),
            'kelimeKapsamListe': round(kelime_kapsam_l * 100, 1), 'tamamlama': dict(st)}
    page = os.path.join(HERE, '..', 'index.html')
    tipo = ipucu_okunuslari(EY, open(page, encoding='utf-8').read()) if os.path.exists(page) else {}
    data = {'meta': meta, 'kelimeler': items, 'notOkunus': EY.okunus, 'tipOkunus': tipo}
    ok_data['meta'] = okuma_ozet(ok_data, items, denom)
    ok_data['kelimeOkunus'] = KELIME_OK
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
    print('elle yazilan Arapca:', dict(EY.st), len(EY.okunus), 'parca okunusu')
    print('ipucu okunuslari:', len(tipo), 'ipucu,', sum(1 for v in tipo.values() for x in v if x), 'parca')
    print('kelime okunuslari:', len(KELIME_OK), '(bos:', sum(1 for v in KELIME_OK.values() if not v), ')')
    print('namaz metinleri:', [(L[0], L[1], L[2]) for L in ok_data['namaz']])
    print('ilk 12 (ogrenme):', [(it['o'], it['ar'], it['m'], it['n']) for it in sorted(items, key=lambda it: it['o'])[:12]])

if __name__ == '__main__':
    main()
