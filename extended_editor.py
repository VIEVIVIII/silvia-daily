"""Entity matching and event-based Chinese copy for the extended desk."""
from pathlib import Path
import json
import re
import unicodedata
from editor import OFF,MEDIA,UNVERIFIED,digest,norm,edit

ROOT=Path(__file__).parent
ARTISTS=json.loads((ROOT/'artists.json').read_text('utf8'))
ALIASES=sorted([(alias,artist) for artist,names in ARTISTS.items() for alias in {artist,*names} if alias],key=lambda x:-len(x[0]))
ALIASES=[(re.compile(r'(?<![a-z0-9])'+re.escape(alias.replace('’',"'"))+r'(?![a-z0-9])',re.I),artist) for alias,artist in ALIASES]
COPY=json.loads((ROOT/'desk.json').read_text('utf8'))

def prepared(r,p):
    p=dict(p)
    label=p.pop('status',OFF if r['tier']=='official' else MEDIA)
    if not p.get('event') or not p.get('summary'):return
    return dict(**p,category=r['category'],source=r['source'],date=r['date'],collected=r['at'],
                published=r.get('published'),url=r['url'],status=label,
                sources=[dict(name=r['source'],url=r['url'],date=r['date'],published=r.get('published'),
                image=r.get('image'),status=label,collected=r['at'])])

def artist_name(text):
    text=text.replace('’',"'")
    for rx,name in ALIASES:
        if rx.search(text):
            if name in ('KEY','JOY','WINTER','HOWL','KAI','IAN','STELLA','TEN','MARK') and not re.search("SHINee|Red Velvet|aespa|EXO|NCT|Hearts2Hearts|WayV",text,re.I):continue
            return name

def sm(r):
    t=unicodedata.normalize('NFKC',r['raw']).replace('\u200b','')
    n=r['source'].split(' · ')[0]
    official=r['tier']=='official'
    if re.search(r'fanwar|fan war|netizens|malicious speculation|ranking|reputation|most handsome|best dressed|shipping|疑似同款|粉丝互撕',t,re.I):return
    author=artist_name(t) or (artist_name(n) if official else None)
    if n=='SM 公司公告':author='SM Entertainment'
    if not author and official and n in ('SM 新闻室','SMTOWN','SMTOWN 日本'):author='SM Entertainment'
    if not author:return
    def story(kind,title,summary,subject='',status=None):
        if norm(title)==norm(t):return
        return prepared(dict(r,category='SM'),dict(title=title,summary=summary,
            event=digest('sm:'+norm(author+kind+(subject or t))),method='规则整理',
            status=status or (OFF if official else MEDIA)))
    check=lambda pattern:re.search(pattern,t,re.I)
    quoted=check(r"""['"“‘『「]([^'"’”』」\n]{2,55})['"’”』」]""")
    work=quoted[1].strip() if quoted else ''
    who='据 '+n+' 的公开消息' if official else '据 '+n+' 报道'
    if check('rumor|reportedly|alleged|dating|scandal|논란|열애|传闻|争议|stalking|lawsuit|legal action|privacy invasion'):
        if check('denies|refutes|否认|부인'):act='否认相关传闻'
        elif check('takes legal action|提起诉讼|법적 대응'):act='就侵权问题采取法律行动'
        elif check('responds|statement|回应|입장'):act='就争议发布回应'
        elif not official and check('agency|representative|investigation|court') and re.search('statement|agency|court|police',r['detail'],re.I):
            return story('rumor',author+' 相关消息仍待核实',n+' 提及相关事件，尚未获得可核实的官方结论。',status=UNVERIFIED)
        else:return
        return story('response',author+' 相关事件有新回应',who+'，'+author+' 方面'+act+'。',act+r['date'])
    if check(r'rumoured|might|possibly|considering|in talks|may be|report:|expected to|speculat|denies|not confirmed|取消|延期|postpone|cancel|debunk|allegedly'):return
    if check('contract|계약|合约|탈퇴|leaves |withdraws|departure|activities|hiatus'):
        if check('renew[s]? contract|renewal confirmed|재계약 체결'):action='续签合约'
        elif check('contract ends|contract expires|termination|계약 종료'):action='合约结束'
        elif check('leaves |withdraws from|탈퇴'):action='退出组合'
        elif check('goes on hiatus|활동 중단'):action='暂停活动'
        elif check('resumes activities|활동 재개'):action='恢复活动'
        else:return
        return story(action,author+' 公布活动安排变化',who+'，本次变化涉及 '+author+' '+action+'。',r['date'])
    if check('operating profit|영업이익|실적 발표|매출|quarterly results|acquires |partnership|전략적 협업'):
        return story('company','SM Entertainment 更新公司业务信息',who+'，此次消息涉及'+('财务业绩。' if check('profit|실적|매출|영업|results') else '企业合作或并购。'))
    if work and check(r'M/V|music video|\bMV\b|뮤직비디오'):
        action='发布音乐录像预告' if check('teaser|티저') else '公开拍摄花絮' if check('behind|making|비하인드') else '发布音乐录像'
        if check('reaction|challenge|dance practice|cover|remix|shorts'):return
        return story(action,f'{author} 为《{work}》{action}',who+'，这次公开的内容是《'+work+'》的'+action[2:]+'。',work)
    if check('ambassador|brand model|앰버서더|광고 모델|fashion week|photoshoot|패션위크|red carpet|联名|collaboration|콜라보'):
        brand=check(r'(?:ambassador for |with |at |for )([A-Z][A-Za-z0-9& -]{2,30})(?:$|[,.|])')
        kind='品牌代言' if check('ambassador|brand model|앰버서더|광고 모델') else '时装周活动' if check('fashion week|패션위크') else '红毯活动' if check('red carpet') else '拍摄花絮' if check('photoshoot') else '跨界合作'
        return story(kind,author+' 有新的'+kind+'动态',who+'，本次'+kind+'涉及 '+author+(' 和 '+brand[1] if brand else '')+'。')
    if check('concert|fancon|tour|fan meeting|팬미팅|콘서트|투어|公演|ライブ'):
        city=check(r'\bin ([a-zA-Z ]{3,24})(?:$|[」』|,(])')
        kind='演出现场片段' if check(r'@|performance clip|live clip') else '巡演幕后影像' if check('behind') else '演唱会票务信息' if check('ticket|チケット|受付') else '巡演动态'
        loc=city[1].strip().title() if city else ''
        venue=re.search(r'^([A-Za-z]+) Concert Behind',t,re.I)
        if venue and work:
            city_name={'saitama':'埼玉','tokyo':'东京','osaka':'大阪','seoul':'首尔'}.get(venue[1].lower(),venue[1])
            ep=check(r'Ep\.\s*(\d+)')
            suffix='第 '+ep[1]+' 集' if ep else ''
            return story(kind,author+' 公开'+city_name+'站巡演幕后影像',author+' 发布《'+work+'》巡演'+city_name+'站的幕后记录'+suffix+'。',work+kind)
        if not work and not loc:return
        return story(kind,author+' 公布'+loc+kind,who+'，此次'+kind+('涉及《'+work+'》' if work else '涉及地点 '+loc)+'。',work+loc if work else '')
    if check('album|single|comeback|데뷔|컴백|앨범|リリース|新曲|debut'):
        kind='出道' if check('debut|데뷔') else '回归' if check('comeback|컴백') else '单曲' if check('single|新曲') else '专辑'
        if not work and not check('announces|confirmed|공개|발표|발매|confirms|reveals'):return
        return story(kind,author+' 更新'+kind+'安排',who+'，此次'+kind+'消息'+('涉及《'+work+'》。' if work else '由艺人或所属公司对外公布。'),work+kind if work else '')
    if check('variety|appear as guest|예능|出演|방송|festival|主持|出演|host |guest on|episode|방영|시상식|showcase|press conference|출연'):
        return story('show',author+' 更新节目及公开活动动态',who+'，'+author+' 的公开活动'+('涉及《'+work+'》。' if work else '有了新的节目消息。'))

