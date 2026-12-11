"""Скачивает 18 статей ru.wikipedia (CC BY-SA 4.0) в research_nlp/corpus/. Запуск: python download_lectures.py [папка]"""
import time,json,sys,urllib.request,urllib.parse,os,datetime
out=sys.argv[1] if len(sys.argv)>1 else "../corpus"
os.makedirs(out,exist_ok=True)
items={
"phys_01":"Законы Ньютона","phys_02":"Термодинамика","phys_03":"Электромагнитная индукция",
"math_01":"Предел функции","math_02":"Производная функции","math_03":"Интеграл Римана",
"cs_01":"Алгоритм сортировки","cs_02":"Реляционная модель данных","cs_03":"Сетевая модель OSI",
"hist_01":"Крещение Руси","hist_02":"Полтавская битва","hist_03":"Реформы Петра I",
"bio_01":"Клетка","bio_02":"Фотосинтез","bio_03":"Законы Менделя",
"econ_01":"Спрос и предложение","econ_02":"Инфляция","econ_03":"Монополия"}
meta=[]
REDO={'hist_02','econ_03'}
for k,t in items.items():
    q=urllib.parse.urlencode({"action":"query","prop":"extracts","explaintext":1,"redirects":1,"titles":t,"format":"json"})
    if os.path.exists(f"{out}/{k}.txt") and k not in REDO and os.path.getsize(f"{out}/{k}.txt")>0:
        txt=open(f"{out}/{k}.txt",encoding="utf-8").read(); p={"title":t}
        meta.append({"id":k,"title":t,"words":len(txt.split()),"url":"https://ru.wikipedia.org/wiki/"+urllib.parse.quote(t.replace(" ","_")),"license":"CC BY-SA 4.0","date":str(datetime.date.today())}); print(k,"уже есть",len(txt.split())); continue
    r=urllib.request.Request("https://ru.wikipedia.org/w/api.php?"+q,headers={"User-Agent":"student-research-corpus/1.0"})
    for a in range(6):
        try:
            p=list(json.load(urllib.request.urlopen(r,timeout=60))["query"]["pages"].values())[0]; break
        except urllib.error.HTTPError as e:
            if e.code!=429: raise
            time.sleep(10*(a+1))
    time.sleep(2)
    txt=p.get("extract","")
    open(f"{out}/{k}.txt","w",encoding="utf-8").write(txt)
    meta.append({"id":k,"title":p.get("title"),"words":len(txt.split()),"url":"https://ru.wikipedia.org/wiki/"+urllib.parse.quote(p.get("title","").replace(" ","_")),"license":"CC BY-SA 4.0","date":str(datetime.date.today())})
    print(k,p.get("title"),len(txt.split()))
json.dump(meta,open(f"{out}/sources.json","w",encoding="utf-8"),ensure_ascii=False,indent=1)
