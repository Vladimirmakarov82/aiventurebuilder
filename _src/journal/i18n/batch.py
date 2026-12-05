import json,sys,os
D=json.load(open('segs.json')); T=json.load(open('tr.json')) if os.path.exists('tr.json') else {}
lim=int(sys.argv[1]) if len(sys.argv)>1 else 16000
import apply_ru
seen=set(T)
for k,v in list(T.items()):
    seen.add(apply_ru.fix(k))
    if v.get('fix'): seen.add(v['fix']); seen.add(apply_ru.fix(v['fix']))
seen={x.strip() for x in seen}|seen
out=[]; n=0
for i in D['order']:
    for x in dict.fromkeys(D['stories'][i]):
        if x in seen or x.strip() in seen: continue
        seen.add(x); out.append(x); n+=len(x)
    if n>lim: break
json.dump(out,open('cur.json','w'),ensure_ascii=False)
for k,x in enumerate(out): print(k,x)
print('LEFT',sum(len(x) for i in D['order'] for x in dict.fromkeys(D['stories'][i]) if x not in seen and x.strip() not in seen))
