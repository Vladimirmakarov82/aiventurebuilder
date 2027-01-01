# Извлекает русские текстовые сегменты журнала: по историям (карточка + шаблон) и общий UI
import re,glob,json,html
from html.parser import HTMLParser
ROOT = __import__('os').path.abspath(__import__('os').path.join(__import__('os').path.dirname(__file__), '..', '..', '..')) + '/'
fs=[ROOT+'journal/index.html']+sorted(glob.glob(ROOT+'journal/*/index.html'))
CY=re.compile('[А-Яа-яЁё]')
class P(HTMLParser):
    def __init__(s): super().__init__(convert_charrefs=True); s.skip=0; s.out=[]
    def handle_starttag(s,t,a):
        if t in('script','style'): s.skip+=1
        for k,v in a:
            if k in('alt','title','aria-label','placeholder','content','data-t') and v and CY.search(v): s.out.append(v.strip())
    def handle_endtag(s,t):
        if t in('script','style'): s.skip-=1
    def handle_data(s,d):
        d=d.strip()
        if not s.skip and d and CY.search(d): s.out.append(d)
def segs(h):
    p=P(); p.feed(h); return p.out
stories={}; order=[]; ui={}
for f in fs:
    s=open(f).read()
    for m in re.finditer(r'<template id="t-([^"]+)">(.*?)</template>',s,re.S):
        i=m.group(1)
        if i in stories: continue
        card=re.search(r'<a class="sp[^"]*"[^>]*href="#'+re.escape(i)+r'".*?</a>',s,re.S)
        stories[i]=(segs(card.group(0)) if card else [])+segs(m.group(2)); order.append(i)
    rest=re.sub(r'<template id="t-[^"]+">.*?</template>','',s,flags=re.S)
    rest=re.sub(r'<a class="sp[^"]*"[^>]*href="#[^"]+".*?</a>','',rest,flags=re.S)
    for g in segs(rest): ui[g]=ui.get(g,0)+1
allstory=set(x for v in stories.values() for x in v)
ui={k:v for k,v in ui.items() if k not in allstory}
json.dump({'order':order,'stories':stories,'ui':sorted(ui)},open(ROOT+'_src/journal/i18n/segs.json','w'),ensure_ascii=False,indent=0)
print(len(order),sum(len(x) for v in stories.values() for x in set(v)),len(ui),sum(len(k) for k in ui))
