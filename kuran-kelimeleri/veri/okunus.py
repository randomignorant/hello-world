# -*- coding: utf-8 -*-
"""Mushaf yazimli (Tanzil) Arapca metinden Turkce okunus: Diyanet'in okunus yazimina yakin, sade bir yazim.

Kurallar (ozet):
- Sessizler: ث s, ذ z, ظ z, ض d, ص s, ط t, ح/خ/ه h, غ ğ, ق k, ج c, ش ş, و v, ي y. ع ve hemze kelime basinda yazilmaz,
  icerde ’ ile gosterilir (hemze iki sesli arasinda yazilmaz: câe, şânieke).
- Kisa sesliler: üstün a/e, esre i/ı, ötre u/ü; uzunlar â î û. Kalin harflerde (خ ص ض ط ظ غ ق) a ı u; ح ع ر ile a, i, u.
  İnce harfteki üstün, ardından gelen hece kalin harfle kapaniyorsa (nasr, mağdûb) ya da kalin harfle basliyorsa (halaka, müstakîm) a olur;
  ama ق خ غ ile baslayan heceden once kelimenin ilk harfi ve şeddeli harf e kalir (vekab, dehale; müttekîn, ittehaze);
  on ekler (ve, fe, le …), muzari on harfi (yekûmu) ve kelime basindaki hemze (ekîmû) yalniz kapanan kalin hecede a alir;
  ince harfle kapanan heceden sonraki kalin hece basi sayilmaz (şeytân, fevka), ر ile kapananda sayilir (ard).
- Şedde harfi iki kez yazar; kelime basindaki şedde (idgam isareti) yazilmaz.
- “el-” takisi: el-hamdü, şemsî harfte er-rahmân. Ortada onceki kelimeye bitisir: rabbil-âlemîn, birabbin-nâs; Allah: bismillâhi, hüvallâhü.
  Vasl elifli kelime basta i/u ile okunur (ihdinâ, ud’û), ortada bitisir (venhar, vestağfir); onceki uzun sesli kisalir (fil-ukad).
- Durakta (vakf): son kisa sesli ve tenvin dusar, üstün tenvini â olur, ة h olur (haseneh), zamirdeki uzatma düşer (vestağfirh).

Disari verilen: okunuslar(kelimeler) -> her kelime icin (bagli, durak) cifti. Kelime: (yazilis, morfoloji ya da None).
Vasl ile baslayan kelimenin okunusu '~' + baslangic seslisi ile baslar: basta '~' atilir (el-hamdü), ortada '~' ve sesli atilip
onceki kelimeye bosluksuz eklenir (rabbi + l-âlemîn). 've' ve 'yâ' on ekleri ayri yazilir (ve iyyâke, yâ eyyühâ).
"""
import re, unicodedata

F, D, K = 'َ', 'ُ', 'ِ'
FT, DT, KT = 'ً', 'ٌ', 'ٍ'
SUK, SH = 'ْ', 'ّ'
DAG, MAD, HUST = 'ٰ', 'ٓ', 'ٔ'
SIL, PAL = '۟', '۠'          # okunmayan harf; yalniz durakta okunan elif (أَنَا۠)
SWAW, SYEH = 'ۥ', 'ۦ'        # zamirdeki uzatma (sıla): لَهُۥ، بِهِۦ
TAT = 'ـ'
YOKSAY = set('ۭۣ۪ۢۜۨ۫۬ۖۗۘۙۚۛ۞۩ۡ')
HEMZE = set('ءأإؤئ')
LAT = {'ب': 'b', 'ت': 't', 'ث': 's', 'ج': 'c', 'ح': 'h', 'خ': 'h', 'د': 'd', 'ذ': 'z', 'ر': 'r', 'ز': 'z', 'س': 's', 'ش': 'ş',
       'ص': 's', 'ض': 'd', 'ط': 't', 'ظ': 'z', 'غ': 'ğ', 'ف': 'f', 'ق': 'k', 'ك': 'k', 'ل': 'l', 'م': 'm', 'ن': 'n', 'ه': 'h',
       'و': 'v', 'ي': 'y', 'ى': 'y', 'ة': 't', 'ء': '’', 'ع': '’'}
KALIN = set('خصضطظغق')
GUNES = set('تثدذرزسشصضطظلن')
HARF_ADI = {'ا': 'elif', 'ل': 'lâm', 'م': 'mîm', 'ر': 'râ', 'ك': 'kâf', 'ه': 'hâ', 'ي': 'yâ', 'ع': 'ayn', 'ص': 'sâd', 'ط': 'tâ',
            'س': 'sîn', 'ح': 'hâ', 'ق': 'kâf', 'ن': 'nûn'}
