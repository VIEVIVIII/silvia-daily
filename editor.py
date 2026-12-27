"""Conservative Chinese copy desk. No title passthrough and no automatic body clipping."""
import hashlib
import json
import re
from pathlib import Path

REVIEWED=json.loads(Path(__file__).with_name('reviewed.json').read_text('utf8'))
OFF='官方发布'
MEDIA='媒体报道'
UNVERIFIED='尚未确认'
ALIASES={
    '蜘蛛侠':r'spider[- ]?man|蜘蛛侠','X-Men':r'x-men|x战警',
    '星球大战':r'star wars|星球大战','指环王':r'lord of the rings|rings of power|指环王',
    '沙丘':r'\bdune\b|沙丘','基地':r'\bfoundation\b|《基地》',
    '火影忍者':r'naruto|火影忍者','咒术回战':r'jujutsu kaisen|呪術廻戦|咒术回战',
    '漫威':r'marvel|漫威|avengers','Gen.G':r'gen\.?g\b|젠지','Chovy':r'chovy|郑志勋|쵸비',
    'King Gnu':r'King Gnu','aespa':r'aespa','NCT 127':r'NCT\s*127','Kendrick Lamar':r'Kendrick Lamar',
    'Kanye West':r'Kanye West','Drake':r'\bDrake\b','Hot Toys':r'hot\s*toys','INART':r'\binart\b','ROCKETOYS':r'rocke(?:t\s*)?toys',
}
def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()[:24]

def norm(text):
    return re.sub(r'[\W_]+','',text.casefold())

def found(text,options):
    return next((name for name in options if re.search(ALIASES[name],text,re.I)),'')

def fact_fields(text):
    fields={}
    patterns={
        '产品编号':r'(?:SKU|Item No\.?|编号|品番|商品番号)\s*[:：#]?\s*([A-Z\d-]{4,20})\b',
        '售价':r'(?:price|priced at|售价|定价|販売価格|価格)\s*[:：]?\s*((?:US\$|USD|HK\$|RMB|¥|￥|£|€|\$)\s*[\d,.]+|[\d,]+(?:円|元))',
        '发售日期':r'(?:release date|发售日|開售日|発売日)\s*[:：]?\s*(\d{4}[年./-]\d{1,2}[月./-]\d{1,2}日?)',
        '开放预订':r'(?:pre-orders? (?:open|start)|预售开始|预订开始|予約開始)\s*[:：]?\s*(\d{4}[年./-]\d{1,2}[月./-]\d{1,2}日?(?:\s+\d\d?:\d\d)?)',
        '演出地点':r'(?:会場|演出地点|venue)\s*[:：]\s*([一-龥ァ-ヺA-Za-z0-9· ]{2,36})(?=[\n，。|;；]|$)',
    }
    for k,p in patterns.items():
        m=re.search(p,text,re.I)
        if m:fields[k]=m[1].strip()
    return fields

