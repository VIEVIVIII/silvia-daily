"""Read public schedule snapshots and completed series. Never infer a stage from a score."""
import datetime as dt
import html
import json
import re
import threading
from collections import defaultdict
from pathlib import Path
from urllib.parse import quote,urljoin
from editor import digest

LEAGUES=json.loads(Path(__file__).with_name('leagues.json').read_text('utf8'))
DB_LIMIT=threading.Semaphore(2)
RIOT='https://lolesports.com/en-US'
BASE='https://gol.gg/tournament/tournament-matchlist/'

def feeds(year):
    out=[dict(name='LoL Esports · 赛程与排名',parser='riot',category='电竞',tier='official',url=RIOT)]
    for league,config in LEAGUES.items():
        for template in config['events']:
            name=template.format(year=year)
            out.append(dict(name='GOL · '+name,parser='gol',category='电竞',tier='media',
                            url=BASE+quote(name)+'/',league=league,eventName=name))
    return out

def stage(event,block):
    b=block.upper().strip()
    if re.search(r'GROUP|SWISS|REGULAR|WEEK|ROUND ROBIN|小组|常规|瑞士',b):return 'group'
    if re.search(r'PLAY[ -]?IN|KNIGHTS-ROAD|入围',b):return 'qualifier'
    if re.search(r'QUARTER|SEMI|PLAYOFF|KNOCKOUT|BRACKET|淘汰|季后|决赛',b) or b in ('FINALS','FINAL','GRAND FINAL','GRAND FINALS'):
        return 'knockout'
    if re.fullmatch(r'ROUND\s*\d+',b) and re.search(r'Playoffs|Grand Finals|Road to MSI|Regional Finals|^MSI \d{4}$',event,re.I):
        return 'knockout'
    return 'unknown'

def games_of_legends(body,event):
    if html.escape(event)+' match list' not in body:raise ValueError('赛事标题不符')
    for line in re.findall(r'<tr[^>]*>(.*?)</tr>',body,re.S):
        ref=re.search(r"href=['\"]\.\./game/stats/(\d+)/page-summary/",line)
        if not ref:continue
        cells=[html.unescape(re.sub('<[^>]+>','',x)).strip() for x in re.findall(r'<td[^>]*>(.*?)</td>',line,re.S)]
        if len(cells)!=7:continue
        _,a,score,b,block,_,date=cells
        m=re.fullmatch(r'([0-3])\s*-\s*([0-3])',score)
        if not m or not a or not b or a==b:continue
        x,y=map(int,m.groups())
        if x==y or 'text_victory' not in line or 'text_defeat' not in line:continue
        if (x>y)!=(line.index('text_victory')<line.index('text_defeat')):continue
        yield dict(teams=[a,b],wins=[x,y],date=date,block=block,phase=stage(event,block),
                   url='https://gol.gg/game/stats/'+ref[1]+'/page-summary/')

def objects(body,typename):
    decoder=json.JSONDecoder()
    for match in re.finditer(r'\{"__typename":"'+typename+'",',body):
        try:yield decoder.raw_decode(body,match.start())[0]
        except ValueError:continue

def riot(body):
    result=[]
    for event in objects(body,'EventMatch'):
        league=event.get('league',{}).get('slug')
        if league not in LEAGUES:continue
        teams=event.get('matchTeams',[])
        if len(teams)!=2 or any(not t.get('name') or t.get('code') in ('TBD','TBA') for t in teams):continue
        when=dt.datetime.fromisoformat(event['startTime'])
        if not when.tzinfo:continue
        block=event.get('blockName') or ''
        label=LEAGUES[league]['label']
        match=event.get('match') or {}
        count=(match.get('strategy') or {}).get('count')
        data=dict(league=league,teams=[t['name'] for t in teams],block=block,
                  phase=stage(label+' '+str(when.year),block),when=when,url=RIOT,state=event['state'])
        if event['state']=='completed':
            wins=[(t.get('result') or {}).get('gameWins') for t in teams]
            if count not in (1,3,5) or not all(type(x)==int and x>=0 for x in wins):continue
            if wins[0]==wins[1] or max(wins)!=count//2+1:continue
            if teams[wins.index(max(wins))]['result'].get('outcome')!='win':continue
            data['wins']=wins
        result.append(data)
    return result

def key(league,date,teams):
    aliases={'geng':'gen','gengesports':'gen','bilibili gaming':'blg','hanwhalifeesports':'hle','jdgaming':'jdg','dpluskia':'dk','ktrolster':'kt','invictusgaming':'ig','topesports':'tes','bilibiligaming':'blg'}
    names=[re.sub(r'\W','',x.casefold()) for x in teams]
    names=[aliases.get(x,x) for x in names]
    return digest('|'.join([league,date,*sorted(names)]))