REL = re.compile(r'^\{l~a')   # الَّذِي، الَّذِينَ، الَّتِي، اللَّاتِي …


ULA = re.compile('([أا]\u064f)و(?=ل[\u064b-\u0670\u0653\u0654]*[ئوي])')   # elle yazilan أُولٰئِكَ، أُولُو، أُولِي: و okunmaz (ülâike)
ENE = re.compile('^((?:[وف]\u064e)?أَنَا)$')                                  # elle yazilan أَنَا: ortada ene, durakta enâ


def birimler(t):
    """harf + isaretleri"""
    t = ENE.sub('\\1' + PAL, ULA.sub('\\1و' + SIL, t))
    out = []
    for ch in t.replace('آ', 'ءَا'):
        if ch in YOKSAY: continue
        if out and (unicodedata.combining(ch) or ch in (SWAW, SYEH)): out[-1][1].add(ch)
        else: out.append([ch, set()])
    return out


def harake(ms):
    for x, v in ((F, 'a'), (D, 'u'), (K, 'i'), (FT, 'an'), (DT, 'un'), (KT, 'in')):
        if x in ms: return v
    return ''


def sesler(U):
    """harf birimlerinden ses ogeleri: {'h': harf, 'v': a i u A I U an un in '' , 'cift', 'isaretsiz', 'sila', 'pal'}"""
    S = []
    for h, ms in U:
        if SIL in ms: continue
        if h in HEMZE: h = 'ء'
        if h == TAT:
            if HUST in ms: h = 'ء'
            else:
                if DAG in ms and S: S[-1]['v'] = 'A'
                continue
        v, sh, dag = harake(ms), SH in ms, DAG in ms
        if h == 'ا' and v: h = 'ء'                # harekeli elif (elle yazilan اِسْم): hemze gibi
        on = S[-1] if S else None
        if h == 'ا' and not v and not sh:
            if on is None: S.append({'h': 'ا', 'v': '', 'vasl': True}); continue          # kelime basinda vasl elifi
            if on['v'] == 'a':
                if PAL in ms: on['pal'] = True                                         # أَنَا۠: ortada ene, durakta enâ
                else: on['v'] = 'A'
            elif on['v'] == '' and on['h'] == 'ء' and on is S[0]: on['v'] = 'A'        # nadir: ءا
            continue                                                                    # tenvin elifi, cogul elifi: okunmaz
        if h == 'ى' and not v and not sh and SUK not in ms:
            if on is not None:
                if on['v'] == 'a' or (dag and on['v'] == ''): on['v'] = 'A'
                elif on['v'] == 'i': on['v'] = 'I'
            continue
        if h in 'وي' and not v and not sh:
            if dag and h == 'و':                  # الصَّلَوٰة: vav okunmaz, onceki uzun a
                if on is not None: on['v'] = 'A'
                continue
            if on is not None and SUK not in ms and ((h == 'و' and on['v'] == 'u') or (h == 'ي' and on['v'] == 'i')):
                on['v'] = on['v'].upper(); continue
        it = {'h': h, 'v': v, 'cift': sh, 'isaretsiz': not (ms - {MAD, HUST})}
        if dag: it['v'] = 'A'
        if SWAW in ms and it['v'] in ('u', ''): it['v'] = 'U'; it['sila'] = True
        if SYEH in ms and it['v'] in ('i', ''): it['v'] = 'I'; it['sila'] = True
        S.append(it)
    return S


