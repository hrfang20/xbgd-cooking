"""Snapshot the public encyclopedia, including every detail and artwork."""
import concurrent.futures
import json
from pathlib import Path
import urllib.request
import time

ROOT = Path(__file__).resolve().parents[1]
BASE = 'https://iopen-gamecenter.heytapmobi.com'
API = BASE + '/game/tools/starry-valley/encyclopedia'
TYPES = {'dishes':'dish','foods':'food','npcs':'npc','flowers':'flower',
         'creatures':'creature','trees':'tree','gathers':'gather','crops':'crop'}

def read(url):
    for attempt in range(3):
        try:
            return urllib.request.build_opener(urllib.request.ProxyHandler({})).open(url,timeout=30).read()
        except Exception:
            if attempt==2: raise
            time.sleep(1)

def main():
    raw=json.loads(read(API));assert raw['code']==0
    data=raw['data'];details={};errors=[]
    cache=ROOT/'build/oppo-details';cache.mkdir(parents=True,exist_ok=True)
    jobs={(kind,str(item['id'])) for group,kind in TYPES.items() for item in data[group]}
    def detail(job):
        kind,id=job;path=cache/f'{kind}-{id}.json'
        value=json.loads(path.read_text(encoding='utf-8')) if path.exists() else json.loads(read(f'{API}/detail?type={kind}&id={id}'))
        assert value['code']==0 and value['data']['item'],job
        path.write_text(json.dumps(value,ensure_ascii=False),encoding='utf-8')
        return f'{kind}:{id}',value['data']['item']
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
        for i,f in enumerate(concurrent.futures.as_completed([pool.submit(detail,j) for j in jobs]),1):
            try:k,v=f.result();details[k]=v
            except Exception as e:errors.append(str(e))
            if i%100==0:print(f'Details {i}/{len(jobs)}',flush=True)
    if errors:raise RuntimeError(errors)
    urls=set()
    def collect(value):
        if isinstance(value,dict):
            for v in value.values():collect(v)
        elif isinstance(value,list):
            for v in value:collect(v)
        elif isinstance(value,str) and value.startswith('https://ga-honourbp-cn.heytapimage.com/'):urls.add(value)
    collect(data);collect(details)
    folder=ROOT/'assets/encyclopedia';folder.mkdir(parents=True,exist_ok=True)
    def download(url):
        path=folder/url.rsplit('/',1)[-1]
        if not path.exists():path.write_bytes(read(url))
        return url,'encyclopedia/'+path.name
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
        images=dict(pool.map(download,sorted(urls)))
    result={'source_url':BASE+'/game/tools/page/starry-valley/encyclopedia','source_version':data['sourceVersion'],
            'catalog':data,'details':details,'images':images}
    (ROOT/'data/encyclopedia.json').write_text(json.dumps(result,ensure_ascii=False),encoding='utf-8')
    print('COMPLETE', {k:len(data[k]) for k in TYPES},'details',len(details),'images',len(images),flush=True)

if __name__=='__main__':main()
