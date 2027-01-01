"""Добавляет истории нового выпуска в живой журнал /journal/ (страницы разделов, Избранное, OJ_IDX/OJ_SEC, /journal/a/<id>/,
api/_data/content.json, i/items.json, картинки и OG-обложки) и в архив _src/journal/items.json.
Запуск: python3 add_issue.py runs/2026-12/final.json IMG_DIR [--feature id1,id2,...] [--dry]
IMG_DIR: папка с исходными фото <id>.src. Повторный запуск с теми же id ничего не дублирует.
build_journal.py больше не запускать: он перезаписывает /journal/index.html старым шаблоном (журнал переехал с /journal-c0f4ba/ на /journal/)."""
import json, re, os, sys, html, glob, urllib.parse
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT = os.path.dirname(os.path.abspath(__file__))
SITE = os.path.abspath(os.path.join(ROOT, '..', '..'))
J = os.path.join(SITE, 'journal')
args = [a for a in sys.argv[1:] if not a.startswith('--')]
FEATURE = []
for a in sys.argv[1:]:
    if a.startswith('--feature='):
        FEATURE = a.split('=', 1)[1].split(',')
DRY = '--dry' in sys.argv
stories = json.load(open(args[0]))
IMG = args[1]
TODAY = '01.01.2027'
MON = {'01': 'январь', '02': 'февраль', '03': 'март', '04': 'апрель', '05': 'май', '06': 'июнь', '07': 'июль', '08': 'август', '09': 'сентябрь', '10': 'октябрь', '11': 'ноябрь', '12': 'декабрь'}
e = lambda s: html.escape(str(s or ''), quote=True)


def my(d):
    p = (d or '').split('-')
    return (MON.get(p[1], '') + ' ' + p[0]) if len(p) >= 2 else (d or '')


def facts_html(c):
    rows = [('Повторить', c['repeat'][0].upper() + c['repeat'][1:], '')]
    rows += [(k, v, '') for k, v in c['facts']]
    ok = c.get('live') == 'active'
    s = ('Актуально на ' if ok else 'Нужна перепроверка, проверено ') + TODAY + ('. Последнее упоминание: ' + my(c['last_seen']) if c.get('last_seen') else '')
    rows.append(('Актуальность', s, 'ok' if ok else 'q'))
    out = ''.join('<div><dt>%s</dt><dd class="%s">%s</dd></div>' % (e(k), cl, e(v)) for k, v, cl in rows)
    src = '<a href="%s" target="_blank" rel="noopener">%s, %s →</a>' % (e(c['source_url']), e(c['publication']), e(my(c['pub_date'])))
    out += '<div><dt>Источник</dt><dd class="">%s</dd></div>' % src
    return '<dl class="facts">' + out + '</dl>'


# образцы разметки берем у существующей истории, чтобы не расходиться с живым шаблоном
REF = 'adachi-ukiyoe'
art_page = open(os.path.join(J, 'art', 'index.html')).read()
ref_card = re.search(r'<a class="sp" data-t="art" href="#%s">.*?</a>' % REF, art_page, re.S).group(0)
ref_tpl = re.search(r'<template id="t-%s">.*?</template>' % REF, art_page, re.S).group(0)
ref_a = open(os.path.join(J, 'a', REF, 'index.html')).read()
# блоки seo_build.py (полный текст, JSON-LD) несут текст образца: убираем, seo_build.py соберет их заново
ref_a = re.sub(r'<!--seo:(story|head)-->.*?<!--/seo:\1-->', '', ref_a, flags=re.S)
content = json.load(open(os.path.join(SITE, 'api', '_data', 'content.json')))
R = content['articles'][REF]
R_title, R_hook, R_geo, R_text = R['title'], R['hook'], R['geo'], R['text']
R_credit = re.search(r'<figcaption>(.*?)</figcaption>', ref_tpl).group(1)
R_facts_tpl = re.search(r'<dl class="facts"><dl class="facts">.*?</dl></dl>', ref_tpl, re.S).group(0)
R_tg = re.search(r'class="cta" href="([^"]+)"', ref_tpl).group(1)


def tg(title):
    return 'https://t.me/vladimir82makarov?text=' + urllib.parse.quote('Хочу такую историю из журнала Orbiq: ' + title)


def card(c, first=False):
    s = ref_card.replace('data-t="art"', 'data-t="%s"' % c['sec']).replace('#' + REF, '#' + c['id'])
    s = s.replace('/img/journal/%s.webp' % REF, '/img/journal/%s.webp' % c['id'])
    s = s.replace('alt="%s"' % e(R_title), 'alt="%s"' % e(c['title'])).replace('<span class="sh2">%s</span>' % e(R_title), '<span class="sh2">%s</span>' % e(c['title']))
    s = s.replace('<span class="kick">%s</span>' % e(R_geo), '<span class="kick">%s</span>' % e(c['geo'])).replace('<span class="sd">%s</span>' % e(R_hook), '<span class="sd">%s</span>' % e(c['hook']))
    if first:
        s = s.replace(' loading="lazy"', '')
    assert REF not in s and R_title not in s, c['id']
    return s


