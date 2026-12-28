"""Edition creation is independent of feed and editorial success."""
from datetime import datetime, timedelta
from ingest import TZ
from editor import OFF, MEDIA, UNVERIFIED

RANK={OFF:0, MEDIA:1, UNVERIFIED:2,"个人动态":3}
STEP=timedelta(hours=12)

def floor_slot(now):
    local=now.astimezone(TZ)
    return (local-timedelta(hours=(local.hour-8)%12)).replace(minute=0,second=0,microsecond=0)

def ident(slot):
    return slot.strftime('%Y-%m-%d')+('-am' if slot.hour==8 else '-pm')

def stamp(value):
    return value.isoformat(timespec='seconds')

def edition(issues,slot,now,mode):
    previous=next((i for i in issues if i['id']==ident(slot-STEP) and i.get('version')),None)
    start=(previous or {}).get('cutoff') or stamp(slot-STEP)
    return dict(id=ident(slot),version='1.2',items=[],start=start,cutoff=stamp(now),
                publishedAt=stamp(now),mode=mode,status='已出版 · 无新增')

def collapse(old,new):
    refs={s['url']:s for s in old['sources']}
    for s in new['sources']:
        refs.setdefault(s['url'],s)
    if RANK[new['status']]<RANK[old['status']]:
        old.update(new)
    old['sources']=sorted(refs.values(),key=lambda s:(RANK[s['status']],s['date']))
    old['date']=min(s['date'] for s in refs.values())
    times=[s.get('published') for s in refs.values()]
    old['published']=min(times) if all(times) else None

def update(db,now,articles,reports,mode='正常出版'):
    now=now.astimezone(TZ)
    slot=floor_slot(now)
    issues=db.setdefault('issues',[])
    last=next((i for i in issues if i.get('version')),None)
    if last and last['id']>ident(slot):
        raise ValueError('Cannot overwrite newer edition')
    if last:
        cursor=max(slot-STEP*179,datetime.fromisoformat(last['id'][:10]).replace(
            hour=8 if last['id'].endswith('am') else 20,tzinfo=TZ)+STEP)
        while cursor<slot:
            missed=edition(issues,cursor,now,'缺期补建')
            missed.update(status='已补建 · 当时未运行采集',cutoff=missed['start'])
            issues.insert(0,missed)
            cursor+=STEP
    if not issues or issues[0]['id']!=ident(slot) or not issues[0].get('version'):
        issues.insert(0,edition(issues,slot,now,mode))
    issue=issues[0]
    issue['version']='1.2'
    issue.setdefault('start',stamp(slot-STEP))
    issue.setdefault('publishedAt',stamp(now))
    issue.setdefault('mode',mode)
    start=datetime.fromisoformat(issue['start'])
    current=issue['items']
    known={a['event'] for i in issues for a in i['items'] if 'event' in a}
    # Recognise legacy event IDs even after changing the season/trailer keys.
    prior={(s['url'],s['date'],a['title'] if s['name']=='周刊少年 Jump' else '') for i in issues for a in i['items'] for s in a.get('sources',[])}
    pool={}
    duplicates=merged=limited=0
    boards={}
    for i in issues:
        for row in i['items']:
            if row.get('places'):boards.setdefault(row['board'],row['places'])
    for a in articles:
        if a.get('author') and a.get('method')!='频道订阅' and a.get('published') and datetime.fromisoformat(a['published'])<=start:
            limited+=1
            continue
        if a.get('places') and a['board'] in boards:
            old=boards[a['board']]
            moves=[team+' '+str(old[team])+' → '+str(rank) for team,rank in a['places'].items() if team in old and old[team]!=rank]
            if moves:a['summary']+=' 排名变化：'+'、'.join(moves)+'。'

        key=a['event']
        if key in known or (not (a.get('league') or a.get('author')) and (a['url'],a['date'],a['title'] if a['source']=='周刊少年 Jump' else '') in prior):
            duplicates+=1
        elif key in pool:
            collapse(pool[key],a)
            merged+=1
        else:
            pool[key]=a
    for a in pool.values():
        when=a.get('published')
        a['section']='new' if a.get('snapshot') or (when and start<datetime.fromisoformat(when)<=now) else 'supplement'
    ordered=sorted(pool.values(),key=lambda a:a.get('published') or a['date'],reverse=True)
    ordered.sort(key=lambda a:(a['section']!='new',RANK[a['status']]))
    before=len(current)
    for a in ordered:
        classic=[b for b in current if b['category'] not in ('SM','Social Watch','电竞')]
        capped=a['category'] not in ('SM','Social Watch','电竞') and (len(classic)>=24 or sum(b['category']==a['category'] for b in classic)>=5)
        if capped:
            limited+=1
        else:current.append(a)
    current.sort(key=lambda a:a.get('section')=='supplement')
    failed=[r['name'] for r in reports if r.get('error')]
    outage=not reports or len(failed)==len(reports)
    fresh=sum(a.get('section')=='new' for a in current)
    status='已出版 · '+('采集不可用' if outage else '有新增' if fresh else '仅七日补充' if current else '无新增')
    if failed and not outage and not current:status='已出版 · 部分未核查'
    total=lambda k:sum(r.get(k,0) for r in reports)
    log=dict(slot=issue['id'],at=stamp(now),status=status,mode=mode,raw=total('rawCount'),invalid=total('invalid'),
             parsed=total('parsed'),expired=total('expired'),future=total('future'),recent=total('recent'),
             keywordRejected=total('keywordRejected'),ruleRejected=total('ruleRejected'),editErrors=total('editErrors'),
             valid=len(articles),duplicates=duplicates,merged=merged,limited=limited,added=len(current)-before,
             fresh=fresh,supplement=len(current)-fresh,printed=len(current),failed=len(failed))
    issue['checks']=[dict(name=r['name'],url=r['url'],error=r.get('error'),note=r.get('warning'),count=r.get('accepted',0),mode=r.get('mode','A')) for r in reports if r.get('parser')=='social']
    for report in reports:
        if report.get('parser')=='concerts':
            issue['concerts']=dict(items=report.get('plans',[]),note=report.get('error') or report.get('warning'),at=stamp(now))
    issue['coverage']={c:sum(1 for r in reports if r.get('category')==c and r.get('error')) for c in ('电竞','SM','Social Watch')}
    issue.update(status=status,cutoff=stamp(now),log=log)
    db.update(version='1.2',slot=issue['id'],checked=stamp(now),issues=issues[:180],failed=failed,total=len(reports))
    db.pop('empty',None)
    return db
