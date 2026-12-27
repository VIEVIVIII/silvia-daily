"""Compile fixed-size editions and keep a bounded source-health history."""
import datetime as dt
import json
from ingest import fetch,ROOT,TZ
from editor import edit,OFF,MEDIA,UNVERIFIED

DB=ROOT/'docs/news.json'
AUDIT=ROOT/'docs/sources.json'
RANK={OFF:0,MEDIA:1,UNVERIFIED:2}

def merge(old,new):
    refs={a['url']:a for a in old['sources']}
    for a in new['sources']:
        refs.setdefault(a['url'],a)
        if a.get('image'):refs[a['url']]['image']=a['image']
    first=old['collected']
    if RANK[new['status']]<RANK[old['status']]:
        old.update(new)
    old['sources']=sorted(refs.values(),key=lambda x:(RANK[x['status']],x['date']))
    old['collected']=first
    old['date']=min(x['date'] for x in old['sources'])

def update(db,now,articles,reports):
    slot=now-dt.timedelta(hours=8)
    issue=slot.strftime('%Y-%m-%d')+('-pm' if slot.hour>=12 else '-am')
    issues=db.setdefault('issues',[])
    existing=next((i for i in issues if i['id']==issue and i.get('version')=='1.1'),None)
    current=existing['items'] if existing else []
    known={a['event']:a for i in issues for a in i['items'] if 'event' in a}
    pool={}
    for a in sorted(articles,key=lambda a:a['date'],reverse=True):
        key=a['event']
        if key in known:merge(known[key],a)
        elif key in pool:merge(pool[key],a)
        else:pool[key]=a
    # Within a confidence tier prefer fresh reports; distribute across sections.
    ordered=sorted(pool.values(),key=lambda a:a['date'],reverse=True)
    ordered.sort(key=lambda a:RANK[a['status']])
    for a in ordered:
        if len(current)>=24:break
        if sum(x['category']==a['category'] for x in current)>=5:continue
        current.append(a)
    if current and not existing:
        issues.insert(0,dict(id=issue,version='1.1',items=current))
    db.clear()
    db.update(version='1.1',checked=now.isoformat(timespec='minutes'),slot=issue,issues=issues[:180],
              empty=not current,failed=[r['name'] for r in reports if r.get('error')],total=len(reports))
    return db

def save(path,data):
    tmp=path.with_suffix('.tmp')
    tmp.write_text(json.dumps(data,ensure_ascii=False,indent=1),'utf8')
    tmp.replace(path)

def publish(now,rows,reports):
    articles=[]
    for row in rows:
        draft=edit(row)
        if draft:articles.append(draft)
    for report in reports:
        report['accepted']=sum(a['source']==report['name'] for a in articles)
    db=update(json.loads(DB.read_text('utf8')) if DB.exists() else {},now,articles,reports)
    audit=json.loads(AUDIT.read_text('utf8')) if AUDIT.exists() else {}
    history=audit.get('history',[])
    history.insert(0,dict(at=db['checked'],failures={r['name']:r.get('error') or r.get('warning') for r in reports if 'error' in r or 'warning' in r},
                          received=len(rows),accepted=len(articles)))
    save(AUDIT,dict(checked=db['checked'],feeds=reports,history=history[:60],
                    alternatives=json.loads((ROOT/'coverage.json').read_text('utf8'))))
    save(DB,db)
    print('Parsed',len(rows),'matched',len(articles),'failed',len(db['failed']),'/',len(reports))
    if db['failed'] and len(db['failed'])==len(reports):raise SystemExit(1)

if __name__=='__main__':
    now=dt.datetime.now(TZ)
    publish(now,*fetch(now))
