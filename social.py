"""Public profile adapters. No cookies, session emulation or private API."""
import datetime as dt
import html
import xml.etree.ElementTree as ET
import json
import re
from urllib.parse import urlsplit
from editor import digest

NEWS=re.compile('发布|上线|发售|预订|预售|定档|开播|官宣|展会|活动|公告|演唱会|上映|比赛|声明|澄清|回应|签约|出货|宣布|开售|联名|通告|更新|发布会|新作|展览|预告|launch|announce',re.I)

def accepts(config,text):
    mode=config['mode']
    if mode=='A':return True
    if mode=='B':return any(w.strip() and w.casefold() in text.casefold() for w in config['keywords'])
    if mode=='C':return bool(NEWS.search(text))
    raise ValueError('订阅模式错误')

def weibo(config,page):
    if re.search(r'Sina Visitor System|passport\.weibo\.com/visitor|登录后查看|安全验证',page,re.I):
        raise ValueError('微博访客验证或需登录')
    def visit(v):
        if isinstance(v,list):
            for child in v:yield from visit(child)
        if isinstance(v,dict):
            if v.get('@type')=='SocialMediaPosting':
                yield v
            for k in ('@graph','itemListElement','item','mainEntity','hasPart'):
                if k in v:yield from visit(v[k])
    for raw in re.findall(r'<script[^>]+type=["\']application/ld\+json["\'][^>]*>(.*?)</script>',page,re.S|re.I):
        for a in visit(json.loads(raw)):
            address=a.get('url','')
            parsed=urlsplit(address)
            if parsed.scheme!='https' or parsed.hostname not in ('weibo.com','www.weibo.com'):continue
            m=re.fullmatch('/'+re.escape(config['account'])+r'/([a-zA-Z0-9]+)/?',parsed.path)
            if not m:continue
            author=a.get('author') or {}
            text=html.unescape(re.sub('<[^>]+>',' ',a.get('articleBody') or a.get('text') or ''))
            yield dict(id=m[1],name=author.get('name') or config.get('name') or config['account'],
                       text=' '.join(text.split()),published=a['datePublished'],
                       url='https://weibo.com'+parsed.path,media=bool(a.get('image') or a.get('video')))

def youtube(config,page):
    feed=ET.fromstring(page)
    if feed.findtext('{*}channelId') not in (config['account'],config['account'].removeprefix('UC')):raise ValueError('频道 ID 不一致')
    for entry in feed.findall('{*}entry'):
        vid=entry.findtext('{*}videoId','')
        if not re.fullmatch('[a-zA-Z0-9_-]{11}',vid) or entry.findtext('{*}channelId')!=config['account']:continue
        short=entry.find('{*}link').get('href','').endswith('/shorts/'+vid)
        yield dict(id=vid,name=feed.findtext('{*}title'),text=entry.findtext('{*}title',''),
                   published=entry.findtext('{*}published'),short=short,
                   url='https://www.youtube.com/'+('shorts/' if short else 'watch?v=')+vid)

def video_copy(post):
    kind='短视频' if post['short'] else '视频'
    tags={'attackontitan':'进击的巨人','starwars':'星球大战','marvel':'漫威','spiderman':'蜘蛛侠',
          'batman':'蝙蝠侠','thewalkingdead':'行尸走肉','naruto':'火影忍者','lordoftherings':'指环王'}
    topic=next((v for k,v in tags.items() if '#'+k in post['text'].lower().split()),'')
    price=re.search(r'\$(\d+)\b',post['text'])
    subject=('《'+topic+'》' if topic else '')+('开箱' if '#unboxing' in post['text'].lower() else '')
    if price:subject+='（标题提及 '+price[1]+' 美元）'
    return dict(event=digest('youtube:'+post['id']),author=post['name'],status='个人动态',
                title=post['name']+' 发布'+(subject or '新')+kind,
                summary='博主在 YouTube 分享了'+('开箱' if '#unboxing' in post['text'].lower() else '')+kind+'。视频原标题：'+post['text'].split('#')[0].strip(),
                method='频道订阅')

ADAPTERS={'weibo':weibo,'youtube':youtube}

def collect_account(s,now,get,report):
    if s['platform'] not in ADAPTERS:raise ValueError('尚无对应公开适配器')
    seen=set()
    rows=[]
    report['mode']=s['mode']
    for post in ADAPTERS[s['platform']](s,get(s['url'])):
        report['rawCount']+=1
        when=dt.datetime.fromisoformat(post['published'])
        if not when.tzinfo or when>now:
            report['invalid']+=1
            continue
        report['parsed']+=1
        if post['id'] in seen:continue
        seen.add(post['id'])
        if now-when>=dt.timedelta(days=7):
            report['expired']+=1
            continue
        if not accepts(s,post['text']):continue
        at=when.astimezone(now.tzinfo)
        if s['platform']=='youtube':
            rows.append(dict(source=s['name'],category=s['category'],url=post['url'],date=at.date().isoformat(),
                             published=at.isoformat(),at=now.isoformat(),tier='personal',
                             image='https://i.ytimg.com/vi/'+post['id']+'/hqdefault.jpg',prepared=video_copy(post)))
            continue
        text=post['text']
        # Keep opinions attributed. Extract a complete short sentence when available.
        sentences=[x.strip() for x in re.split(r'(?<=[。！？])',text) if x.strip()]
        sentence=next((x for x in sentences if NEWS.search(x)),sentences[0] if sentences else '')
        tags=re.findall(r'#([^#]{1,32})#',text)
        subject='围绕「'+tags[0]+'」' if tags else ''
        summary='博主'+subject+'分享了个人动态。'
        if sentence and re.search('[一-龥]',sentence):
            summary+=' 原帖摘录：'+sentence[:95]+('…' if len(sentence)>95 else '')
        elif sentence:summary+=' 原帖为外文，请查看原文。'
        if post['media']:summary+=' 图片或视频见原帖。'
        rows.append(dict(source=s['name'],category=s['category'],url=post['url'],date=at.date().isoformat(),
                         published=at.isoformat(),at=now.isoformat(),tier='personal',
                         prepared=dict(event=digest(s['name']+':'+post['id']),author=post['name'],
                                       status='个人动态',title=post['name']+' · '+at.strftime('%m 月 %d 日 %H:%M')+' 动态',
                                       summary=summary,method='原帖摘录')))
    if not report['parsed']:raise ValueError('公开页面没有可验证的原帖与发布时间')
    report.update(recent=len(rows),state='仅核查公开页',warning='仅核查公开可见的原帖，无法确认完整时间线')
    if s['platform']=='youtube':
        report.update(state='已核查频道',warning='仅覆盖 YouTube 订阅源中的公开视频和 Shorts')
    return rows,report