def tpl(c):
    s = ref_tpl.replace('t-' + REF, 't-' + c['id']).replace('/img/journal/%s.webp' % REF, '/img/journal/%s.webp' % c['id']).replace('/og/a/%s.jpg' % REF, '/og/a/%s.jpg' % c['id'])
    s = s.replace('alt="%s"' % e(R_title), 'alt="%s"' % e(c['title'])).replace('<h2>%s</h2>' % e(R_title), '<h2>%s</h2>' % e(c['title']))
    s = s.replace('<figcaption>%s</figcaption>' % R_credit, '<figcaption>%s</figcaption>' % e(c['img_credit']))
    s = s.replace('<span class="kick">%s</span>' % e(R_geo), '<span class="kick">%s</span>' % e(c['geo'])).replace('<p class="dek">%s</p>' % e(R_hook), '<p class="dek">%s</p>' % e(c['hook']))
    s = s.replace('<p class="txt">%s</p>' % e(R_text), '<p class="txt">%s</p>' % e(c['text']))
    s = s.replace(R_facts_tpl, '<dl class="facts">' + facts_html(c) + '</dl>').replace(R_tg, e(tg(c['title'])))
    assert REF not in s and R_title not in s and 'Адачи' not in s, c['id']
    return s


def a_page(c, secname):
    s = ref_a.replace(REF, c['id']).replace('/journal/art/#' + c['id'], '/journal/%s/#%s' % (c['sec'], c['id']))
    s = s.replace(e(R_title), e(c['title'])).replace(e(R_hook), e(c['hook'])).replace(e(R_geo), e(c['geo']))
    assert 'Адачи' not in s and ('Токио' not in s or 'Токио' in c['geo'] + c['title'] + c['hook']), c['id']
    return s


# ---------- картинки ----------
# в шрифтах сайта (woff2) только кириллица: для обложек нужен полный набор знаков, без засечек
FONT = '/usr/share/fonts/opentype/inter/InterDisplay-SemiBold.otf'
FONT_B = '/usr/share/fonts/opentype/inter/InterDisplay-Bold.otf'
MONO = '/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf'


def font(path, size, wght=None):
    f = ImageFont.truetype(path, size)
    if wght:
        try:
            f.set_variation_by_axes([wght if a.get('name', b'') in (b'Weight', 'Weight') else a['default'] for a in f.get_variation_axes()])
        except Exception:
            pass
    return f


def cover(im, w, h):
    r = max(w / im.width, h / im.height)
    im = im.resize((round(im.width * r), round(im.height * r)), Image.LANCZOS)
    x, y = (im.width - w) // 2, (im.height - h) // 2
    return im.crop((x, y, x + w, y + h))


def images(c):
    src = Image.open(os.path.join(IMG, c['id'] + '.src')).convert('RGB')
    big = src.copy()
    if big.width > 1400:
        big = big.resize((1400, round(big.height * 1400 / big.width)), Image.LANCZOS)
    big.save(os.path.join(SITE, 'img', 'journal', c['id'] + '.webp'), 'WEBP', quality=78, method=6)
    cover(src, 320, 320).save(os.path.join(SITE, 'img', 'journal', 't', c['id'] + '.webp'), 'WEBP', quality=75, method=6)
    og = cover(src, 1200, 630)
    shade = Image.new('L', (1, 630))
    for y in range(630):
        shade.putpixel((0, y), int(150 * max(0, (y - 230) / 400) + 70 * max(0, (120 - y) / 120)))
    og = Image.composite(Image.new('RGB', og.size, (0, 0, 0)), og, shade.resize(og.size))
    d = ImageDraw.Draw(og)
    d.text((56, 52), 'ORBIQ', font=font(FONT_B, 30), fill='white')
    t = c['title']
    size = 64
    while True:
        f = font(FONT, size)
        words, lines, cur = t.split(), [], ''
        for w in words:
            nxt = (cur + ' ' + w).strip()
            if d.textlength(nxt, font=f) > 1088 and cur:
                lines.append(cur); cur = w
            else:
                cur = nxt
        lines.append(cur)
        if len(lines) <= 2 or size <= 44:
            break
        size -= 4
    y = 630 - 60 - len(lines) * int(size * 1.08)
    d.text((56, y - 46), c['geo'].split(';')[0].upper(), font=font(MONO, 20), fill=(255, 255, 255))
    for ln in lines:
        d.text((56, y), ln, font=f, fill='white'); y += int(size * 1.08)
    og.save(os.path.join(SITE, 'og', 'a', c['id'] + '.jpg'), 'JPEG', quality=82, optimize=True, progressive=True)


# ---------- сборка ----------
sec_pages = {}
pages = [p for p in glob.glob(os.path.join(J, '**', '*.html'), recursive=True) if 'window.OJ_SEC=' in open(p).read()]
first = open(pages[0]).read()
m = re.search(r'window\.OJ_SEC=(\[.*?\]);window\.OJ_HERE=', first)
SECS = json.loads(m.group(1))
SECNAME = {s['id']: s['name'] for s in SECS}
known = set(content['articles'])
new = [c for c in stories if c['id'] not in known]
print('new stories:', len(new), 'skip existing:', len(stories) - len(new))
if '--og-only' in sys.argv:
    for c in stories:
        images(c)
    sys.exit(0)
