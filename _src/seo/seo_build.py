#!/usr/bin/env python3
"""SEO-слой журнала Orbiq. Запускать из корня репо после любой публикации: python3 _src/seo/seo_build.py

Что делает (идемпотентно, блоки помечены маркерами seo:*):
- /journal/a/<id>/ и /en/journal/a/<id>/: полный текст истории из <template id="t-<id>"> раздела
  выводится статично под обложкой (Google не индексирует содержимое <template>), заголовок становится h1,
  блок «Еще в разделе» дает внутренние ссылки.
- robots: index для главной журнала, разделов и историй; noindex остается у служебных страниц,
  сделок (asymmetry, deal-*) и страниц без текста.
- canonical, hreflang ru/en/x-default, og:url на orbiqgroup.com, JSON-LD Article + BreadcrumbList.
- Разделы: уникальные title и description, внизу список всех историй раздела ссылками.
- sitemap.xml с hreflang и lastmod из git, robots.txt со ссылкой на sitemap.
"""
import glob, html, json, os, re, subprocess, sys
from datetime import date

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
SITE = 'https://orbiqgroup.com'
os.chdir(ROOT)

LANG = {
    'ru': dict(base='journal', url='/journal/', home_title='Orbiq Journal: редкий доступ, коллекции, здоровье и наследие',
               home_desc='Журнал Orbiq: истории о редком доступе для семьи. Коллекционные автомобили, часы, искусство, клиники, школы, благотворительные балы и наследие.',
               more='Еще в разделе', all='Все истории раздела', sec_suffix=' — Orbiq Journal', journal='Журнал', read='Читать'),
    'en': dict(base='en/journal', url='/en/journal/', home_title='Orbiq Journal: rare access, collections, health and legacy',
               home_desc='Orbiq Journal: stories of rare access for families. Collector cars, watches, art, clinics, schools, charity galas and legacy.',
               more='More in', all='All stories in this section', sec_suffix=' — Orbiq Journal', journal='Journal', read='Read'),
}
# разделы и истории, которые не индексируем: инвестиционные сделки и служебные страницы
NOINDEX_SECS = {'asymmetry'}
SERVICE = {'admin', 'profile', 'invite', 'discover', 'set', 'kto', 'c'}
ROBOTS_ON = 'index,follow,max-image-preview:large,max-snippet:-1'
ROBOTS_OFF = 'noindex,follow'


def rd(p):
    return open(p, encoding='utf-8').read()


def wr(p, s):
    open(p, 'w', encoding='utf-8').write(s)


def git_dates(paths):
    """первая и последняя дата коммита по файлу"""
    out = {}
    for p in paths:
        r = subprocess.run(['git', 'log', '--format=%aI', '--', p], capture_output=True, text=True).stdout.split()
        if r:
            out[p] = (r[-1], r[0])
    return out


def set_robots(h, val):
    if re.search(r'<meta name="robots"[^>]*>', h):
        return re.sub(r'<meta name="robots"[^>]*>', '<meta name="robots" content="%s">' % val, h, count=1)
    return h.replace('<meta charset="utf-8">', '<meta charset="utf-8"><meta name="robots" content="%s">' % val, 1)


def set_head_block(h, block):
    h = re.sub(r'<!--seo:head-->.*?<!--/seo:head-->', '', h, flags=re.S)
    return h.replace('</head>', '<!--seo:head-->%s<!--/seo:head--></head>' % block, 1)


def set_title_desc(h, title, desc):
    t = html.escape(title, quote=False)
    d = html.escape(desc)
    h = re.sub(r'<title>.*?</title>', '<title>%s</title>' % t, h, count=1, flags=re.S)
    if re.search(r'<meta name="description"[^>]*>', h):
        h = re.sub(r'<meta name="description"[^>]*>', '<meta name="description" content="%s">' % d, h, count=1)
    else:
        h = h.replace('</title>', '</title><meta name="description" content="%s">' % d, 1)
    return h


def fix_og(h):
    h = re.sub(r'https://orbicgroup-git-[a-z0-9-]+\.vercel\.app', SITE, h)
    return h


def alt_links(path_ru, path_en, self_path):
    return ('<link rel="canonical" href="%s%s">' % (SITE, self_path) +
            '<link rel="alternate" hreflang="ru" href="%s%s">' % (SITE, path_ru) +
            '<link rel="alternate" hreflang="en" href="%s%s">' % (SITE, path_en) +
            '<link rel="alternate" hreflang="x-default" href="%s%s">' % (SITE, path_en))


def strip_canon(h):
    h = re.sub(r'<link rel="canonical"[^>]*>', '', h)
    h = re.sub(r'<link rel="alternate" hreflang="[^"]*"[^>]*>', '', h)
    return h


def ld(obj):
    return '<script type="application/ld+json">%s</script>' % json.dumps(obj, ensure_ascii=False).replace('</', '<\\/')


