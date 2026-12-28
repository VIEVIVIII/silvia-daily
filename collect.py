"""Keep raw inputs in runner temp only. Publish even without a batch."""
import datetime as dt
import json
import re
import sys
from pathlib import Path
from ingest import fetch, ROOT, TZ, SOURCES
from editor import edit, digest, REVIEWED
from extended_editor import extended
from publication import update,stamp

DB=ROOT/'docs/news.json'
AUDIT=ROOT/'docs/sources.json'
TOPICS={
    '世界':'联合国|安理会|中[国國]|美[国國]|政府|地震|难民|外交|预算|經濟|经济|战|戰|袭击|攻擊|法案|选举|选民|疫情|停火|卫生|衛生|领空|領空|死亡',
    '人工智能':r'AI|模型|GPT|图像|建模|设计|生成|智能|视频|Claude|Gemini|DeepSeek|Qwen|Blender|tutorial|EmbeddingGemma|image|3D|video',
    '漫画':'連載|连载|完結|完结|アニメ|劇場版|动画|剧场版|休載|休刊|复刊|anime|season|manga|放送',
    '银幕':'trailer|预告|teaser|in theaters|cinemas|上映|定档|开拍',
    '音乐':'tour|演唱|巡演|红白|紅白|official music video|M/V|MV|新歌|专辑|concert|ticket|album|single',
    '电竞':r'chovy|gen\.?g|쵸비|젠지|LCK|MSI|worlds',
    '联名':'乐高|lego|联名|collab|周边|figure|套装',
    '收藏':'hot toys|inart|rocketoys|figure|人偶|预售|shipping|出货|pre-order',
}

def save(path,data):
    tmp=path.with_suffix('.tmp')
    tmp.write_text(json.dumps(data,ensure_ascii=False,indent=1),'utf8')
    tmp.replace(path)

def compile_rows(rows,reports):
    feeds={r['name']:r for r in reports}
    for r in reports:
        r.update(accepted=0,keywordRejected=0,ruleRejected=0,editErrors=0)
    articles=[]
    for row in rows:
        report=feeds[row['source']]
        try:
            if 'prepared' in row or row['category'] in ('SM','电竞','音乐'):
                draft=extended(row)
                if draft:
                    articles.append(draft)
                    report['accepted']+=1
                else:report['ruleRejected']+=1
                continue
            key=digest(row['url']+'|'+row['raw'])
            if key not in REVIEWED and not re.search(TOPICS[row['category']],row['raw'],re.I):
                report['keywordRejected']+=1
                continue
            draft=edit(row)
            if draft:
                articles.append(draft)
                report['accepted']+=1
            else:report['ruleRejected']+=1
        except Exception as exc:
            report['editErrors']+=1
            report['warning']='编辑错误 '+type(exc).__name__
    return articles

def publish(now,rows,reports,mode='正常出版'):
    articles=compile_rows(rows,reports)
    db=update(json.loads(DB.read_text('utf8')) if DB.exists() else {},now,articles,reports,mode)
    audit=json.loads(AUDIT.read_text('utf8')) if AUDIT.exists() else {}
    log=db['issues'][0]['log']
    history=audit.get('history',[])
    history.insert(0,dict(log,failures={r['name']:r.get('error') or r.get('warning') for r in reports if 'error' in r or 'warning' in r}))
    save(AUDIT,dict(checked=db['checked'],feeds=reports,history=history[:60],
                    alternatives=json.loads((ROOT/'coverage.json').read_text('utf8'))))
    save(DB,db)
    print(json.dumps(log,ensure_ascii=False))
    if not reports or len(db['failed'])==len(reports):raise SystemExit(1)

def collect(path):
    now=dt.datetime.now(TZ)
    save(path,[stamp(now),*fetch(now)])

def issue(path,mode='正常出版'):
    try:
        at,rows,reports=json.loads(path.read_text('utf8'))
        now=dt.datetime.fromisoformat(at)
    except (OSError,ValueError):
        now=dt.datetime.now(TZ)
        rows=[]
        reports=[dict(s,error='采集任务中断',recent=0,parsed=0) for s in SOURCES]
    publish(now,rows,reports,mode)

if __name__=='__main__':
    if len(sys.argv)==1:
        now=dt.datetime.now(TZ)
        publish(now,*fetch(now))
    elif sys.argv[1]=='fetch':collect(Path(sys.argv[2]))
    elif sys.argv[1]=='publish':issue(Path(sys.argv[2]),sys.argv[3] if len(sys.argv)>3 else '正常出版')
    else:raise SystemExit('fetch or publish required')
