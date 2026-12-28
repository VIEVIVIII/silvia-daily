import datetime as dt
import json
import re
import time
from pathlib import Path

BASE='https://www.livenation.cn'
ARTISTS=json.loads(Path(__file__).with_name('foreign_artists.json').read_text('utf8'))
CITIES=dict(zip('Shanghai Beijing Shenzhen Guangzhou Chengdu Wuhan Hangzhou Nanjing Chongqing Tianjin Suzhou Qingdao Changsha Xiamen Foshan Ningbo Xian Kunming Dalian Fuzhou Zhuhai'.split(),
                '上海 北京 深圳 广州 成都 武汉 杭州 南京 重庆 天津 苏州 青岛 长沙 厦门 佛山 宁波 西安 昆明 大连 福州 珠海'.split()))
PATH=r'/event/[a-zA-Z0-9%_-]+-tickets-edp[0-9]+'

def field(body,key):
    text=''.join(json.JSONDecoder().raw_decode(part)[0] for part in body.split('self.__next_f.push([1,')[1:])
    return json.JSONDecoder().raw_decode(text.split('"'+key+'":',1)[1])[0]

def plan(event,today):
    venue=event['venue']
    city=CITIES.get(venue['city'])
    day=dt.date.fromisoformat(event['eventDate'][:10])
    if not city or venue['country']!='China' or day<=today or event['isDeleted'] or event['isInternational']:return
    if re.search('取消|延期|cancelled|canceled|postponed',event['name']+str(event['tickets']),re.I):return
    for person in event['lineup']:
        if person.get('isPrimary') and str(person['id']) in ARTISTS:
            artist=ARTISTS[str(person['id'])]['name']
            if artist.casefold()==person['name'].casefold():
                return dict(artist=artist,city=city,venue=venue['name'],day=day.isoformat())

def calendar(source,now,get,report):
    todo=list(dict.fromkeys(re.findall('href="('+PATH+')"',get(source['url']))))
    if not todo:raise ValueError('未找到可核查的演出链接')
    plans={}
    failed=0
    pending=set()
    deadline=time.monotonic()+110
    for path in todo:
        if report['rawCount']>=24 or time.monotonic()>deadline:break
        report['rawCount']+=1
        try:
            body=get(BASE+path)
            event=field(body,'event')
            if not path.endswith('edp'+str(event['id'])):raise ValueError()
            for alt in field(body,'alternativeDates') if 'alternativeDates' in body else []:
                other=alt['url']
                if re.fullmatch(PATH,other) and other not in todo:todo.append(other)
            item=plan(event,now.date())
            for person in event['lineup']:
                if person.get('isPrimary') and str(person['id']) not in ARTISTS:pending.add(person['name'])
            if item:plans[event['id']]=dict(item,url=BASE+path)
            report['parsed']+=1
        except Exception:
            failed+=1
    if not report['parsed']:raise ValueError('演出详情未能核查')
    if failed or len(todo)>report['rawCount']:report['warning']='部分场次未能核查'
    report.update(plans=sorted(plans.values(),key=lambda x:x['day']),pending=sorted(pending),state='已核查演出日程')
    return [],report