def renk(it, kume, onek=False, capraz=False, onceki=''):
    """kisa seslinin Turkce yazimi. kume: ardindaki sessizler (sesli tasiyan ilk sessize kadar, o dahil): [(harf, sesli var mi[, sedde])]
    Üstün: hece kalin harfle (ya da cezimli ح ع ile) kapaniyorsa a (nasr, mağdûb), sonraki hece kalin harfle basliyorsa a (müstakîm,
    fil-ardı); ق خ غ ile baslayan heceden once kelimenin ilk harfi ve şeddeli harf e kalir (vekab, dehale; müttekîn, ittehaze),
    ص ض ط ظ önünde a olur (basîr, nasara, yeterabbasûne); kelime sinirinda sonraki kelimenin hece basi sayilmaz (yevmel-kıyâmeh). Üstünlü ر a okunur (tera, vemraetühû),
    esreden sonra e (fil-âhireti). onceki: kelimede bir onceki seslinin (i, I …) ilk harfi."""
    h, v = it['h'], it['v'][:1].lower() if it['v'] else ''
    if v == 'a':
        if h in KALIN or h in 'حع': return 'a'
        if h == 'ر': return 'e' if onceki in ('i', 'I') else 'a'
        for j, e in enumerate(kume):
            x, sesli, cift = e[0], e[1], len(e) > 2 and e[2]
            if sesli and not cift and capraz: break
            if x in KALIN:
                if not sesli or cift: return 'a'                                  # hece kalin harfle kapanir: nasr, mağdûb
                if j == 0 and onek in (False, 'bas') and (x in 'صضطظ' or (not onek and not it.get('cift'))):
                    return 'a'    # acik hece, kalin hece basi: halaka, müstakîm; basîr, nasara (ق خ غ önünde kelime basinda
                                  # ve şeddede e: vekab, dehale, müttekîn, ittehaze)
                if j > 0 and kume[j - 1][0] == 'ر' and onek != 'impf': return 'a'   # ر ile kapanan hece: ard (ama yerdâ)
                break                                                             # şeytân, fevka, ebsâr; yekûlü, ekîmû
            if x in 'حع' and j == 0 and (not sesli or cift): return 'a'          # na’büdü, da’a (ama feth)
        return 'e'
    if v == 'i': return 'ı' if h in 'صضطظق' else 'i'
    if v == 'u':
        if h in KALIN or h in 'حعر': return 'u'
        return 'u' if not capraz and any(e[0] in KALIN or e[0] in 'حع' for e in kume) else 'ü'
    return ''


def kume_al(S, i):
    out = []
    for x in S[i + 1:]:
        if x['h'] == 'ا': continue
        out.append((x['h'], bool(x['v']), bool(x['cift'])))
        if x['v'] or x['cift']: break
    return out