def extended(r):
    if 'prepared' in r:return prepared(r,r['prepared'])
    key=digest(r['url']+'|'+r['raw'])
    if key in COPY:return prepared(dict(r,category='SM'),COPY[key])
    if r['category']=='SM':return sm(r)
    if r['category']=='电竞':
        t=r['raw']
        if re.search('rumor|prediction|ranked solo|highlights|하이라이트|\\bvs\\b|\\d\\s*[-:]\\s*\\d',t,re.I):return
        event=re.search(r'First Stand|\bFST\b|LCK|LPL|MSI|Gen\.G|Chovy|쵸비|젠지',t+' '+r['source'],re.I)
        if not event:return
        act=re.search(r'roster|signs|joins|welcome|transfer|farewell|合同|영입|이적|계약|합류|재계약|选手|schedule|format|draw show|赛制|qualification|晋级|진출|대진|일정',t,re.I)
        if not act:return
        if re.search(r'potential|could|might|in talks|expected|denies|alleged|unconfirmed',t,re.I):return
        person=re.search(r'Chovy|쵸비|Faker|Ruler|Canyon|Peyz|Kiin|Duro',t,re.I)
        kind='阵容' if re.search('roster|signs|joins|welcome|transfer|farewell|合同|영입|이적|계약|합류|选手',t,re.I) else '晋级与赛制' if re.search('format|qualification|晋级|진출',t,re.I) else '赛程'
        return prepared(r,dict(title=event[0]+' 更新'+kind+'信息',summary=r['source'].split(' ·')[0]+' 发布了'+kind+'相关消息。'+('涉及选手 '+person[0]+'。' if person else ''),event=digest('lol'+norm(t)),method='规则整理'))
    if r['category']=='音乐':
        old=edit(r)
        if old:
            if artist_name(r['raw']) or r['source'].startswith(('NCT','aespa')):old['tags']=['SM']
            return old
        if r['source'].startswith(('NCT','aespa','Soompi')):return sm(r)