def rules(r):
    t,d,c,n=r['raw'],r['detail'],r['category'],r['source'].split(' ·')[0]
    check=lambda p:re.search(p,t,re.I)
    facts=fact_fields(t+'\n'+d) if c in ('音乐','收藏','联名','银幕') else {}
    def story(key,title,summary):
        return dict(event=key,title=title,summary=summary,facts=facts)
    if c=='漫画':
        # Extract only work, milestone, season and date, never narrative content.
        work=check(r'『([^『』]{1,42})』|《([^《》]{1,42})》')
        name=next(filter(None,work.groups())) if work else ''
        if check('Akane-banashi|あかね噺'):name='朱音落语'
        if name=='SAKAMOTO DAYS':name='坂本日常'
        if not name or check('第\\d+話|最終話|記念展|プレゼント|おさらい|周年|フェア|インタビュー'):return
        if n=='Anime News Network' and not check('Akane-banashi|Shonen Jump|Shueisha'):return
        season=check(r'第\s*(\d+)期|season\s*(\d+)')
        date=check(r'\d{4}年\d+月\d+日')
        if season and check('放送開始|播出|season'):
            num=next(filter(None,season.groups()))
            if date:facts['开播日']=date[0]
            if not date and not check('promo video|预告'):return
            return story('season'+name+num+('schedule'+date[0] if date else 'promo'+r['date']),f'《{name}》动画第 {num} 季公布播出信息' if date else f'《{name}》第 {num} 季发布动画预告',
                         f'{n} 公布的开播日期为{date[0]}。'+('播放平台包括东京电视台系列频道。' if 'テレ東系列' in t else '播出安排包括朝日电视台系列频道。' if 'テレビ朝日系' in t else '') if date else f'{n} 报道了这部动画新一季的宣传片。')
        for rx,event in [('新連載|新连载','开始连载'),('連載再開|复刊','恢复连载'),('休載|休刊','暂停连载'),('完結決定|連載終了','公布完结安排'),('劇場版制作決定','确认制作剧场版'),('アニメ化決定','确认动画化')]:
            if check(rx):
                return story(name+event+(date[0] if date else ''),f'《{name}》{event}',f'{n} 公布《{name}》的出版或改编安排，作品将{event}。'.replace('作品将确认','作品确认'))
    if c=='人工智能':
        model=check(r'\b(?:GPT[-‑][\w.‑-]+(?: Cyber| Astra| Pro| Mini)?|Claude [\w.-]+ [\d.]+|Gemini [\d.]+(?: Pro| Flash)?|Blender [\d.]+|EmbeddingGemma|DeepSeek[- ]\w+|Qwen[\d.]+)\b')
        if model and check(r'^introducing\b|^announcing\b|^launching\b|正式发布|正式推出|^[\w. -]+ release$') and not check('预计|或将|未发布|预告'):
            m=model[0]
            focus=next((zh for rx,zh in [('cybersecurity','网络安全'),('biomed','生物医学'),('video|视频','视频生成'),('image generation|图像生成','图像生成'),('3d modeling|三维建模','三维建模'),('coding|代码','编程')] if re.search(rx,t+' '+d,re.I)),'')
            return story('release'+m,f'{m} 发布'+('，面向'+focus if focus else ''),f'{n} 介绍了 {m}。'+('公告提到该模型用于网络安全研究，目前提供早期访问。' if 'early access' in d.lower() and focus=='网络安全' else '此次介绍涉及'+focus+'。' if focus else ''))
        if check('tutorial|教程') and re.search('image|video|3D|渲染|建模',t,re.I) and r['tier']=='official':
            medium='视频' if check('video|视频') else '图像' if check('image|图像') else '三维设计'
            return story(n+norm(t),n+' 发布'+medium+'操作教程',f'{n} 通过官方频道演示了{medium}的制作方法。')
    if c in ('银幕','联名','收藏'):
        ip=found(t,list(ALIASES)[:9])
        brand=found(t+' '+n,['Hot Toys','INART','ROCKETOYS'])
        number=check(r'\b(\d{5,6})\b')
        if ip and number and check('lego|乐高') and check('reveal|launch|official images|公布|发布|发售'):
            facts['产品编号']=number[1]
            return story('lego-'+number[1],f'乐高{ip}系列公布 {number[1]} 号套装',f'{n} 介绍了这款{ip}主题套装。'+('报道附有产品图。' if check('official images') else ''))
        if brand and '产品编号' in facts and check('pre-order|预售|shipping|出货|figure'):
            action='预售' if check('pre-order|预售') else '出货' if check('shipping|出货') else '展示'
            return story(brand+facts['产品编号']+action,brand+' '+facts['产品编号']+' 发布'+action+'信息',n+' 公布了该款'+ip+'人偶的'+action+'安排。')
        if ip and c=='银幕':
            subject=check(r'(?:Dune: Part (?:Three|Two)|Avengers: Doomsday|Spider-Man: Brand New Day|The Lord of the Rings: The Rings of Power|Foundation Season \d+)')
            work=subject[0] if subject else ''
            if not work:
                named=check(r'《([^》]{2,45})》|^([A-Za-z0-9: .-]{4,55})\s*\|\s*Official')
                if named:work=next(filter(None,named.groups())).strip()
            if not work:return
            work={'Dune: Part Three':'沙丘 3','Avengers: Doomsday':'复仇者联盟：毁灭日'}.get(work,work)
            if check('now playing in theaters|now playing in cinemas|正在上映') and r['tier']=='official':
                return story(work+'theaters',f'《{work}》公布院线上映消息',f'{n} 在影片宣传中标明该片已在影院上映。各地档期以当地院线为准。')
            if check('trailer|teaser|预告') and not check('reaction|breakdown|解析'):
                return story(work+'trailer'+r['date']+(check(r'(?:trailer|teaser) #?\d+')[0] if check(r'(?:trailer|teaser) #?\d+') else ''),f'《{work}》公布新预告',f'{n} 发布了《{work}》的'+('先导预告。' if check('teaser') else '预告片信息。'))
    if c=='音乐':
        artist=found(t+' '+n,list(ALIASES)[11:17])
        track=check(r"['‘《『“]([^’'》』”]{1,45})[’'》』”]")
        if artist and track and check(r'\bM/V\b|official music video|正式版MV') and not check('teaser|behind|reaction|making|shorts'):
            return story(artist+track[1]+'mv',artist+' 发布《'+track[1]+'》音乐录像',f'{n} 公布了这首歌的正式音乐录像。')
        if artist and check('tour|巡演|演唱会') and ('演出地点' in facts or '开放预订' in facts):
            return story(artist+str(facts),artist+' 公布巡演安排',artist+' 的巡演公告列出'+ '、'.join(k+'为'+v for k,v in facts.items())+'。')
    if c=='电竞' and check(r'Chovy|Gen\.G|쵸비|젠지'):
        event=check(r'\b(?:LCK|MSI|Worlds)\b')
        if event and check('highlights|하이라이트|决赛|总决赛|finals') and check(r'\bvs\.?\s'):
            teams=check(r'([a-z0-9.]{2,12})\s+vs\.?\s+([a-z0-9.]{2,12})')
            if teams:
                match=teams[1]+' 对阵 '+teams[2]
                return story(match+event[0]+r['date'],event[0]+' 赛事更新：'+match,n+' 公布了这场比赛的'+('集锦。' if check('highlights|하이라이트') else '决赛信息。'))
    if c=='人工智能' and 'AI 眼镜' in t and '网上零售额' in t:
        m=re.search(r'(\d+) 月至 (\d+) 月.{0,32}智能穿戴产品网上零售额同比增长 ([\d.]+%)，.{0,25}AI 眼镜增长 ([\d.]+%)',d)
        if m and '商务部' in d:
            return story('wearables'+r['date'][:4]+m[1]+'to'+m[2],f'中国 {m[1]} 至 {m[2]} 月 AI 眼镜网上零售额同比增长 {m[4]}',
                         f'据{n}转述的商务部监测数据，同期重点平台智能穿戴产品整体网上零售额增长 {m[3]}，AI 眼镜增幅为 {m[4]}。')
    if c=='世界':
        profits=re.search(r'中国(\d+)月工业企业利润增速降至([\d.]+%)，远低于(\d+)月的([\d.]+%)',d)
        if profits and '工业利润' in t:
            return story('cnprofits'+r['date'][:4]+profits[1],f'中国 {profits[1]} 月工业企业利润增速放缓至 {profits[2]}',
                         f'据{n}报道，{profits[3]} 月增速为 {profits[4]}，到 {profits[1]} 月回落至 {profits[2]}。')
        quake=check(r'^(.{2,10})发生(\d(?:\.\d)?)级地震')
        if quake and '震源深度' in d and float(quake[2])>=5:
            depth=re.search(r'震源深度\s*(\d+)\s*(千米|公里)',d)
            if depth:
                return story(quake[1]+r['date']+quake[2],quake[1]+'发生地震，震级为 '+quake[2]+' 级',f'{n}报道，震源深度为 {depth[1]} 公里。')
        appeal=check(r'^联合国呼吁筹集([\d.]+亿美元) 向(.+?)(\d+万人)提供援助')
        if appeal:
            return story(norm(t),f'联合国为{appeal[2]}寻求{appeal[1]}援助资金',f'联合国计划向{appeal[2]}的{appeal[3]}提供援助，筹款目标为{appeal[1]}。')
        m=re.search(r'([\u4e00-\u9fff]{2,10})(?:发生|發生)(\d(?:\.\d)?)级地震',t)
        if m and float(m[2])>=5:
            return story(m[1]+r['date']+m[2],m[1]+'出现地震，震级为 '+m[2]+' 级',f'据{n}报道，地震发生在{m[1]}，报道所列震级为 {m[2]} 级。')
        # Attribution + independently selected complete subject/action clauses.
        speaker=re.search(r'(联合国秘书长|联合国儿童基金会|联合国安理会|世界卫生组织|联合国难民署|联合国人权高专|联合国大会|中国外交部|美国国务院|美国政府|联合国|世卫组织|安理会)',t)
        action=re.search(r'(呼吁|敦促|警告|谴责|通过|宣布|要求|批准|任命|建议|审议|决定)([^，。！：；？]{4,32})$',t)
        if speaker and action and speaker.end()<=action.start() and not re.search('否认|未能|没有|未获|能否|拟|拒绝|考虑|预计|计划|或将|可能|尚未|反对|不再|否决',t):
            if t[:action.start()]!=speaker[1] or ' ' in action[2] or not d:return
            topic=next((v for v in ['乌克兰','加沙','美国','中国','苏丹','难民','停火','气候','网络犯罪','人道主义','秘书长','援助','教育','卫生','和平'] if v in t),None)
            if not topic:return
            if action[1]=='建议' and action[2].startswith('任命'):return
            verb={'呼吁':'提出呼吁','警告':'发出警告','谴责':'表示谴责','要求':'提出要求','敦促':'敦促采取行动'}.get(action[1])
            if not verb:return
            return story(speaker[1]+action[0],speaker[1]+'就'+topic+'问题'+verb,f'据{n}报道，{speaker[1]}提出的具体内容是'+action[2]+'。')
    return None