class Kelime:
    """bir kelimenin okunus parcalari"""
    def __init__(self, t, m):
        self.t, self.m = t, m
        self.on = []          # [(latin, ayri mi)]
        self.bas = ''         # '' ya da vasl baslangic seslisi: 'e' (takı), 'a' (Allah), 'i'/'u' (vasl elifi)
        self.taki = ''        # 'l-' / 'r-' …
        self.S = []           # govde ses ogeleri
        self.tur = ''         # 'allah', 'ellezi', 'taki', 'vasl', 'inl'
        self.ilk_govde_impf = False
        self.parcacik = False  # لَا / مَا: vasl oncesi kisalan â 'e' kalir
        self.coz()

    def coz(self):
        U = birimler(self.t)
        pre, lem, pos, kok, feats = [], None, None, None, []
        if self.m:
            for tk in self.m.split():
                if tk.startswith('POS:'):
                    if pos is None: pos = tk[4:]
                    else: break
                elif pos is None and tk.endswith('+'): pre.append(tk)
                elif tk.startswith('LEM:') and lem is None: lem = tk[4:]
                elif tk.startswith('ROOT:') and kok is None: kok = tk[5:]
                elif pos is not None: feats.append(tk)
        if pos == 'INL':
            self.tur = 'inl'; self.inl = ' '.join(HARF_ADI.get(h, '') for h, ms in U if h in HARF_ADI); return
        if not self.m and len(U) > 3 and U[0][0] in 'وفبكل' and harake(U[0][1]) in ('a', 'i') and U[1][0] == 'ا' \
                and not harake(U[1][1]) and U[2][0] == 'ل' and not harake(U[2][1]) \
                and (SUK in U[2][1] or (not U[2][1] and SH in U[3][1])):      # morfolojisiz: وَالْأَرْضِ = وَ + الْأَرْضِ (ama وَالِدَيْنِ)
            pre = [{'و': 'wa+', 'ف': 'fa+', 'ب': 'bi+', 'ك': 'ka+', 'ل': 'l:P+'}[U[0][0]], 'Al+']
        elif not self.m and len(U) > 3 and U[0][0] == 'ل' and harake(U[0][1]) == 'i' and U[1][0] == 'ل' \
                and (SUK in U[1][1] or (not U[1][1] and SH in U[2][1])):   # لِلْمُتَّقِينَ، لِلنَّاسِ = لِ + الْ
            pre = ['l:P+', 'Al+']
        nonek = [p for p in pre if p != 'Al+' and p != '+']
        if lem == 'ya`^>ay~uhaA' and U and U[0][0] == 'ي': nonek = ['ya+'] + nonek
        j = 0
        for p in nonek:
            if j >= len(U): break
            h, ms = U[j]
            if h in HEMZE: h = 'ء'
            ayri = p in ('wa+', 'w:P+', 'ya+', 'ha+')
            S = sesler([U[j]])
            it = S[0] if S else {'h': h, 'v': harake(ms)}
            lat = '' if h == 'ء' else LAT.get(h, '')
            vv = it['v']
            lat += {'a': 'e', 'i': 'i', 'u': 'u', 'A': 'â', '': ''}.get(vv, 'e')
            self.on.append([lat, ayri])
            j += 1
        govde = U[j:]
        if self.on and govde and govde[0][0] in 'ىي' and not (govde[0][1] - {MAD}) and self.on[-1][0].endswith('i'):
            self.on[-1][0] = self.on[-1][0][:-1] + 'î'; govde = govde[1:]                # لِى = lî
        # takı / Allah / الَّذِي / vasl elifi
        sk = ''.join(h for h, _ in govde)
        if lem == '{ll~ah' or (sk.startswith('لله') and not self.m) or sk.startswith('الله'):
            self.tur = 'allah'; self.bas = 'a'
            if not self.m and sk.startswith('لله') and not self.on and harake(govde[0][1]) == 'i':
                self.on.append(['li', False])        # morfolojisiz لِلَّهِ = لِ + اللَّه -> lillâhi
            i = 0
            while i < len(govde) and govde[i][0] in 'ال': i += 1
            self.S = sesler(govde[i:])            # ه + hal sesi (+ مَّ: اللَّهُمَّ)
            return
        if govde and govde[0][0] == 'ا' and not harake(govde[0][1]) and len(govde) > 1 and govde[1][0] == 'ل' and SH in govde[1][1] \
                and (pos == 'REL' or (lem and REL.match(lem))):
            self.tur = 'ellezi'; self.bas = 'e'
            self.S = sesler(govde[1:]); self.S[0]['cift'] = True; return
        if 'Al+' in pre or (not self.m and self.takili(govde)):
            i = 0
            if govde and govde[0][0] == 'ا': i = 1
            if i < len(govde) and govde[i][0] == 'ل':
                lam = govde[i][1]; i += 1
                rest = sesler(govde[i:])
                if rest and rest[0].get('vasl'):      # بِئْسَ ٱلِٱسْمُ: lâm esreli, ardindaki elif okunmaz -> el-ismü
                    rest[0] = {'h': 'ء', 'v': harake(lam) or 'i', 'cift': False, 'isaretsiz': False, 'bas': True}
                if SH in lam and harake(lam):         # الَّيْلَ: takının lâmı kökün lâmıyla birlesik -> el-leyle
                    rest = [{'h': 'ل', 'v': harake(lam), 'cift': False, 'isaretsiz': False}] + rest
                if SUK in lam or SH in lam or not rest or not rest[0].get('cift'): self.taki = 'l-'
                else:
                    self.taki = LAT.get(rest[0]['h'], '') + '-'; rest[0]['cift'] = False   # şemsî: er-rahmân
                self.tur = 'taki'; self.bas = 'e' if not self.on else ''
                self.S = rest
                if self.S and self.S[0]['h'] in 'ءع': self.S[0]['bas'] = True    # el-âlemîn, el-ebter: kelime basi gibi
                return
        S = sesler(govde)
        if S and S[0].get('vasl'):
            S = S[1:]
            if not self.on:
                self.tur = 'vasl'
                u = False
                if pos == 'V' and len(S) > 1 and S[1]['v'] in ('u', 'U') and not (kok and kok[-1:] in 'yY'): u = True
                self.bas = 'u' if u else 'i'
        self.S = S
        if S and pos == 'V' and 'IMPF' in feats: self.ilk_govde_impf = True
        if lem in ('laA', 'maA') and len(S) == 1: self.parcacik = True

    @staticmethod
    def takili(govde):
        return len(govde) > 2 and govde[0][0] == 'ا' and govde[1][0] == 'ل' and not harake(govde[0][1]) \
            and (SUK in govde[1][1] or SH in govde[2][1])

    def ilk_kume(self):
        """vasl ile baslayan kelimenin ilk sessizleri (onceki kelimenin kisalan seslisinin rengi icin)"""
        if self.tur == 'allah': return [('ل', False), ('ل', True)]
        if self.tur == 'taki':
            if self.taki == 'l-': return [('ل', False)] + [(x['h'], bool(x['v'])) for x in self.S[:1]]
            return [(self.S[0]['h'], False), (self.S[0]['h'], True)] if self.S else []
        if self.tur == 'ellezi': return [('ل', False), ('ل', True)]
        if self.tur == 'vasl': return [(x['h'], bool(x['v'])) for x in self.S[:2]]
        return []

    def vasl_basli(self):
        return bool(self.bas) and not self.on

    def govde_yaz(self, son='', sonraki=None):
        """son: '' (bagli), 'durak', 'vasl' (ardindan vasl gelir). sonraki: vasl ile baslayan sonraki Kelime"""
        S = [dict(x) for x in self.S]
        if not S: return ''
        z = S[-1]
        ek = ''
        if son == 'durak':
            if z.get('pal'): z['v'] = 'A'
            elif z['v'] in ('a', 'i', 'u') or z.get('sila'): z['v'] = ''
            elif z['v'] == 'an': z['v'] = 'A' if z['h'] != 'ة' else ''
            elif z['v'] in ('un', 'in'): z['v'] = ''
            if z['h'] == 'ة' and not z['v']: z['h'] = 'ه'
        elif son == 'vasl':
            allah = sonraki is not None and sonraki.tur == 'allah'
            if z['v'] in ('A', 'I', 'U'):
                z['v'] = z['v'].lower(); z['kisa'] = True
            elif z['v'] in ('an', 'un', 'in'): ek = 'i'
            elif z['v'] == '': ek = 'i'
            if allah and z['v'] == 'a': z['zorla'] = 'a'
            elif allah and z['v'] == 'u': z['zorla'] = 'u'
            elif z.get('kisa') and z['v'] == 'a' and self.parcacik: z['zorla'] = 'e'
            if sonraki is not None: z['sonraki_kume'] = sonraki.ilk_kume()
        elif z['h'] == 'ة' and not z['v']: z['h'] = 'ه'      # elle yazilan harekesiz ة (اَلْمَلٰٓئِكَة): durakta oldugu gibi h
        out = []
        on_varmi = bool(self.on) and not (self.on[-1][1] and not self._govde_vasl())   # 've iyyâke': govde kelime basi
        for i, it in enumerate(S):
            h, v = it['h'], it['v']
            if h == 'ا': continue
            c = LAT.get(h, '')
            if h in 'ءع':
                ilk = (i == 0 and not on_varmi and not self.taki and self.tur not in ('allah', 'vasl')) or it.get('bas')
                if ilk: c = ''
                elif h == 'ء':
                    onceki_sesli = i > 0 and S[i - 1]['v'] not in ('',)
                    if i == 0 and on_varmi: c = '’'
                    elif onceki_sesli and v: c = ''
                    else: c = '’'
            if it['cift'] and c and not (i == 0 and not on_varmi and not self.taki and self.tur not in ('allah', 'ellezi', 'vasl')) \
                    and not (i > 0 and S[i - 1].get('isaretsiz') and S[i - 1]['h'] not in 'وي') and h not in 'ءع':
                c = c + c
            capraz = i == len(S) - 1 and 'sonraki_kume' in it
            kume = it['sonraki_kume'] if capraz else kume_al(self.S, i)
            onek = i == 0 and ('impf' if self.ilk_govde_impf else 'hemze' if h == 'ء' else 'bas')   # yekûlü; ekîmû, esâbe, ehaze; vekab
            if v in ('A', 'I', 'U'): s = {'A': 'â', 'I': 'î', 'U': 'û'}[v]
            elif v in ('an', 'un', 'in'): s = renk({'h': h, 'v': v}, []) + 'n'
            elif v: s = it.get('zorla') or renk(it, kume, onek, capraz, next((x['v'] for x in reversed(S[:i]) if x['h'] != 'ا'), ''))
            else: s = ''
            out.append(c + s)
        return ''.join(out) + ek

    def yaz(self, son='', sonraki=None):
        """'~' + bas + govde (vasl basli), ya da on ekler + govde"""
        if self.tur == 'inl': return self.inl
        if self.tur == 'allah':
            g = self.govde_yaz(son, sonraki)        # 'hü' / 'hi' / 'he' (+ mme)
            ll = 'llâ' + g
            if not self.on: return '~A' + ll      # tek basina: Allâhü (buyuk harf); bitisince: hüvallâhü
            pre = self.on_yaz(baglanan=True, allah=True)
            return pre + ll
        g = self.govde_yaz(son, sonraki)
        if self.tur == 'ellezi':
            if not self.on: return '~e' + g
            return self.on_yaz(baglanan=True) + g
        if self.tur == 'taki':
            if not self.on: return '~e' + self.taki + g
            return self.on_yaz(baglanan=True) + self.taki + g
        if self.tur == 'vasl':
            return '~' + self.bas + g
        if self.on:
            # vasl elifli govde on ekten sonra: ve + nhar = venhar; hemze/ayn ile baslayan govde: bi’iznihî
            vasl_govde = self.t and self.S is not None and self._govde_vasl()
            return self.on_yaz(baglanan=vasl_govde) + g
        return g

    def _govde_vasl(self):
        U = birimler(self.t)
        j = len(self.on)
        return j < len(U) and U[j][0] == 'ا' and not harake(U[j][1])

    def on_yaz(self, baglanan=False, allah=False):
        """on ekler: 've' ve 'yâ' ayri yazilir (ardindan vasl gelirse bitisir)"""
        out = ''
        for k, (lat, ayri) in enumerate(self.on):
            son_on = k == len(self.on) - 1
            if allah and son_on and lat.endswith('e'): lat = lat[:-1] + 'a'      # vallâhi, fallâhu
            if allah and son_on and lat.endswith('u'): lat = lat
            out += lat
            if ayri and not (son_on and baglanan): out += ' '
        return out


