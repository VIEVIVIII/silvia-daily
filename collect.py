"""Silvia Daily • standard library RSS collector. All issue times in UTC+8."""
import concurrent.futures as futures
import datetime as dt
import email.utils
import gzip
import hashlib
import html
import json
import re
import urllib.parse as url
import urllib.request as http
import xml.etree.ElementTree as ET
from pathlib import Path

TZ = dt.timezone(dt.timedelta(hours=8))
DB = Path(__file__).parent / 'docs/news.json'
feeds = [
    ('BBC 中文', 'https://feeds.bbci.co.uk/zhongwen/trad/rss.xml', '世界'),
    ('联合国新闻', 'https://news.un.org/feed/subscribe/zh/news/all/rss.xml', '世界'),
    ('德国之声', 'https://rss.dw.com/rdf/rss-chi-all', '世界'),
    ('IT之家', 'https://www.ithome.com/rss/', ''),
    ('少数派', 'https://sspai.com/feed', ''),
    ('OpenAI', 'https://openai.com/news/rss.xml', '人工智能'),
    ('LEGO · Brickset', 'https://brickset.com/feed', ''),
    ('Anime News Network', 'https://www.animenewsnetwork.com/all/rss.xml?ann-edition=us', ''),
    ('Soompi', 'https://www.soompi.com/feed', ''),
    ('Hypebeast', 'https://hypebeast.com/zh/feed', ''),
    ('Jedi News','https://www.jedinews.com/feed/',''),
    ('SuperHeroHype','https://www.superherohype.com/feed',''),
    ('Toyark', 'https://news.toyark.com/feed', ''),
]
queries = {
    '收藏':'"Hot Toys" OR INART OR ROCKETOYS',
    '联名':'(漫威 OR 星球大战 OR 火影忍者 OR 咒术回战 OR 指环王 OR 蜘蛛侠 OR X-Men) (联名 OR 乐高 OR 周边)',
    '银幕':'(漫威 OR 星球大战 OR 沙丘 OR "基地" OR 指环王 OR 蜘蛛侠 OR X-Men) (定档 OR 预告 OR 续订 OR 开拍)',
    '漫画':'(集英社 OR 少年Jump OR Jump+ OR ヤングジャンプ) (新连载 OR 动画化 OR 完结 OR 休刊 OR 剧场版 OR 复刊 OR 续季)',
    '音乐':'"King Gnu" OR "NCT 127" OR aespa OR "Kendrick Lamar" OR "Kanye West" OR Drake',
    '人工智能':'(AI OR 人工智能) (建筑设计 OR 三维建模 OR 视频生成 OR 图像生成)',
    '电竞':'Chovy OR "Gen.G" 英雄联盟',
    '世界':'(中国 OR 美国) (灾害 OR 政策 OR 民生 OR 公共卫生 OR 地震)',
}
for section, query in queries.items():
    feeds.append(('Google 新闻', 'https://news.google.com/rss/search?' + url.urlencode(
        dict(q=query+' when:7d', hl='zh-CN', gl='CN', ceid='CN:zh-Hans')), section))

def classify(title, hint):
    def has(pattern):
        return re.search(pattern, title, re.I)
    if has('剧透|劇透|情报图|結局解析|spoiler|剧情|第[0-9]+[話话]'):
        return
    if hint == '世界':
        return hint
    if has(r'hot\s*toys|inart\b|rocke(?:t\s*)?toys|香港玩具品牌'):
        return '收藏'
    if has(r'chovy|gen\.g\b|郑志勋|鄭志勳'):
        return '电竞'
    if has(r'king gnu|nct\s*127|aespa|kendrick lamar|kanye west|坎耶|德雷克|\bdrake\b') and has('演唱|巡演|专辑|单曲|音乐|新歌|舞台|回归|演出|音樂|專輯|concert|tour|album|single|music|comeback|release|mv'):
        return '音乐'
    if hint == '漫画' or has('集英社|ジャンプ|少年jump|shonen jump|shueisha'):
        if has('连载|連載|动画化|動畫化|完结|完結|休刊|复刊|復刊|剧场版|劇場版|第.{1,3}季|续季|anime|manga|hiatus|season'):
            return '漫画'
    if has(r'star wars|星球大战|星球大戰|星際大戰|漫威|marvel|x-men|蜘蛛[侠俠]|spider.man|指[环環]王|魔戒|lord of the rings|火影|naruto|咒[术術]回[战戰]|jujutsu|沙丘|\bdune\b|《基地》|foundation'):
        if has('lego|乐高|樂高|联名|联动|聯名|周边|周邊|衍生|合作|手办|模型|figure|collab'):
            return '联名'
        if has('电影|電影|预告|預告|开拍|定档|续订|上映|剧集|导演|制作|选角|拍摄|季|trailer|film|cast|season|series'):
            return '银幕'
    if hint == 'OpenAI' or has(r'\bai\b|大模型|生成式|人工智能|chatgpt|openai|claude|gemini|deepseek|midjourney|文生|智能体|视频生成|图像生成|三维建模'):
        return '人工智能'

