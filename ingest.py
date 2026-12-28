"""Allowlisted, anonymous requests only. No cookies, login, or extraction from protected pages."""
import datetime as dt
import email.utils
import gzip
import time
from urllib.error import HTTPError
import html
import json
import re
import urllib.parse as url
import urllib.request as http
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Semaphore

TZ = dt.timezone(dt.timedelta(hours=8))
ROOT = Path(__file__).parent
SOURCES = json.loads((ROOT/'sources.json').read_text('utf8'))
SOURCES+=json.loads((ROOT/'extended.json').read_text('utf8'))
for account in json.loads((ROOT/'social.json').read_text('utf8')):
    if account.get('enabled',True):
        SOURCES.append(dict(account,name=account['platform']+' · '+account.get('label',account['account']),category='Social Watch',tier='personal',parser='social'))
SOURCES.append(dict(name='Live Nation 中国',url='https://www.livenation.cn/',tier='official',category='音乐',parser='concerts'))
from sports import feeds as game_feeds
SOURCES+=game_feeds(dt.datetime.now(TZ).year)
YT = Semaphore(2)
MEDIA = Semaphore(2)

def clean(value):
    return ' '.join(html.unescape(re.sub('<[^>]*>', ' ', value or '')).split())

def host(link):
    return (url.urlsplit(link).hostname or '').removeprefix('www.')