def collect_games(s,now,get,report):
    if s['parser']=='gol':
        with DB_LIMIT:body=get(s['url'])
    else:body=get(s['url'])
    rows=[]
    def emit(league,title,summary,date,event,link,**extra):
        rows.append(dict(source=s['name'],tier=s['tier'],category='电竞',url=link,
                         date=date,at=now.isoformat(),published=None,
                         prepared=dict(event=event,title=title,summary=summary,method='赛事数据',
                                       league=league,**extra)))

    def score(g,league,date,following=None):
        a,b=g['teams']
        x,y=g['wins']
        winner=a if x>y else b
        label=LEAGUES[league]['label']
        block=g['block'].upper()
        final=block in ('FINALS','FINAL','GRAND FINAL','GRAND FINALS')
        stage_name='决赛' if final else '半决赛' if 'SEMI' in block else '四分之一决赛' if 'QUARTER' in block else '淘汰赛'
        detail=winner+(' 赢得决赛。' if final else ' 赢下本轮系列赛。')
        if league=='first_stand' and block in ('SEMIFINALS','SEMIFINAL'):
            detail=winner+' 赢下半决赛，晋级决赛。'
        if not final:
            detail+=following or '下一轮对阵及时间待赛事方确认。'
        emit(league,label+' · '+stage_name,detail,date,key(league,date,[a,b]),g['url'],
             score=dict(teams=[a,b],wins=[x,y],round=g['block']),unlimited=True)

    if s['parser']=='gol':
        league=s['league']
        games=list(games_of_legends(body,s['eventName']))
        if not games:raise ValueError('暂无可核查赛果或页面结构变更')
        report.update(parsed=len(games),rawCount=len(games))
        table=defaultdict(lambda:[0,0])
        latest=None
        for g in games:
            day=dt.date.fromisoformat(g['date'])
            age=(now.date()-day).days
            if age<0:
                report['future']+=1
                continue
            if g['phase']=='group':
                for i,team in enumerate(g['teams']):
                    table[team][int(g['wins'][i]<g['wins'][1-i])]+=1
                latest=max(latest or day,day)
            if age>=7:
                report['expired']+=1
                continue
            report['recent']+=1
            if g['phase']=='knockout':
                if max(g['wins'])<2:
                    report['warning']='短赛制待核验'
                    continue
                winner=g['teams'][g['wins'].index(max(g['wins']))]
                later=sorted((h for h in games if h['phase']=='knockout' and h['date']>g['date'] and winner in h['teams']),key=lambda h:h['date'])
                follow=None
                if later:
                    follow='随后对阵：'+' 对阵 '.join(later[0]['teams'])+'（'+later[0]['date']+'，数据库未列时刻）。'
                score(g,league,g['date'],follow)
            elif g['phase'] in ('unknown','qualifier'):
                report['warning']='存在阶段不明或入围赛，仅保留核查记录'
        if latest and (now.date()-latest).days<7:
            record=sorted(table.items(),key=lambda p:(-p[1][0],p[1][1],p[0]))
            lines=[f'{team} {w}胜{l}负' for team,(w,l) in record]
            emit(league,s['eventName']+' · 阶段战绩汇总','按该阶段已完赛系列统计，不含淘汰赛。分组及同分顺位以官方积分榜为准。',
                 latest.isoformat(),digest(s['name']+str(record)),s['url'],table=lines,board=s['eventName'])
    else:
        games=riot(body)
        report['rawCount']=body.count('{"__typename":"EventMatch",')
        report['parsed']=len(games)
        future=defaultdict(list)
        for g in sorted(games,key=lambda x:x['when']):
            t=g['when'].astimezone(now.tzinfo)
            if g['state']=='unstarted' and now<t<=now+dt.timedelta(days=14):
                future[g['league']].append((t,g))
        for g in games:
            t=g['when'].astimezone(now.tzinfo)
            if not (g.get('wins') and now-dt.timedelta(days=7)<t<=now):continue
            report['recent']+=1
            if g['phase']!='knockout':continue
            winner=g['teams'][g['wins'].index(max(g['wins']))]
            follow=next(('下一场已排定：'+at.strftime('%m-%d %H:%M')+' 北京时间，'+' 对阵 '.join(h['teams'])+'。'
                         for at,h in future[g['league']] if winner in h['teams'] and h['phase']=='knockout'),None)
            score(g,g['league'],t.date().isoformat(),follow)
        for league,agenda in future.items():
            lines=[at.strftime('%m-%d %H:%M')+'　'+' vs '.join(g['teams'])+' · '+g['block'] for at,g in agenda]
            report['recent']+=len(agenda)
            emit(league,LEAGUES[league]['label']+' · 未来两周赛程','官方赛程快照，以下均为北京时间。',now.date().isoformat(),
                 digest(league+str(lines)),RIOT,table=lines,board=league+'agenda',snapshot=True,unlimited=True)
        codes=dict(re.findall(r'"__typename":"Team","id":"(\d+)","code":"([^"]+)"',body))
        seen=set()
        for tour in objects(body,'Tournament'):
            slug=tour.get('slug','')
            league=next((k for k in LEAGUES if slug.startswith(k+'_')),None)
            if not league or slug in seen or not tour.get('standings'):continue
            seen.add(slug)
            report['parsed']+=1
            report['rawCount']+=1
            if not (dt.datetime.fromisoformat(tour['startTime'])<=now<=dt.datetime.fromisoformat(tour['endTime'])+dt.timedelta(days=2)):continue
            pairs=[(item.get('placement'),codes.get(item['team']['id'])) for item in tour['standings']]
            if not all(team and pos and pos>0 for pos,team in pairs):
                report['warning']='官方名次缺少队名或排名'
                continue
            places={team:pos for pos,team in sorted(pairs)}
            report['recent']+=1
            emit(league,LEAGUES[league]['label']+' · 官方排名','名次来自官方赛事页，本表不自行推断出线名额。',now.date().isoformat(),
                 digest(slug+str(places)),RIOT,table=[f'{rank}　{team}' for team,rank in places.items()],places=places,board=slug,snapshot=True)
        report['otherLeaguesOrUnverified']=max(0,report['rawCount']-report['parsed'])
        report['invalid']=report['otherLeaguesOrUnverified']
        report['expired']=max(0,report['parsed']-report['recent'])
        if not report['parsed']:
            raise ValueError('页面未提供关注赛事数据')
        if not games:report['warning']='官方快照未列目标赛事对阵，另查赛果数据库'
    report['state']='已核查' if report['recent'] else '无近期赛事记录'
    return rows,report