def clean(s):
    return ' '.join(html.unescape(re.sub('<[^>]*>', ' ', html.unescape(s))).split())

def read(feed, now):
    name, address, hint = feed
    req = http.Request(address, headers={'User-Agent':'SilviaDaily/1.0 RSS Reader'})
    with http.urlopen(req, timeout=12) as response:
        raw = response.read(5000000)
    if raw.startswith(b'\x1f\x8b'):
        raw=gzip.decompress(raw)
    if b'<!ENTITY' in raw.upper():
        raise ValueError('entity')
    root = ET.fromstring(raw)
    for el in root.iter():
        el.tag = el.tag.split('}')[-1]
    entries = root.findall('.//item') + root.findall('.//entry')
    if not entries:
        raise ValueError('empty')
    items = []
    for entry in entries[:100]:
        def field(key):
            return (entry.findtext(key) or '').strip()
        try:
            stamp = field('pubDate') or field('published') or field('date') or field('updated')
            try:
                date = email.utils.parsedate_to_datetime(stamp)
            except ValueError:
                date = dt.datetime.fromisoformat(stamp)
            if not date.tzinfo or not 0 <= (now-date).total_seconds() <= 604800:
                continue
            link = field('link') or entry.find('link').get('href')
            if url.urlsplit(link).scheme not in ('http','https'):
                continue
            if name == 'Bing':
                link = url.parse_qs(url.urlsplit(link).query).get('url',[''])[0]
                if not link.startswith('https://') or not url.urlsplit(link).hostname:
                    continue
            google = name == 'Google 新闻'
            source = field('source') or name if google else name
            if name == 'Bing':
                source = field('Source') or url.urlsplit(link).hostname
            title = clean(field('title')).removesuffix(' - '+source)
            if source in ('微博','抖音','百度贴吧') or re.search('粉称|帅炸|上座率|柯南|皮肤宣传|情侣装', title):
                continue
            if hint=='世界' and not re.search('美国|美國|中国|中國|战争|戰爭|袭击|停火|冲突|衝突|灾|災|死|伤|選舉|选举|聯合國|联合国|难民|難民|法院|调查|調查|政府|制裁|经济|經濟|法案|疫情|教育|醫療|医疗|危机|危機|和平|人权|人權|[5-9]级地震',title):
                continue
            if (google or name=='Bing') and hint=='世界' and not re.search('美国|中国',title):
                continue
            cat = classify(title, 'OpenAI' if name=='OpenAI' else hint)
            if cat=='人工智能' and name!='OpenAI' and not re.search('生成|设计|工具|模型|图像|智能体|建模|视频|发布|开源|上线|推出|训练|推理|算力|算法|架构|渲染|建筑',title):
                continue
            if not cat or not title or ((google or name=='Bing') and hint!=cat):
                continue
            desc = clean(field('description') or field('summary'))
            if google or cat == '漫画' or len(re.findall('[一-龥]',desc)) < 8 or title.startswith(desc):
                desc = ''
            desc = re.split(r'(?<=[。！？])', desc)[0]
            if len(desc)>110:
                desc = desc[:110]+'…'
            items.append(dict(title=title, url=link, source=source, via=google,
                              date=date.astimezone(TZ).isoformat(), category=cat, summary=desc))
        except (TypeError, ValueError, AttributeError):
            continue
    return items

