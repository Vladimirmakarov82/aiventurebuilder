# Применяет RU-правки терминологии (tr.json: fix) и общие чистки к журналу и данным.
# Идемпотентно: повторный запуск ничего не ломает.
import re, json, glob, sys
ROOT = __import__('os').path.abspath(__import__('os').path.join(__import__('os').path.dirname(__file__), '..', '..', '..')) + '/'
D = ROOT + '_src/journal/i18n/'
T = json.load(open(D + 'tr.json'))
F = {k: v['fix'] for k, v in T.items() if v.get('fix') and v['fix'] != k}

def cap(s): return s[:1].upper() + s[1:]
CLEAN = [
    # служебная подводка в тексте
    (re.compile(r'Деталь для ужина:[  ]+(\S)'), lambda m: m.group(1).upper()),
    # аукционная терминология
    (re.compile(r'при оценке([  ]+[£$€])'), lambda m: 'при эстимейте' + m.group(1)),
    (re.compile(r'с оценкой([  ]+[£$€])'), lambda m: 'с эстимейтом' + m.group(1)),
    (re.compile(r'(вдвое|втрое|вчетверо) выше оцен(?:ки|ок)'), lambda m: m.group(1) + ' выше эстимейта'),
    (re.compile(r"Sotheby's оценивал пару 89 из 89 в"), lambda m: "эстимейт Sotheby's на пару 89 из 89 составлял"),
    (re.compile(r'в оценке PSA 10'), lambda m: 'в грейде PSA 10'),
    (re.compile(r'единственный с оценкой 10'), lambda m: 'единственный с грейдом PSA 10'),
    (re.compile(r'с комиссией покупателя'), lambda m: "с buyer's premium"),
    (re.compile(r'совершить в Франции'), lambda m: 'совершить во Франции'),
    (re.compile(r'([Сс])емейн(?:ый|ого|ому|ым|ом|ые|ых|ыми) офис(?:а|у|ом|е|ы|ов|ам|ами|ах)?(?![А-Яа-яЁё])'), lambda m: ('Family office' if m.group(1)=='С' else 'family office')),
]
def clean(s):
    for rx, fn in CLEAN: s = rx.sub(fn, s)
    return s

def pat(k):
    p = ''
    for ch in k:
        if ch in '  ': p += '[  ]'
        elif ch == '&': p += '(?:&amp;|&)'
        elif ch == "'": p += "(?:\\\\'|&#x27;|&#39;|')"
        elif ch == '"': p += '(?:\\\\"|&quot;|")'
        else: p += re.escape(ch)
    if len(k) < 12: return re.compile('(?<=[>"\'])' + p + '(?=[<"\'])')
    return re.compile('(?<![А-Яа-яЁё])' + p + '(?![А-Яа-яЁё])')
PATS = [(pat(k), F[k]) for k in sorted(F, key=len, reverse=True)]

def fix(s):
    for rx, v in PATS:
        s = rx.sub(lambda m: v.replace("'", "\\'") if "\\'" in m.group(0) else v, s)
    return clean(s)

if __name__ == '__main__':
    files = [f for f in glob.glob(ROOT + 'journal/**/*.html', recursive=True) if '/admin/' not in f]
    files += [ROOT + 'journal/plink.js', ROOT + 'api/_data/content.json', ROOT + 'i/items.json',
              ROOT + '_src/journal/items.json', ROOT + 'api/crm.mjs', ROOT + 'crm/crm.js']
    n = 0
    for f in files:
        s = open(f).read(); o = fix(s)
        if o != s:
            open(f, 'w').write(o); n += 1
    print('changed files', n)
