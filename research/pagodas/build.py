"""生成国保古塔工作底表与逐塔考证。只读取本目录资料，不使用网络。"""
import argparse, csv, hashlib, json, re
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import urlsplit
root=Path(__file__).resolve().parent
data=root/'资料'
def load(name):
    return json.loads((data/(name+'.json')).read_text(encoding='utf-8'))
def check(ok, message):
    if not ok: raise ValueError(message)
def read():
    check(hashlib.sha256((data/'原始索引.json').read_bytes()).hexdigest()=='facebf9816d970d9078526aeb093836a019c24c1b0575d4ea525adc3062831c4','原始快照变更，需重新审计')
    raw=load('原始索引')
    us={x['id']:x for x in raw['units']}
    ids={i[:6]:i for i in us if not i.startswith('8-0000-')}
    check(len(us)==5109 and len(ids)==5059,'原库主键异常')
    src=load('来源')
    records=load('考证')
    for f in sorted((data/'已复核').glob('*.json')):
        add=json.loads(f.read_text(encoding='utf-8'))
        check(not set(add['sources']).intersection(src),'来源键冲突 '+f.name)
        src.update(add['sources'])
        records.extend(add['records'])
    seen=set()
    for r in records:
        key=r['unit']
        r['unit_id']=ids.get(key,key)
        check(r['unit_id'] in us,'找不到国保 '+key)
        check(re.fullmatch(r'T\d{4,}',r['id']) and r['id'] not in seen,'记录编号错误或重复')
        check((r['site'],r['name']) not in seen,'同址同名重复')
        seen.update([r['id'],(r['site'],r['name'])])
        check(all(str(r.get(k,'')).strip() for k in 'site name argument era method limit date'.split()),'字段缺失 '+r['id'])
        check(len(r['argument'])>=45 and len(r['limit'])>=10,'论证或保留意见过短 '+r['id'])
        check(r.get('scope') in ('时代未决','分期采用','仅取时代或区间','有明确纪年依据'),'请复核断代采用范围')
        ev=r['evidence']
        check(len(set(ev)-{'ba0','i0','be1','bh1','h2','l2'})>=2,'至少两条非总表资料 '+r['id'])
        check(all(k in src and len(v.strip())>=3 for k,v in ev.items()),'证据定位错误 '+r['id'])
        check(len({src[k]['url'].split('#')[0] for k in ev})>=2,'网址重复')
    for s in src.values():
        u=urlsplit(s['url'])
        check(not any(c in s['url'] for c in ' \n\r<>'),'网址格式异常')
        check(u.scheme=='https' and u.hostname and s['title'].strip() and s['checked'],'来源不完整')
    return raw['commit'],us,ids,src,records

added={'1-0075':'原名省略“塔”，1961年公报括注明五塔寺塔','1-0092':'白马寺内齐云塔，待核法定范围图','2-0020':'泉州开元寺含东西两塔','3-0105':'第六批合并第36项，加须弥塔后称开元寺','2-0013':'第六批合并第41项，灵宝塔归入乐山大佛','6-0303':'北京市文物局考辨寺内白塔，塔主存疑'}
parents={'8-0000-3-001':('6-0810','第八批合并第16项，归大运河（原库京杭大运河）'),
         '8-0000-3-002':('7-1004','第八批合并第17项，归千佛塔，改称巾山塔群'),
         '8-0000-3-003':('5-0406','第八批合并第18项，归筇竹寺')}
def classify(x):
    n=x['name']; k=x['id'][:6]
    if k in added: return '补查',added[k]
    if x['id'] in parents:return '合并',parents[x['id']][1]
    if n=='塔尔寺':return '寺院','寺名含塔，须另查寺内具体塔及范围'
    if '塔' in n:
        if n in ('静志寺塔基地宫','净众院塔基地宫','白塔寺遗址','台藏塔遗址','重修护国寺感应塔碑','克斯勒塔格佛寺遗址'):
            return '边界','塔基、碑或遗址，另查地上古构'
        if n=='允燕塔' or n=='保俶塔' or '宣礼塔' in n or n in ('苏公塔','怀圣寺光塔','马祖塔亭'):
            return '边界','需分期或另核建筑类型'
        if x['category'] not in ('ancient-buildings','stone-carvings'):
            return '暂排','地名、灯塔、近现代纪念物或其他非塔项目，保留以便复查'
        if re.search('塔林|塔群|双塔|双石塔|三塔|一百零八塔|塔和.*塔|塔、.*塔|塔及石经|佛塔及|灵塔和',n) or n in ('兴教寺塔','赣州佛塔','彭州佛塔','灵隐寺石塔和经幢','曼飞龙塔','法王寺塔','永泰寺塔','涿州双塔','千佛塔'):
            return '多塔待分','按塔体识别，核实后才计座数'
        return '名称线索','先核身份、营造年代、重建及存续状况'
    if re.search('寺|禅院|庵$|佛教|佛殿|佛阁|佛堂|大佛|石窟|佛院|僧院|塔林|菩提|佛宫|布达拉宫|梵宫|喇嘛|寺院|精舍|藏经|经幢|浮屠|浮图|释迦',n):
        return '扩检','仅为查找附属塔的检索入口，不能据寺名断定有塔'
    return '余项','未命中初筛规则，不排除遗漏'
def csvout(path,head,rows):
    with path.open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f,lineterminator="\n");w.writerow(head)
        for row in rows:
            check(len(row)==len(head),'列宽错误')
            w.writerow(row)