def keys(a):
    link = url.urlsplit(a['url'])
    title = re.sub(r'[\W_]', '', a['title'].lower())
    # Use the announced work for duplicate film announcements, but keep dated updates.
    match = re.search('《([^》]+)》.{0,5}剧场版', a['title'])
    if a['category']=='漫画' and match and re.search('确定制作|宣布|制作决定',a['title']):
        title='剧场版制作'+match[1]
    return [hashlib.sha256(x.encode()).hexdigest()[:24] for x in
            [link.netloc+link.path.rstrip('/')+'?'+url.urlencode([(k,v) for k,v in url.parse_qsl(link.query) if not k.startswith('utm_')]), title]]

def update(db, now, articles, failures):
    slot = now - dt.timedelta(hours=8)
    issue = slot.strftime('%Y-%m-%d') + ('-pm' if slot.hour>=12 else '-am')
    issues = db.setdefault('issues', [])
    known = set(db.get('seen',{}))
    current = next((i for i in issues if i['id']==issue), None)
    rows = current['items'] if current else []
    def rank(a):
        text=a['title']
        priority=bool(re.search('建筑|建模|三维|图像生成|视频生成|新模型|生成式|设计工具|人工智能工具|3D|预售|出货|发售',text,re.I))
        return priority, not a['via'], a['date']
    for a in sorted(articles,key=rank, reverse=True):
        akeys = keys(a)
        if known.intersection(akeys) or len(rows)>=24:
            continue
        if sum(b['category']==a['category'] for b in rows)>= (6 if a['category']=='世界' else 3):
            continue
        if sum(b['source']==a['source'] and b['category']==a['category'] for b in rows)>=2:
            continue
        rows.append(a)
        known.update(akeys)
        for k in akeys:
            db.setdefault('seen',{})[k]=now.date().isoformat()
    if rows and not current:
        rows.sort(key=lambda a: (a['category']=='世界', bool(a['summary']), a['date']),reverse=True)
        issues.insert(0,dict(id=issue,items=rows))
    db['issues']=issues[:180]
    db['seen']={k:v for k,v in db.get('seen',{}).items() if v >= (now.date()-dt.timedelta(days=15)).isoformat()}
    db.update(checked=now.isoformat(), failed=failures, total=len(feeds), slot=issue, empty=not rows)
    return db

def collect_source(feed, now):
    name, _, hint = feed
    try:
        return read(feed, now), False
    except Exception as exc:
        if name != 'Google 新闻':
            raise
        print(name, hint, str(exc)[:90], 'trying Bing RSS')
        query = {
            '收藏':'"Hot Toys" OR INART OR ROCKETOYS',
            '联名':'"LEGO Marvel" OR "LEGO Star Wars"',
            '银幕':'"Marvel Studios" OR "Star Wars" trailer',
            '电竞':'Chovy OR "Gen.G"',
            '音乐':'aespa OR "King Gnu" OR "NCT 127" OR "Kendrick Lamar" OR Drake OR "Kanye West"',
            '漫画':'"Shonen Jump" manga',
        }.get(hint,queries[hint])
        address='https://www.bing.com/news/search?'+url.urlencode(dict(q=query,format='rss'))
        return read(('Bing',address,hint),now), True

def main():
    now=dt.datetime.now(TZ)
    articles, failures=[], []
    backups=[]
    with futures.ThreadPoolExecutor(6) as pool:
        jobs=[(pool.submit(collect_source,f,now),f) for f in feeds]
        for job,(name,_,hint) in jobs:
            label=name+' '+hint
            try:
                batch,backup=job.result()
                if backup:
                    backups.append(hint)
                    print('Bing RSS',hint,len(batch))
                articles.extend(batch)
                print(label,len(batch),batch[0]['title'][:55] if batch else '')
            except Exception as exc:
                failures.append(label.strip())
                print(label,str(exc)[:100])
    db=update(json.loads(DB.read_text('utf8')) if DB.exists() else {},now,articles,failures)
    db['backups']=backups
    DB.parent.mkdir(exist_ok=True)
    tmp=DB.with_suffix('.tmp')
    tmp.write_text(json.dumps(db,ensure_ascii=False,indent=1),'utf8')
    tmp.replace(DB)
    print('feeds failed',len(failures),'issues',len(db['issues']))
    if len(failures)==len(feeds):
        raise SystemExit(1)

if __name__=='__main__':
    main()