def text_of(s):
    return ' '.join(html.unescape(re.sub(r'<[^>]+>', ' ', s)).split())


# ---------- сбор данных ----------
data = {}
for lg, L in LANG.items():
    home = rd(L['base'] + '/index.html')
    sec = json.loads(re.search(r'OJ_SEC=(\[.*?\]);', home, re.S).group(1))
    idx = json.loads(re.search(r'OJ_IDX=(\{.*?\});', home, re.S).group(1))
    secname = {s['id']: s['name'] for s in sec}
    secof = {}
    for s in sec:
        for i in s['items']:
            secof.setdefault(i, s['id'])
    tpl, secdesc = {}, {}
    for f in [L['base'] + '/index.html'] + sorted(glob.glob(L['base'] + '/*/index.html')):
        h = rd(f)
        sid = f.split('/')[-2]
        m = re.search(r'<p class="md" id="md">(.*?)</p>', h, re.S)
        if m:
            secdesc[sid] = text_of(m.group(1))
        for m in re.finditer(r'<template id="t-([^"]+)"[^>]*>(.*?)</template>', h, re.S):
            tpl.setdefault(m.group(1), m.group(2))
    data[lg] = dict(sec=sec, idx=idx, secname=secname, secof=secof, tpl=tpl, secdesc=secdesc)

stub_ids = sorted({p.split('/')[-2] for p in glob.glob('journal/a/*/index.html')} |
                  {p.split('/')[-2] for p in glob.glob('en/journal/a/*/index.html')})


def indexable(i):
    ok = True
    for lg in LANG:
        d = data[lg]
        if i not in d['tpl'] or d['secof'].get(i) in NOINDEX_SECS or i.startswith('deal-') or not d['secof'].get(i):
            ok = False
    return ok


INDEX = [i for i in stub_ids if indexable(i)]
INDEX_SET = set(INDEX)
dates = git_dates(['journal/a/%s/index.html' % i for i in INDEX] + ['en/journal/a/%s/index.html' % i for i in INDEX])
TODAY = date.today().isoformat()

ORG = {'@type': 'Organization', 'name': 'Orbiq', 'url': SITE + '/', 'logo': SITE + '/favicon.svg'}

# ---------- страницы историй ----------
STORY_CSS = ('<style id="seo-css">.seo-wrap{background:var(--bg);color:var(--ink)}.seo-wrap .ov-body{margin:0 auto}'
             '.seo-wrap .gal{display:grid;grid-template-columns:repeat(auto-fill,minmax(180px,1fr));gap:8px}'
             '.seo-wrap .gal img{width:100%;height:auto;display:block;border-radius:4px}'
             '.sharepage h1.sh2{font:inherit;margin:0;letter-spacing:inherit}'
             '.seo-rel{max-width:720px;margin:0 auto;padding:0 clamp(20px,5vw,80px) 80px}'
             '.seo-rel h2{font-family:var(--s);font-weight:600;font-size:22px;margin:0 0 14px}'
             '.seo-rel ul{list-style:none;margin:0;padding:0;border-top:1px solid var(--line)}'
             '.seo-rel li{border-bottom:1px solid var(--line)}'
             '.seo-rel a{display:block;padding:14px 0;color:var(--ink);text-decoration:none;font-size:17px;line-height:1.4}'
             '.seo-rel a:hover{color:var(--or)}.seo-rel .kick{display:block;font-family:var(--m);font-size:11px;letter-spacing:.12em;text-transform:uppercase;color:var(--mute)}'
             '.seo-rel p{margin:18px 0 0}.seo-rel p a{display:inline;text-decoration:underline;text-underline-offset:3px}</style>')


def story_body(t):
    m = re.search(r'<div class="ov-body">(.*)</div>\s*$', t, re.S)
    b = m.group(1) if m else t
    b = re.sub(r'<span class="kick">.*?</span>', '', b, count=1, flags=re.S)
    b = re.sub(r'<h2>.*?</h2>', '', b, count=1, flags=re.S)
    b = re.sub(r'<p class="dek">.*?</p>', '', b, count=1, flags=re.S)
    b = re.sub(r'<p class="end">.*?</p>', '', b, flags=re.S)
    return b


def related(lg, i):
    d = data[lg]
    s = d['secof'][i]
    items = [x for s2 in d['sec'] if s2['id'] == s for x in s2['items'] if x in INDEX_SET and x != i]
    pos = next((k for s2 in d['sec'] if s2['id'] == s for k, x in enumerate(s2['items']) if x == i), 0)
    items = items[pos:] + items[:pos]
    return s, items[:6]