def build(write=True,number=5):
    sha,us,ids,src,records=read()
    base='https://github.com/lingdian1226/china-cultural-heritage/blob/'+sha+'/'
    def parent(i):
        return ids[parents[i][0]] if i in parents else i
    def link(k):
        s=src[k];return '['+s['title']+']('+s['url']+')'
    index=defaultdict(list)
    docs=[]; flat=[]; proof=[]; detail=[]
    for r in records:
        i=r['unit_id']; u=us[i]; q=r['id']; ev=r['evidence']
        index[i].append(q)
        docs+=['## '+q+'　'+r['name'],'',f"{r['site']}　·　{u['name']}（{i}）　·　原列{u['era']}",'','**'+r['era']+'**　'+r['method']+'　·　'+r['scope'],'',r['argument'],'','**证据限度**　'+r['limit'],'']
        for k,v in ev.items():
            docs+=['- '+link(k)+'　'+v]
            proof.append([q,r['name'],k,src[k]['title'],v,src[k]['url'],src[k]['checked']])
        docs+=['','---','']
        flat.append([q,r['name'],u['province'],r['site'],i,parent(i),u['name'],u['era'],r['era'],r['scope'],r['method'],r['argument'],r['limit'],' '.join(ev),r['date']])
        detail.append(dict(r,unit_name=u['name'],original_era=u['era'],parent_id=parent(i),province=u['province'],evidence=[dict(src[k],key=k,locator=v) for k,v in ev.items()]))
    load_partial=load('未拆完')
    main=[];more=[];todo=[]; counts=Counter()
    for i,x in sorted(us.items()):
        cat,note=classify(x); counts[cat]+=1
        if cat=='余项' and not index.get(i):continue
        if i in load_partial:note=load_partial[i]
        active=cat not in ['暂排','扩检','边界']
        hits=dict(x['hits'])
        if i[:6] in ('3-0105','2-0013'):hits['i0']=note
        if i[:6]=='6-0303':hits['ms3']=note
        if i[:6]=='2-0020':hits['l2']='清单开元寺行'
        if i[:6]=='1-0092':hits['db2']='白马寺建筑段'
        row=[i,x['name'],x['province'],x['city'],x['district'],x['era'],x['batch'],cat,parent(i),note,' '.join(index.get(i,[])), ' | '.join(k+' '+v for k,v in hits.items()),' | '.join(src[k]['url'] for k in hits),base+x['file'],x['row']]
        (more if cat in ('余项','扩检','暂排','边界') else main).append(row)
        if active and (not index.get(i) or i in load_partial):
            priority=1 if i.startswith('1-') else 2 if cat in ('合并','补查') else 3
            todo.append([priority,i,x['name'],x['province'],x['city'],load_partial.get(i,note),' '.join(index.get(i,[]))])
    todo.sort()
    rawhits=sum('塔' in x['name'] and bool(x['hits']) for x in us.values())
    print('原始行',len(us),'原名含塔',sum('塔' in x['name'] for x in us.values()),'名录或省级简介命中',rawhits,dict(counts))
    print('主线索行',len(main),'按已识别合并关系归组',len(set(x[8] for x in main)),'考证',len(records),'关联母项',len({parent(i) for i in index}),'引用关系',len(proof),'待办',len(todo))
    for t in todo[:number]:print(*t)
    if not write:return
    header=['原库ID','国保条目名','省区','原市县','原区县','原时代','批次','线索类型','归并原库ID','处理说明','已有考证ID','名单核对或补查依据','依据网址','原文件','items次序从1起']
    csvout(root/'全国项目线索.csv',header,main)
    csvout(root/'扩检与边界.csv',header,more)
    csvout(root/'下一批.csv',['优先级','原库ID','名称','省区','原市县','待查内容','已有考证ID'],todo)
    csvout(root/'古塔考证.csv',['塔ID','塔名','省区','地点','对应原库ID','归并原库ID','原条目','原时代','断代意见','采用范围','考证方法','历史与判断依据','异说与证据限度','来源键','复核日'],flat)
    csvout(root/'逐塔出处.csv',['塔ID','塔名','来源键','文献或页面','定位及用途','网址','查阅日'],proof)
    (root/'古塔考证.json').write_text(json.dumps(detail,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    intro=['# 国保古塔逐塔考证','',f'本版收入 {len(records)} 座，涉及 {len({parent(i) for i in index})} 个归并后的国保条目，列有 {len(proof)} 条资料引用关系。每篇结论限定在所列证据能够支持的精度。','',
    '“原列”是仓库对国保项目的时代标注。正文区分建寺、前塔、重建及现存构件。所据为公开文献、报道与图像记录，未实地检测，未经过同行评议。PDF 页码按文件顺序，刊页按印刷页码。','',
    '可先看四门塔的造像和构件断代，再看定州料敌塔的两种竣工说，或按塔名查找。','']
    (root/'逐塔考证.md').write_text('\n'.join(intro+docs),encoding='utf-8')
    (root/'资料'/'批次统计.json').write_text(json.dumps(dict(原始记录=len(us),原名含塔=sum('塔'in x['name'] for x in us.values()),原名含塔且有名单比对=rawhits,分类=counts,主线索=len(main),现有归并数=len(set(x[8] for x in main)),有考证塔数=len(records),断代范围=Counter(r['scope'] for r in records),涉及归并条目=len({parent(i) for i in index}),引用关系=len(proof),尚需整项或部分研究=len(todo)),ensure_ascii=False,indent=2),encoding='utf-8')
if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--check',action='store_true',help='只检查，不重新生成文件')
    parser.add_argument('--next',type=int,default=5,help='显示几条待办')
    args=parser.parse_args()
    build(not args.check,args.next)
