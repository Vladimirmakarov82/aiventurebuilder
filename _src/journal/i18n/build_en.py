# Собирает английскую версию журнала: /journal/** -> /en/journal/**
# Ключи словаря — исходные русские сегменты (до RU-правок). Запускать до apply_ru.py
# или с флагом --ru-fixed (тогда ключи берутся с учетом fix).
import re, json, glob, html, os, sys
ROOT = __import__('os').path.abspath(__import__('os').path.join(__import__('os').path.dirname(__file__), '..', '..', '..')) + '/'
D = ROOT + '_src/journal/i18n/'
CY = re.compile('[А-Яа-яЁё]')
T = json.load(open(D + 'tr.json'))
EX = {}
for k, v in T.items():
    EX[k] = v['en']
    if v.get('fix'): EX[v['fix']] = v['en']
for f in ('ui_en.json', 'frag_en.json', 'extra_en.json'):
    for k, v in json.load(open(D + f)).items(): EX.setdefault(k, v)
sys.path.insert(0, D)
import apply_ru
for k, v in list(EX.items()):
    if CY.search(k):
        c = apply_ru.fix(k)
        if c != k: EX.setdefault(c, v)
EXS = {k.strip(): v for k, v in EX.items()}
UI = {}
for f in ('ui_en.json', 'frag_en.json', 'extra_en.json'):
    UI.update({k.strip(): v for k, v in json.load(open(D + f)).items()})

def norm(s): return s.replace(' ', ' ').strip()
EXN = {norm(k): v for k, v in EX.items()}

def look(s):
    c = s.strip()
    if c in EXS: return EXS[c]
    n = norm(c)
    return EXN.get(n)

# фрагменты: все ключи, длинные первыми, с границами слова
keys = sorted({k.strip() for k in EX if CY.search(k) and len(k.strip()) > 1}, key=len, reverse=True)
FR = re.compile('(?<![А-Яа-яЁё])(' + '|'.join(re.escape(k) for k in keys) + ')(?![А-Яа-яЁё])')
def frag(s, js=False):
    def r(m):
        v = EXS[m.group(1)]
        return v.replace("'", '’').replace('"', '”') if js else v
    return FR.sub(r, s)

def jsv(v): return v.replace('\\', '').replace("'", '’').replace('"', '”').replace('`', '’')

LIT = re.compile(r"'((?:[^'\\\n]|\\.)*)'|\"((?:[^\"\\\n]|\\.)*)\"|`((?:[^`\\]|\\.)*)`")
def jsdec(s): return s.replace('\\u00a0', ' ').replace("\\'", "'").replace('\\"', '"').replace('\\n', '\n')

def tr_script(b):
    def r(m):
        q = "'" if m.group(1) is not None else ('"' if m.group(2) is not None else '`')
        raw = m.group(1) if q == "'" else (m.group(2) if q == '"' else m.group(3))
        if not CY.search(raw): return m.group(0)
        d = jsdec(raw)
        v = UI.get(d.strip())
        if v is None: v = look(d)
        if v is not None:
            lead = d[:len(d) - len(d.lstrip())]; tail = d[len(d.rstrip()):]
            return q + lead + jsv(v) + tail + q
        return q + frag(raw, js=True) + q
    return LIT.sub(r, b)

ATTR = re.compile(r'(\s[\w:-]+=)"([^"]*)"')
def tr_tag(t):
    def r(m):
        val = m.group(2)
        if not CY.search(val): return m.group(0)
        u = html.unescape(val)
        v = look(u)
        if v is None: v = frag(u)
        return m.group(1) + '"' + html.escape(v, quote=True) + '"'
    return ATTR.sub(r, t)

TOK = re.compile(r'(<script\b[^>]*>.*?</script>|<style\b[^>]*>.*?</style>|<!--.*?-->|<[^>]+>|[^<]+)', re.S)
def tr_html(s):
    out = []
    for t in TOK.findall(s):
        if t.startswith('<script'):
            i = t.index('>') + 1
            out.append(tr_tag(t[:i]) + tr_script(t[i:-9]) + '</script>')
        elif t.startswith('<style') or t.startswith('<!--'):
            out.append(t)
        elif t.startswith('<'):
            out.append(tr_tag(t))
        elif CY.search(t):
            u = html.unescape(t)
            v = look(u)
            if v is None: v = frag(u)
            else: v = u[:len(u) - len(u.lstrip())] + v + u[len(u.rstrip()):]
            out.append(html.escape(v, quote=False))
        else:
            out.append(t)
    return ''.join(out)

def links(s):
    s = re.sub(r'(?<![\w/.-])/journal/', '/en/journal/', s)
    s = s.replace('orbiqgroup.com/journal/', 'orbiqgroup.com/en/journal/')
    s = re.sub(r'(?<![\w/.-])/ru/', '/', s)
    s = s.replace('<html lang="ru"', '<html lang="en"').replace("'ru-RU'", "'en-GB'").replace('"ru-RU"', '"en-GB"')
    s = re.sub(r'/img/journal/(deal-(?:usdt-recovery|btc-unwind|preipo-discord|defi-credit|developer-discount)(?:-bg)?\.webp)(?:\?v=\d+)?', r'/img/journal/en/\1?v=1', s)
    return s

SKIP = ('/admin/', '/journal/c/', 'editorial-report', '/journal/journal/')
files = [f for f in glob.glob(ROOT + 'journal/**/*.html', recursive=True) if not any(x in f for x in SKIP)]
left = {}
def url_of(rel):
    return '/' + rel[:-len('index.html')] if rel.endswith('index.html') else '/' + rel

def add_switch(s, href, label):
    i = s.find('<div class="mast"')
    j = s.find('<a class="acct"', i) if i >= 0 else -1
    if j < 0 or 'class="acct lng"' in s: return s
    return s[:j] + '<a class="acct lng" hreflang="%s" href="%s">%s</a>' % (label.lower(), href, label) + s[j:]

for f in files:
    rel = f[len(ROOT):]
    s = open(f).read()
    r = add_switch(s, '/en' + url_of(rel), 'EN')
    if r != s:
        open(f, 'w').write(r); s = r
    o = links(tr_html(s))
    o = re.sub(r'(id="acct" href="[^"]*">)Eligibility<', r'\1Sign in<', o)
    o = re.sub(r'<a class="acct lng" hreflang="en" href="/en(/journal/[^"]*)">EN</a>', r'<a class="acct lng" hreflang="ru" href="\1">RU</a>', o)
    dst = ROOT + 'en/' + rel
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    open(dst, 'w').write(o)
    for m in re.finditer(r'[^<>"\'`]*[А-Яа-яЁё][^<>"\'`]*', o):
        k = m.group(0).strip()[:120]
        left[k] = left.get(k, 0) + 1
# plink.js
p = open(ROOT + 'journal/plink.js').read()
po = links(tr_script(p))
open(ROOT + 'en/journal/plink.js', 'w').write(po)
for m in re.finditer(r'[^<>"\'`]*[А-Яа-яЁё][^<>"\'`]*', po):
    k = m.group(0).strip()[:120]; left[k] = left.get(k, 0) + 1
json.dump(left, open('/tmp/en_left.json', 'w'), ensure_ascii=False, indent=0)
print('files', len(files), 'left unique', len(left), 'left total', sum(left.values()))
for k, v in sorted(left.items(), key=lambda x: -x[1])[:60]: print(v, repr(k))