# Turkcede yerlesmis, kurala uymayan yazimlar (Diyanet okunusundaki gibi): Kureyş, et’amehüm, hıfzuhümâ, rızk, sâdık, resûl
DUZELT = [('kurayş', 'kureyş'), ('at’am', 'et’am'), ('hifz', 'hıfz'), ('rizk', 'rızk'), ('sâdik', 'sâdık'), ('rasûl', 'resûl')]


def duzelt(s):
    for a, b in DUZELT: s = s.replace(a, b)
    return s


def okunuslar(kelimeler, duraklar=None):
    """kelimeler: [(yazilis, morfoloji)], bir ayetin ya da parcanin ardisik kelimeleri; duraklar: kelimeden sonra durak (vakf)
    isareti var mi. doner: [(bagli, durak)]; bagli, sonraki kelime vasl ile basliyorsa ona gore biter, durak isaretinde
    durakta okunur ve virgul alir (sonraki kelime bastan okunur)."""
    K = [Kelime(t, m) for t, m in kelimeler]
    dur = list(duraklar or [False] * len(K))
    out = []
    for i, k in enumerate(K):
        nx = K[i + 1] if i + 1 < len(K) else None
        p = k.yaz('durak')
        if nx is not None and dur[i]: c = p + ','
        elif nx is not None and nx.vasl_basli(): c = k.yaz('vasl', nx)
        else: c = k.yaz('')
        if i > 0 and dur[i - 1]:
            c, p = c.lstrip('~'), p.lstrip('~')    # durak sonrasi: bastan okunur, onceki kelimeye bitismez
        out.append((duzelt(c), duzelt(p)))
    return out


def birlestir(formlar, buyuk_harf=True, durak=True):
    """[(bagli, durak)] -> tek satir okunus (ilk kelime basta, son kelime durakta), Turkce buyuk harfle baslar.
    durak=False: son kelime de harekesiyle okunur (notlardaki ornekler: bismillâhi)"""
    out = ''
    for i, (c, p) in enumerate(formlar):
        f = p if i == len(formlar) - 1 and durak else c
        if f.startswith('~'):
            if i == 0: f = f[1:]
            else: out += f[2:]; continue
        out += (' ' if out else '') + f
    return buyuk(out) if buyuk_harf else out


def buyuk(s):
    if not s: return s
    return ('İ' if s[0] == 'i' else s[0].upper()) + s[1:]


def tek(t, m=None):
    """tek basina okunan kelime (basta ve durakta)"""
    return birlestir(okunuslar([(t, m)]))


def sekil(t, m=None):
    """kelime sekli listesi icin: basta okunur, son harekesi korunur (اللَّهُ / اللَّهَ / اللَّهِ farki gorunsun)"""
    c, _ = okunuslar([(t, m)])[0]
    return c[1:] if c.startswith('~') else c