def edit(r):
    key=digest(r['url']+'|'+r['raw'])
    verified=REVIEWED.get(key)
    if re.search('剧透|ネタバレ|spoilers?|剧情解析|营销|广告合作',r['raw'],re.I):return
    rumor=bool(re.search(r'rumou?r|unconfirmed|leak(?:ed)?\b|reportedly|传闻|网传|爆料|未证实|据传|或将|疑似|消息称',r['raw'],re.I))
    draft=verified or rules(r)
    if not draft or norm(draft['title'])==norm(r['raw']):return
    label=UNVERIFIED if rumor else OFF if r['tier']=='official' else MEDIA
    result=dict(draft)
    if rumor:
        result['facts']={}
        result['title']='待核实｜'+draft['title'].replace('公布','或公布').replace('发布','或发布')
        result['summary']='以下为未获确认的消息，不能视为公告。'+draft['summary']
    result.update(published=r.get('published'),event=digest(r['category']+norm(draft['event'])),category=r['category'],method='编辑编译' if verified else '规则整理',
                  date=r['date'],collected=r['at'],source=r['source'],url=r['url'],status=label,
                  sources=[dict(published=r.get('published'),name=r['source'],image=r.get('image'),url=r['url'],date=r['date'],status=label,collected=r['at'])])
    return result