if DRY or not new:
    sys.exit(0)

for c in new:
    assert c['sec'] in SECNAME, c['sec']
    images(c)
    content['articles'][c['id']] = {'title': c['title'], 'hook': c['hook'], 'text': c['text'], 'facts': facts_html(c), 'img': '/img/journal/%s.webp' % c['id'],
                                    'geo': c['geo'], 'dir': c['sec'], 'status': 'published', 'fact': c.get('fact', ''), 'issue': c.get('issue', '')}
    os.makedirs(os.path.join(J, 'a', c['id']), exist_ok=True)
    open(os.path.join(J, 'a', c['id'], 'index.html'), 'w').write(a_page(c, SECNAME[c['sec']]))
json.dump(content, open(os.path.join(SITE, 'api', '_data', 'content.json'), 'w'), ensure_ascii=False)

idx_new = {c['id']: {'title': c['title'], 'href': '/journal/%s/#%s' % (c['sec'], c['id']), 'geo': c['geo'], 'hook': c['hook'], 'th': '/img/journal/t/%s.webp' % c['id'], 'sec': c['sec'], 'img': '/img/journal/%s.webp' % c['id']} for c in new}

# i/items.json: свежие разовые предложения (data-until) остаются первыми, новый выпуск сразу за ними
it = json.load(open(os.path.join(SITE, 'i', 'items.json')))
lead = [k for k in it if (k in content['articles'] and content['articles'][k].get('until'))]
out = {k: it[k] for k in lead}
for c in new:
    out[c['id']] = dict(idx_new[c['id']], dn=SECNAME[c['sec']])
for k, v in it.items():
    if k not in out:
        out[k] = v
json.dump(out, open(os.path.join(SITE, 'i', 'items.json'), 'w'), ensure_ascii=False)

for p in pages:
    s = open(p).read()
    m = re.search(r'window\.OJ_SEC=(\[.*?\]);window\.OJ_HERE=("[^"]*");window\.OJ_IDX=(\{.*?\});', s)
    secs, idx = json.loads(m.group(1)), json.loads(m.group(3))
    for c in new:
        for sc in secs:
            if sc['id'] == c['sec'] and c['id'] not in sc['items']:
                sc['items'].append(c['id'])
        idx[c['id']] = idx_new[c['id']]
    s = s[:m.start()] + 'window.OJ_SEC=%s;window.OJ_HERE=%s;window.OJ_IDX=%s;' % (json.dumps(secs, ensure_ascii=False), m.group(2), json.dumps(idx, ensure_ascii=False)) + s[m.end():]
    here = json.loads(m.group(2))
    rel = os.path.relpath(p, J)
    mine = [c for c in new if c['sec'] == here and rel == os.path.join(here, 'index.html')]
    if rel == 'index.html':
        mine = [c for c in new if c['id'] in FEATURE]
        mine.sort(key=lambda c: FEATURE.index(c['id']))
    if mine:
        # карточки: в разделе — первыми; в Избранном — сразу после карточек со сроком (data-until)
        feed_start = s.index('<main id="feed">') + len('<main id="feed">')
        pos = feed_start
        if rel == 'index.html':
            for mm in re.finditer(r'<a class="sp"[^>]*data-until="[^"]*"[^>]*>.*?</a>\n?', s[feed_start:], re.S):
                if mm.start() == pos - feed_start:
                    pos = feed_start + mm.end()
        cards = ''.join(card(c, first=(pos == feed_start and k == 0)) + '\n' for k, c in enumerate(mine))
        if pos == feed_start:
            s = s.replace(' href="#', ' href="#', 1)
            nxt = s[pos:]
            nxt = nxt.replace('" alt=', '" alt=', 1)
            # прежняя первая карточка теперь не первая: ленивая загрузка
            mm = re.match(r'(<a class="sp"[^>]*><img [^>]*?)(>)', nxt)
            if mm and 'loading=' not in mm.group(1):
                nxt = mm.group(1) + ' loading="lazy"' + nxt[mm.end(1):]
            s = s[:pos] + cards + nxt
        else:
            s = s[:pos] + cards + s[pos:]
        ov = s.index('<div class="ov" id="ov"')
        ov_end = s.index('</div></div>', ov) + len('</div></div>')
        s = s[:ov_end] + '\n' + '\n'.join(tpl(c) for c in mine) + s[ov_end:]
    open(p, 'w').write(s)
    print('updated', rel, len(mine))

# архив выпусков
arch = json.load(open(os.path.join(ROOT, 'items.json')))
ids = {i['id'] for i in arch}
for c in new:
    if c['id'] not in ids:
        x = dict(c); x['status'] = 'published'; x['img'] = '/img/journal/%s.webp' % c['id']; x['cat'] = SECNAME[c['sec']]
        arch.append(x)
json.dump(arch, open(os.path.join(ROOT, 'items.json'), 'w'), ensure_ascii=False, indent=1)
print('done')