class LocalRedirect(http.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if host(newurl)!=host(req.full_url) or not newurl.startswith('https://'):
            raise ValueError('跨域跳转，需复核')
        return super().redirect_request(req,fp,code,msg,headers,newurl)

def get(link):
    req=http.Request(link,headers={'User-Agent':'SilviaDaily/1.2 RSS reader'})
    with http.build_opener(LocalRedirect).open(req,timeout=12) as r:
        if r.peek(2)[:2]==b'\x1f\x8b':
            stream=gzip.GzipFile(fileobj=r)
        else:
            stream=r
        data=stream.read(5_000_000)
    return data.decode('utf-8-sig')

def entries(s, body):
    kind,base=s['parser'],s['url']
    if kind=='riotnews':
        data=json.loads(body.split('id="__NEXT_DATA__" type="application/json">',1)[1].split('</script>',1)[0])
        def walk(d):
            if isinstance(d,dict):
                if 'publishedAt' in d and 'title' in d:
                    link=(d.get('action') or {}).get('payload',{}).get('url')
                    if link:
                        yield d['publishedAt'],d['title'],(d.get('description') or {}).get('body',''),url.urljoin(base,link)
                for v in d.values():yield from walk(v)
            elif isinstance(d,list):
                for v in d:yield from walk(v)
        yield from walk(data)
    elif kind=='smjp':
        for link,date,title in re.findall(r'<a class="card-news" href="([^"]+)">.*?card-news__date">([\d.]+).*?card-news__title">(.*?)</p>',body,re.S):
            yield dt.datetime.strptime(date,'%Y.%m.%d').date().isoformat(),title,'',url.urljoin(base,link)
    elif kind=='soompi':
        for item in re.findall('<item>(.*?)</item>',body,re.S):
            def part(tag):
                return item.partition('<'+tag+'>')[2].partition('</'+tag+'>')[0].replace('<![CDATA[','').replace(']]>','')
            yield part('pubDate'),part('title'),part('description'),part('link')
    elif kind=='sony':
        data=json.loads(body.split('(',1)[1].rsplit(')',1)[0])
        for a in data['items']['articles']:
            yield a['date'],a['title'],a['article'],'https://www.sonymusic.co.jp/artist/kinggnu/info/'+str(int(a['id']))
    elif kind=='jjk':
        for a in json.loads(body)['items']:
            yield a['date'],a['title'],'',url.urljoin(base,a['url'])
    elif kind=='sq':
        for link,t,d in re.findall(r'<li><a href="([^"]+)">([^<]+)</a>\s*(\d{4}/\d+/\d+)',body):
            yield dt.datetime.strptime(d,'%Y/%m/%d').date().isoformat(),t,'',url.urljoin(base,link)
    elif kind=='yj':
        for block in re.findall(r'<article class="news_box[^"]*">(.*?)</article>',body,re.S):
            m=re.search(r'href="([^"]+)".*?datetime="([\d/]+)".*?</time></span>(.*?)</h3>',block,re.S)
            if m:
                yield dt.datetime.strptime(m[2],'%Y/%m/%d').date().isoformat(),m[3],'',url.urljoin(base,m[1])
    elif kind=='jump':
        for block in re.findall(r'<article class="c-noticeCard">(.*?)</article>',body,re.S):
            date=re.search('datetime="([^"]+)"',block)
            if date:
                yield date[1],block.partition('<h3')[2].partition('>')[2].partition('</h3>')[0],'',base
    elif kind=='aes':
        for d,link,t in re.findall(r'postdate wf">([\d.]+)</span>\s*<a href="([^"]+)">(.*?)</a>',body,re.S):
            yield d,t,'',link
    elif kind=='nct':
        for link,d,t in re.findall(r'<a href="(\./detail.php[^"]+)">[^<]*<div[^>]*></div>.*?<time>([\d.]+).*?<p><span>(.*?)</span>',body,re.S):
            yield d,t,'',url.urljoin(base,link)
    else:
        if '<!ENTITY' in body.upper():
            raise ValueError('XML 实体被拒绝')
        root=ET.fromstring(body)
        for e in root.iter():
            e.tag=e.tag.split('}')[-1]
        if kind=='youtube' and root.findtext('author/uri')!='https://www.youtube.com/channel/'+base.split('=')[-1]:
            raise ValueError('频道编号不符')
        for e in root.findall('.//item')+root.findall('.//entry'):
            def field(k):
                return (e.findtext(k) or '').strip()
            link=field('link') or next((a.get('href','') for a in e.findall('link') if a.get('rel','alternate')=='alternate'),'')
            yield field('published') or field('pubDate') or field('date'),field('title'),field('description') or field('summary') or field('group/description'),link

def parse_date(raw):
    if re.fullmatch(r'\d{4}[.-]\d\d[.-]\d\d',raw):
        return dt.datetime.fromisoformat(raw.replace('.','-')).replace(tzinfo=dt.timezone(dt.timedelta(hours=9)))
    try:
        return dt.datetime.fromisoformat(raw)
    except ValueError:
        return email.utils.parsedate_to_datetime(raw)

def read(s,now):
    report=dict(name=s['name'],tier=s['tier'],category=s['category'],parser=s['parser'],url=s['url'],recent=0,parsed=0,rawCount=0,invalid=0,expired=0,future=0,undatedTime=0)
    rows=[]
    try:
        if s['parser']=='social':
            from social import collect_account
            report['url']=s.get('profile',s['url'])
            if s['platform']=='youtube':
                with YT:return collect_account(s,now,get,report)
            return collect_account(s,now,get,report)
        if s['parser']=='concerts':
            from concerts import calendar
            return calendar(s,now,get,report)
        if s['parser'] in ('riot','gol'):
            from sports import collect_games
            return collect_games(s,now,get,report)
        if s['parser']=='soompi':
            with MEDIA:
                raw=get(s['url'])
        elif s['parser']=='youtube':
            with YT:
                try:
                    raw=get(s['url'])
                except HTTPError as exc:
                    if exc.code!=503:raise
                    delay=exc.headers.get('Retry-After','3')
                    if not delay.isdigit() or int(delay)>8:raise
                    report['retry']='HTTP 503'
                    time.sleep(max(3,int(delay)))
                    raw=get(s['url'])
        else:
            raw=get(s['url'])
        thumbnails={}
        if s['parser']=='youtube':
            for image in re.findall(r'<media:thumbnail url="(https://i[0-9]*\.ytimg\.com/vi/[\w-]{11}/hqdefault\.jpg)"',raw):
                thumbnails[image.split('/')[-2]]=image
        for stamp,title,detail,link in entries(s,raw):
            report['rawCount']+=1
            try:
                date=parse_date(stamp)
                if not (clean(title) and date.tzinfo and link.startswith('https://') and host(link) in [host(s['url']),*s.get('hosts',[])]):
                    raise ValueError('invalid entry')
            except (ValueError,TypeError,OverflowError,AttributeError):
                report['invalid']+=1
                continue
            report['parsed']+=1
            precise=len(stamp)>10
            if date>now:
                report['future']+=1
                continue
            if now-date>=dt.timedelta(days=7):
                report['expired']+=1
                continue
            if not precise:
                report['undatedTime']+=1
            if s['parser']=='aes' and 'TOUR' in title and not detail:
                try:
                    detail=get(link)
                except Exception as exc:
                    report['warning']='详情失败 '+reason(exc)
            video=url.parse_qs(url.urlsplit(link).query).get('v',[link.split('/')[-1]])[0]
            rows.append(dict(published=date.astimezone(TZ).isoformat() if precise else None,image=thumbnails.get(video),source=s['name'],tier=s['tier'],category=s['category'],date=date.date().isoformat(),
                             raw=clean(title)[:400],detail=clean(detail)[:3500],url=link,at=now.isoformat(timespec='minutes')))
        report['recent']=len(rows)
        if not report['parsed']:
            report['error']='无可验证日期和同域链接'
    except Exception as exc:
        report['error']=reason(exc)
        if s['parser']=='social':
            if '跨域跳转' in report['error'] and s['platform']=='weibo':
                report['error']='访客验证或跨域跳转'
            report['error']='未能核查 · '+report['error']
    report['recent']=len(rows)
    report['state']='失败' if report.get('error') else '七日无有效条目' if not rows else '有候选'
    return rows,report

def reason(exc):
    return ('HTTP '+str(exc.code)) if hasattr(exc,'code') else (str(exc) if type(exc)==ValueError else type(exc).__name__)

def fetch(now):
    rows,reports=[],[]
    with ThreadPoolExecutor(8) as pool:
        for batch,log in pool.map(lambda s:read(s,now),SOURCES):
            rows.extend(batch)
            reports.append(log)
            print(log['name'],log.get('error',log['recent']),flush=True)
    return rows,reports
