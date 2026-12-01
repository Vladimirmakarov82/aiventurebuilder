#!/usr/bin/env python3
"""Автотест журнала Orbiq. Запускать перед каждым пушем:  python3 _src/journal/test_site.py
Код выхода 0 = можно выкладывать. Любая строка FAIL = выкладывать нельзя.
Проверки: UX-сценарий (одна кнопка действия, нет кнопок «интересно/не интересно»),
статусы сделок, картинки, запрещенные фразы, скрытые сделки, живой прогон в браузере
для гостя и для клиента с персональной лентой."""
import glob, json, os, re, subprocess, sys, threading, http.server, socketserver, functools

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.chdir(ROOT)
FAILS = []
def fail(msg): FAILS.append(msg); print('FAIL', msg)

PAGES = [f for f in glob.glob('journal/**/*.html', recursive=True) + glob.glob('en/journal/**/*.html', recursive=True)
         if not f.startswith(('journal/journal/', 'en/journal/journal/'))]
FEEDS = ['journal/index.html', 'journal/asymmetry/index.html', 'en/journal/index.html', 'en/journal/asymmetry/index.html']
BANNED = [r'асимметри[яи] сети партнеров', r'partner network asymmetr', 
          r'контакт продавца']
HIDDEN = {'deal-kto-9f4c2a7e'}

# 1. Статика по всем страницам
for f in PAGES:
    s = open(f, encoding='utf-8').read()
    if re.search(r'data-act=\\?"(like|hide|less)', s): fail(f'{f}: кнопки реакции в ленте')
    for b in BANNED:
        if re.search(b, s): fail(f'{f}: запрещенная фраза /{b}/')
    if 'window.ojSt' in s:
        st = json.loads(re.search(r'OJ_ST=(\{.*?\});', s).group(1))
        for d in set(re.findall(r'<template id="t-(deal-[^"]+)"', s)):
            if d not in st: fail(f'{f}: у сделки {d} нет явного статуса в OJ_ST (по умолчанию покажет «регулярное»)')
    for src in set(re.findall(r'src="(/img/[^"?]+)', s)):
        if not os.path.exists(src.lstrip('/')): fail(f'{f}: нет картинки {src}')

# 2. Карточки сделок: одна кнопка действия, статус совпадает со смыслом
for f in FEEDS:
    s = open(f, encoding='utf-8').read()
    for m in re.finditer(r'<template id="t-(deal-[^"]+)">(.*?)</template>', s, re.S):
        d, t = m.groups()
        if t.count('class="cta"') != 1: fail(f'{f}: {d}: кнопок действия {t.count(chr(99)+"lass=\"cta\"")}, нужна одна')
        if not re.search(r'<h2[^>]*>', t): fail(f'{f}: {d}: нет заголовка')
        h2 = re.search(r'<h2[^>]*>(.*?)</h2>', t).group(1)
        lim = 130 if re.search(r'<h2 style="font-size', t) else 60
        if len(h2) > lim: fail(f'{f}: {d}: заголовок {len(h2)} знаков, максимум {lim}')
        if re.search(r'<dt>(Статус|Status)</dt>', t): fail(f'{f}: {d}: статус продублирован строкой в фактах, он уже есть плашкой у кнопки')
        plain = re.sub(r'<[^>]+>', ' ', re.sub(r'<span class="st[^"]*">.*?</span>', '', t))
        words = re.findall(r'[\wа-яА-Я%€$.,-]+', plain.lower())
        seen = {}
        for i in range(len(words) - 5):
            g = ' '.join(words[i:i+6])
            if g in seen and i - seen[g] > 6: fail(f'{f}: {d}: повтор фразы «{g}»'); break
            seen.setdefault(g, i)
        if len(re.findall(r'актуально|\blive\b', plain, re.I)) > 0: fail(f'{f}: {d}: слово «актуально» в тексте, статус только плашкой')
        st = re.search(r'<span class="st[^"]*">(.*?)</span>', t)
        if st and 'регуляр' in st.group(1) and re.search(r'до конца|разов|окно', t): fail(f'{f}: {d}: статус «регулярное» у разового предложения')
    for d in HIDDEN:
        if re.search(rf'<a class="sp[^>]*href="#{d}"', re.sub(r'<template.*?</template>', '', s, flags=re.S)):
            fail(f'{f}: скрытая сделка {d} стоит в открытой ленте')

# 3. Скрытые сделки не утекают в карту сайта и llms
for f in ['sitemap.xml', 'llms.txt', 'robots.txt']:
    if os.path.exists(f):
        s = open(f, encoding='utf-8').read()
        for d in HIDDEN:
            if d in s or 'kto-sport-horses' in s: fail(f'{f}: упоминает скрытую сделку {d}')

