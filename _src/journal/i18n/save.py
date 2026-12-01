# stdin: JSON list [[idx,en,fix],...] for cur.json
import json,sys,os
cur=json.load(open('cur.json')); T=json.load(open('tr.json')) if os.path.exists('tr.json') else {}
L=json.load(sys.stdin); got=set()
for r in L:
    k,en=r[0],r[1]; fx=r[2] if len(r)>2 else ''
    T[cur[k]]={'en':en,**({'fix':fx} if fx else {})}; got.add(k)
miss=[k for k in range(len(cur)) if k not in got]
json.dump(T,open('tr.json','w'),ensure_ascii=False,indent=0); print('saved',len(L),'missing',miss,'total',len(T))