n_story = 0
for lg, L in LANG.items():
    d = data[lg]
    pre = '' if lg == 'ru' else '/en'
    for i in stub_ids:
        f = '%s/a/%s/index.html' % (L['base'], i)
        if not os.path.exists(f):
            continue
        h = rd(f)
        h = fix_og(h)
        h = re.sub(r'<!--seo:story-->.*?<!--/seo:story-->', '', h, flags=re.S)
        h = re.sub(r'<h1 class="sh2">(.*?)</h1>', r'<span class="sh2">\1</span>', h, flags=re.S)
        h = strip_canon(h)
        p_ru, p_en = '/journal/a/%s/' % i, '/en/journal/a/%s/' % i
        self_p = p_ru if lg == 'ru' else p_en
        if i not in INDEX_SET:
            h = set_robots(h, ROBOTS_OFF)
            h = set_head_block(h, '<link rel="canonical" href="%s%s">' % (SITE, self_p))
            wr(f, h)
            continue
        h = set_robots(h, ROBOTS_ON)
        h = re.sub(r'<span class="sh2">(.*?)</span>', r'<h1 class="sh2">\1</h1>', h, count=1, flags=re.S)
        t = d['tpl'][i]
        title = text_of(re.search(r'<h2>(.*?)</h2>', t, re.S).group(1))
        dek = text_of((re.search(r'<p class="dek">(.*?)</p>', t, re.S) or re.search(r'x^', '')).group(1)) if re.search(r'<p class="dek">', t) else ''
        body = story_body(t)
        s, rel = related(lg, i)
        sname = d['secname'][s]
        rel_html = ''.join('<li><a href="%s/journal/a/%s/"><span class="kick">%s</span>%s</a></li>' % (
            pre, x, html.escape(d['idx'].get(x, {}).get('geo', '').split(' · ')[0]), html.escape(text_of(re.search(r'<h2>(.*?)</h2>', d['tpl'][x], re.S).group(1))))
            for x in rel)
        more = '%s «%s»' % (L['more'], sname) if lg == 'ru' else '%s %s' % (L['more'], sname)
        block = ('<!--seo:story--><section class="seo-wrap"><div class="ov-body seo-story">%s</div>'
                 '<nav class="seo-rel" aria-label="%s"><h2>%s</h2><ul>%s</ul><p><a href="%s/journal/%s/">%s →</a></p></nav></section><!--/seo:story-->') % (
            body, html.escape(more), html.escape(more), rel_html, pre, s, html.escape(sname))
        h = h.replace('</main>', block + '</main>', 1)
        words = text_of(body)
        img = d['idx'].get(i, {}).get('img') or ('/img/journal/%s.webp' % i)
        dp, dm = dates.get(f, (TODAY, TODAY))
        art = {'@context': 'https://schema.org', '@type': 'Article', 'headline': title[:110], 'description': dek or words[:160],
               'image': [SITE + img], 'datePublished': dp, 'dateModified': dm, 'inLanguage': lg,
               'author': ORG, 'publisher': ORG, 'mainEntityOfPage': SITE + self_p,
               'articleSection': sname}
        bc = {'@context': 'https://schema.org', '@type': 'BreadcrumbList', 'itemListElement': [
            {'@type': 'ListItem', 'position': 1, 'name': 'Orbiq', 'item': SITE + ('/ru/' if lg == 'ru' else '/')},
            {'@type': 'ListItem', 'position': 2, 'name': L['journal'], 'item': SITE + L['url']},
            {'@type': 'ListItem', 'position': 3, 'name': sname, 'item': '%s%s/journal/%s/' % (SITE, pre, s)},
            {'@type': 'ListItem', 'position': 4, 'name': title, 'item': SITE + self_p}]}
        h = set_head_block(h, alt_links(p_ru, p_en, self_p) + ld(art) + ld(bc) + STORY_CSS)
        wr(f, h)
        n_story += 1