# 4. Русский текст сделок через линтер
tmp = '/tmp/_deals_ru.html'
s = open('journal/asymmetry/index.html', encoding='utf-8').read()
blk = ''.join(re.findall(r'<template id="t-deal-.*?</template>', s, re.S))
blk = re.sub(r'<p class="dl-disc">.*?</p>|<figcaption>.*?</figcaption>|<p class="post-t".*?</p>', '', blk)
open(tmp, 'w', encoding='utf-8').write(blk)
r = subprocess.run([sys.executable, '_src/ru_lint.py', tmp], capture_output=True, text=True)
if not r.stdout.strip().endswith('0 errors, 0 warnings') and ' 0 errors' not in r.stdout:
    fail('ru_lint по сделкам:\n' + r.stdout[-1500:])

# 5. Живой прогон: гость и клиент с персональной лентой
def run_browser():
    try:
        from playwright.sync_api import sync_playwright
    except Exception:
        fail('playwright не установлен'); return
    H = functools.partial(http.server.SimpleHTTPRequestHandler, directory=ROOT)
    class Q(http.server.SimpleHTTPRequestHandler):
        def log_message(self,*a): pass
    H = functools.partial(Q, directory=ROOT)
    srv = socketserver.TCPServer(('127.0.0.1', 0), H); port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f'http://127.0.0.1:{port}'
    html = open('journal/index.html', encoding='utf-8').read()
    ids = [i for i in dict.fromkeys(re.findall(r'<a class="sp[^"]*"[^>]*href="#([^"]+)"', html)) if i not in HIDDEN]
    posts = []
    def api(route, req):
        u = req.url
        if 'client/feed' in u: body = {'personal': True, 'items': ids}
        elif 'client/interest' in u: posts.append(req.post_data); body = {'ok': True}
        elif 'me' in u: body = {'user': {'id': 't', 'name': 'Тест', 'ops': {}}}
        else: body = {}
        route.fulfill(status=200, content_type='application/json', body=json.dumps(body))
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path='/usr/bin/google-chrome')
        for who in ('guest', 'client'):
            for lang, path in (('ru', '/journal/'), ('en', '/en/journal/')):
                ctx = b.new_context(viewport={'width': 390, 'height': 844}); pg = ctx.new_page()
                errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
                if who == 'client': pg.route('**/api/**', api)
                else: pg.route('**/api/**', lambda r, q: r.fulfill(status=401, content_type='application/json', body='{}'))
                pg.goto(base + path + 'index.html?k=9f4c2a7e'); pg.wait_for_timeout(2500)
                tag = f'{who}/{lang}'
                if errs: fail(f'{tag}: ошибки JS {errs[:2]}')
                if pg.evaluate("document.querySelectorAll('.pz-a button').length"): fail(f'{tag}: под карточками есть кнопки')
                vis = pg.evaluate("document.body.innerText")
                import re as _re
                if who == 'client' and _re.search(r'подборк|Персональный выпуск|Подходит вам|Ваши разделы|your selection|Personal issue|for you first', vis, _re.I):
                    fail(f'{tag}: клиенту видна надпись про персональную подборку')
                first = pg.evaluate("(document.querySelector('.pz-w,a.sp,.sp')||{}).outerHTML||''")
                if 'deal-kto-9f4c2a7e' not in first[:400]: fail(f'{tag}: по приватной ссылке сделка не первая в ленте')
                pg.evaluate("document.querySelector('a.sp[href=\"#deal-kto-9f4c2a7e\"]').click()"); pg.wait_for_timeout(900)
                if not pg.evaluate("!!document.querySelector('#ovin h2')"): fail(f'{tag}: карточка не открыла страницу сделки')
                n = pg.evaluate("document.querySelectorAll('#ovin .cta').length")
                if n != 1: fail(f'{tag}: на странице сделки кнопок действия {n}')
                if who == 'client':
                    posts.clear(); pg.click('#ovin .cta'); pg.wait_for_timeout(800)
                    dlg = pg.evaluate("!!document.querySelector('dialog[open],[role=dialog]:not([hidden]),[aria-modal=true]')")
                    if len(posts) > 1: fail(f'{tag}: одно нажатие отправило партнеру {len(posts)} запроса')
                    if not posts and not dlg: fail(f'{tag}: кнопка на странице сделки ничего не сделала')
                    if 'oj-want' in pg.content(): fail(f'{tag}: дублирующий обработчик oj-want')
                ctx.close()
            ctx = b.new_context(); pg = ctx.new_page(); pg.route('**/api/**', lambda r, q: r.fulfill(status=401, body='{}'))
            pg.goto(base + '/journal/index.html'); pg.wait_for_timeout(1500)
            if pg.evaluate("!!document.querySelector('a.sp[href=\"#deal-kto-9f4c2a7e\"]')"): fail('гость без ссылки видит скрытую сделку')
            ctx.close()
        b.close()
    srv.shutdown()

run_browser()
print(f'\n{len(FAILS)} FAIL' if FAILS else '\nOK: все проверки пройдены')
sys.exit(1 if FAILS else 0)