# ---------- главная журнала и разделы ----------
sec_pages = []
for lg, L in LANG.items():
    d = data[lg]
    pre = '' if lg == 'ru' else '/en'
    for f in [L['base'] + '/index.html'] + sorted(glob.glob(L['base'] + '/*/index.html')):
        sid = f.split('/')[-2]
        if sid == 'a':
            continue
        h = fix_og(rd(f))
        is_home = f == L['base'] + '/index.html'
        path = L['url'] if is_home else '%s/journal/%s/' % (pre, sid)
        p_ru = '/journal/' if is_home else '/journal/%s/' % sid
        p_en = '/en/journal/' if is_home else '/en/journal/%s/' % sid
        if sid in SERVICE or sid in NOINDEX_SECS or (not is_home and sid not in d['secname']):
            continue  # служебные и сделки: robots не трогаем
        h = strip_canon(h)
        h = re.sub(r'<!--seo:list-->.*?<!--/seo:list-->', '', h, flags=re.S)
        if is_home:
            title, desc = L['home_title'], L['home_desc']
            items = [x for x in INDEX if x in d['secof']]
            heading = L['all'].replace(' раздела', ' журнала').replace(' in this section', ' in the journal')
        else:
            name = d['secname'][sid]
            desc = d['secdesc'].get(sid, '')
            title = '%s: %s%s' % (name, desc.rstrip('.').lower() if lg == 'ru' else desc.rstrip('.'), L['sec_suffix']) if desc else name + L['sec_suffix']
            items = [x for s in d['sec'] if s['id'] == sid for x in s['items'] if x in INDEX_SET]
            desc = ('%s %s' % (desc, 'Истории раздела «%s» в журнале Orbiq.' % name if lg == 'ru' else 'Stories from %s in Orbiq Journal.' % name)).strip()
        h = set_title_desc(h, title, desc)
        h = set_robots(h, ROBOTS_ON)
        if items:
            lis = ''.join('<li><a href="%s/journal/a/%s/">%s</a></li>' % (pre, x, html.escape(text_of(re.search(r'<h2>(.*?)</h2>', d['tpl'][x], re.S).group(1)))) for x in items)
            lst = '<!--seo:list--><nav class="seo-rel seo-all" aria-label="%s"><h2>%s</h2><ul>%s</ul></nav><!--/seo:list-->' % (heading if is_home else L['all'], heading if is_home else L['all'], lis)
            h = h.replace('</main>', '</main>' + lst, 1)
        coll = {'@context': 'https://schema.org', '@type': 'CollectionPage', 'name': title, 'description': desc,
                'url': SITE + path, 'inLanguage': lg, 'publisher': ORG}
        css = STORY_CSS.replace('id="seo-css"', 'id="seo-css"') + '<style>.seo-all{background:var(--bg);padding-top:48px;max-width:none}.seo-all ul,.seo-all h2{max-width:720px;margin-left:auto;margin-right:auto}</style>'
        h = set_head_block(h, alt_links(p_ru, p_en, path) + ld(coll) + css)
        wr(f, h)
        sec_pages.append((p_ru, p_en, f))

# ---------- месяц в шапке главной журнала: всегда текущий ----------
MON_RU = ['январь', 'февраль', 'март', 'апрель', 'май', 'июнь', 'июль', 'август', 'сентябрь', 'октябрь', 'ноябрь', 'декабрь']
MON_EN = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December']
_t = date.today()
for f, lab in (('journal/index.html', '%s %d' % (MON_RU[_t.month - 1], _t.year)), ('en/journal/index.html', '%s %d' % (MON_EN[_t.month - 1], _t.year))):
    h = rd(f)
    h2 = re.sub(r'(<div class="mast"><a class="logo"[^>]*><b>ORBIQ</b></a><span class="kick">)[^<]{3,30}(<a class="acct lng")', r'\g<1>%s\2' % lab, h, count=1)
    if h2 != h:
        wr(f, h2)

# ---------- sitemap и robots ----------
def lastmod(p):
    r = subprocess.run(['git', 'log', '-1', '--format=%as', '--', p], capture_output=True, text=True).stdout.strip()
    return r or TODAY

urls = []
urls.append(('/', '/ru/', 'index.html', 'ru/index.html'))
seen_pairs = set()
for p_ru, p_en, f in sec_pages:
    if (p_ru, p_en) in seen_pairs:
        continue
    seen_pairs.add((p_ru, p_en))
    urls.append((p_en, p_ru, p_en.lstrip('/') + 'index.html', p_ru.lstrip('/') + 'index.html'))
for i in INDEX:
    urls.append(('/en/journal/a/%s/' % i, '/journal/a/%s/' % i, 'en/journal/a/%s/index.html' % i, 'journal/a/%s/index.html' % i))
out = ['<?xml version="1.0" encoding="UTF-8"?>',
       '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">']
for en, ru, fen, fru in urls:
    for loc, f in ((en, fen), (ru, fru)):
        out.append('<url><loc>%s%s</loc><lastmod>%s</lastmod>'
                   '<xhtml:link rel="alternate" hreflang="en" href="%s%s"/>'
                   '<xhtml:link rel="alternate" hreflang="ru" href="%s%s"/>'
                   '<xhtml:link rel="alternate" hreflang="x-default" href="%s%s"/></url>' % (SITE, loc, lastmod(f), SITE, en, SITE, ru, SITE, en))
out.append('</urlset>')
wr('sitemap.xml', '\n'.join(out) + '\n')
wr('robots.txt', 'User-agent: *\nAllow: /\nDisallow: /api/\nDisallow: /crm/\nDisallow: /i/\nDisallow: /journal/admin/\nDisallow: /journal/profile/\n\nSitemap: %s/sitemap.xml\n' % SITE)
print('stories indexed per lang:', len(INDEX), 'story pages written:', n_story, 'section pages:', len(sec_pages), 'sitemap urls:', 2 * len(urls))
