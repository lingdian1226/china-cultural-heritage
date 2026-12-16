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
strict={'单项列名','组项组成','明确合并'}
pending_types={'另见市级记录','保护范围涵盖','保护工程点名','组内单体待核','证据不足'}
# 已核读的批次名录或主管部门国保条目。来源键按批次登记，避免把历史材料当作公布证据。
register={1:{'ba0'},2:{'nfc1','l2','r4lsp','vgb2'},3:{'zz0','ja0','nff0','vgb3','vgb3p5','vgb3p7'},4:{'vgb4'},5:{'be1'},6:{'i0'},7:{'h2'},8:{'bh1'}}
# 以塔 ID 区分同一母项下分批纳入的不同单体。
mergers={'T0016':(6,36,'i0'),'T0027':(8,16,'bh1'),
         'T0042':(6,41,'i0'),'T0045':(8,17,'bh1'),'T0046':(8,17,'bh1')}
def batch_label(b):
    return '第'+'一二三四五六七八九'[b-1]+'批' if b else '待核'
def validate_national(rows,records,us,ids,src,verified):
    lookup={n['id']:n for n in rows}
    check(len(lookup)==len(rows) and set(lookup)=={r['id'] for r in records},'国保核验与考证须逐塔一一对应')
    check(set(verified)=={n['id'] for n in rows if n['relation'] in strict},'严格统计须与逐塔复核登记一致')
    for r in records:
        q=r['id']; i=r['unit_id']; n=lookup[q]
        p=ids[parents[i][0]] if i in parents else i
        rel=n['relation']; ev=n['evidence']; b=n['batch']; pb=n['parent_batch']
        check(n['unit']==i and n['parent']==p and pb==int(p.split('-')[0]),'原库编号或母项不符 '+q)
        check(n['province'] and n['province']==us[i]['province']==r.get('province'),'单塔所在地不符 '+q)
        check(n['project'].strip() and n['note'].strip() and n['checked'],'国保说明缺失 '+q)
        check(rel in strict|pending_types and bool(n['next'].strip())==(rel in pending_types),'关系或补证方向错误 '+q)
        check(isinstance(ev,dict) and all(k in src and len(v.strip())>=3 for k,v in ev.items()),'国保出处定位错误 '+q)
        official={k for k in ev if (urlsplit(src[k]['url']).hostname or '').endswith('.gov.cn')}
        check(official & register.get(pb,set()),'缺母项对应批次的官方名录 '+q)
        if rel in strict:
            decision=verified[q]
            check(decision['relation']==rel and decision['unit']==i and decision['required'] in official,
                  '纳入依据或登记关系不符 '+q)
        if rel=='明确合并' or q in mergers:
            check(rel=='明确合并' and q in mergers,'请登记合并依据 '+q)
            mb,no,source=mergers[q]
            check((b,n['merge_item'])==(mb,no) and source in official,'合并批次、序号或出处不符 '+q)
        else:
            check(b==(pb if rel in strict else None) and n['merge_item'] is None,'单体批次或合并序号有误 '+q)
        if rel in {'组项组成','另见市级记录','保护范围涵盖','保护工程点名'}:
            check(official-register[pb],'缺单体对应的政府资料 '+q)
        r['national']=n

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
        check(len(set(ev)-{'ba0','i0','be1','bh1','h2','l2','vgb2','vgb3','vgb3p5','vgb3p7','vgb4','vyu','vkmo'})>=2,'至少两条非总表资料 '+r['id'])
        check(all(k in src and len(v.strip())>=3 for k,v in ev.items()),'证据定位错误 '+r['id'])
        check(len({src[k]['url'].split('#')[0] for k in ev})>=2,'网址重复')
    nat=load('国保核验')
    check(not set(nat['sources']).intersection(src),'国保来源键冲突')
    src.update(nat['sources'])
    validate_national(nat['rows'],records,us,ids,src,nat['verified'])
    for s in src.values():
        u=urlsplit(s['url'])
        check(not any(c in s['url'] for c in ' \n\r<>'),'网址格式异常')
        check(u.scheme=='https' and u.hostname and s['title'].strip() and s['checked'],'来源不完整')
    return raw['commit'],us,ids,src,records

added={'1-0075':'原名省略“塔”，1961年公报括注明五塔寺塔','1-0092':'白马寺齐云塔另见市级记录，待核构成清册及并入公告','2-0020':'泉州开元寺含东西两塔','3-0105':'第六批合并第36项，加须弥塔后称开元寺','2-0013':'第六批合并第41项，灵宝塔归入乐山大佛','6-0303':'北京市文物局考辨寺内白塔，塔主存疑'}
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
    national=[]; nproof=[]; pending=[]; by_province=defaultdict(Counter)
    for r in records:
        i=r['unit_id']; u=us[i]; q=r['id']; ev=r['evidence']
        n=r['national']; ne=n['evidence']; prov=n['province']; rel=n['relation']
        included=rel in strict
        index[i].append(q)
        prefix=[q,r['name'],prov]
        scope=[n['project'],batch_label(n['parent_batch']),rel,batch_label(n['batch']),n['merge_item'] or '',
               '是' if included else '否',n['note'],n['next'],' '.join(ne),n['checked']]
        status=prefix+[i,parent(i)]+scope
        national.append(status)
        if not included:pending.append(status)
        by_province[prov].update({'档案数':1,'纳入严格统计':int(included),'国保待核':int(not included),
                                  '断代未决':int(r['scope']=='时代未决'),'历史引用':len(ev),'国保引用':len(ne)})
        docs+=['## '+q+'　'+prov+' · '+r['name'],'',f"{r['site']}　·　原库 {u['name']}（{i}）　·　原列{u['era']}",'',
               f"**国保关系　{rel}**　{n['project']}（母项{scope[1]}，{parent(i)}）　·　单体纳入{scope[3]}"+
               (f"合并第{scope[4]}项" if scope[4] else '')+'　·　'+('纳入严格统计' if included else '暂不计入'),'',
               n['note'],'']
        if n['next']:docs+=['**待补材料**　'+n['next'],'']
        for k,v in ne.items():
            docs+=['- '+link(k)+'　'+v]
            nproof.append(prefix+[k,src[k]['title'],v,src[k]['url'],src[k]['checked']])
        docs+=['','**历史考证　'+r['era']+'**　'+r['method']+'　·　'+r['scope'],'',r['argument'],'','**证据限度**　'+r['limit'],'']
        for k,v in ev.items():
            docs+=['- '+link(k)+'　'+v]
            proof.append(prefix+[k,src[k]['title'],v,src[k]['url'],src[k]['checked']])
        docs+=['','---','']
        flat.append(prefix+[r['site'],i,parent(i),u['name'],u['era'],r['era'],r['scope'],r['method'],r['argument'],r['limit'],' '.join(ev),r['date']]+scope)
        detail.append(dict(r,unit_name=u['name'],original_era=u['era'],parent_id=parent(i),province=prov,
                           national=dict(n,included=included,evidence=[dict(src[k],key=k,locator=v) for k,v in ne.items()]),
                           evidence=[dict(src[k],key=k,locator=v) for k,v in ev.items()]))
    total=len(records)-len(pending)
    relations=Counter(r['national']['relation'] for r in records)
    print('省级地区',len(by_province),'国保引用',len(nproof),'纳入严格统计',total,'待核',len(pending),dict(relations))
    load_partial=load('未拆完')
    # 人工核对《河南政报》原印名称，保留与原始文字索引不同的单独证据。
    fifth_printed_names={
        '5-0250-3-056': '泛舟禅师塔',
        '5-0281-3-087': '开鲁县佛塔',
        '5-0295-3-101': '湖镇舍利塔',
        '5-0303-3-109': '功臣塔',
        '5-0314-3-120': '水西双塔',
        '5-0324-3-130': '天中万寿塔',
        '5-0330-3-136': '崇妙保圣坚牢塔',
        '5-0338-3-144': '宝轮寺塔',
        '5-0341-3-147': '天宁寺三圣塔',
        '5-0342-3-148': '妙乐寺塔',
        '5-0352-3-158': '安阳天宁寺塔',
        '5-0353-3-159': '明福寺塔',
        '5-0355-3-161': '永泰寺塔',
        '5-0356-3-162': '法王寺塔',
        '5-0359-3-165': '四祖寺塔',
        '5-0365-3-171': '邵阳北塔',
        '5-0385-3-191': '石塔寺石塔',
        '5-0414-3-220': '鸠摩罗什舍利塔',
        '5-0417-3-223': '泰塔',
        '5-0418-3-224': '香积寺善导塔',
        '5-0421-3-227': '八云塔',
        '5-0422-3-228': '泾阳崇文塔',
        '5-0423-3-229': '彬县开元寺塔',
        '5-0432-3-238': '凝寿寺塔',
        '5-0433-3-239': '圆通寺塔',
        '5-0434-3-240': '圣容寺塔',
        '5-0435-3-241': '东华池塔',
        '5-0438-3-244': '藏娘佛塔及桑周寺',
    }
    main=[];more=[];todo=[]; counts=Counter()
    for i,x in sorted(us.items()):
        cat,note=classify(x); counts[cat]+=1
        if cat=='余项' and not index.get(i):continue
        if i in load_partial:note=load_partial[i]
        active=cat not in ['暂排','扩检','边界']
        hits=dict(x['hits'])
        if i[:6] in ('2-0013','2-0016','2-0017','2-0018','2-0020'):
            hits['vgb2']='国务院公报刊页'+('278' if i.startswith('2-0013') else '279')+'第'+str(int(i[2:6]))+'项'
        if i=='3-0151-3-099':hits['vgb3p7']='浙江政报PDF第7页第151项，古建筑分类号99'
        if i=='3-0152-3-100':hits['vgb3p7']='浙江政报PDF第7页第152项，古建筑分类号100'
        if i=='3-0153-3-101':hits['vgb3p7']='浙江政报PDF第7页第153项，古建筑分类号101'
        if i=='3-0154-3-102':hits['vgb3p7']='浙江政报PDF第7页第154项，古建筑分类号102'
        if i=='3-0155-3-103':hits['vgb3p7']='浙江政报PDF第7页第155项，古建筑分类号103'
        if i=='3-0156-3-104':hits['vgb3p7']='浙江政报PDF第7页第156项，古建筑分类号104'
        if i=='3-0157-3-105':hits['vgb3p7']='浙江政报PDF第7页第157项，古建筑分类号105'
        if i=='3-0158-3-106':hits['vgb3p7']='浙江政报PDF第7页第158项，古建筑分类号106'
        if i.startswith('4-') and int(i[2:6]) in (80,81,82,83,84,85,86,87,89):
            hits['vgb4']='国务院公报刊页1462第'+str(int(i[2:6]))+'项，古建筑分类号'+str(int(i[-3:]))
        if i=='5-0200-3-006':hits['be1']='河南政报2001年第10期刊页16第200项，古建筑分类号6，万佛堂、孔水洞石刻及塔'
        if i=='5-0218-3-024':hits['be1']='河南政报2001年第10期刊页16第218项，古建筑分类号24，涿州双塔'
        if i=='5-0219-3-025':hits['be1']='河南政报2001年第10期刊页16第219项，古建筑分类号25，南安寺塔'
        if i=='5-0223-3-029':hits['be1']='河南政报2001年第10期刊页16第223项，古建筑分类号29，庆化寺花塔'
        if i=='5-0234-3-040':hits['be1']='河南政报2001年第10期刊页16第234项，古建筑分类号40，阿育王塔'
        if i=='5-0237-3-043':hits['be1']='河南政报2001年第10期刊页16第237项，古建筑分类号43，明惠大师塔'
        if i=='5-0245-3-051':hits['be1']='河南政报2001年第10期刊页16第245项，古建筑分类号51，觉山寺塔'
        if i in fifth_printed_names:
            serial=int(i[2:6])
            page=16 if serial<=282 else 17 if serial<=359 else 18 if serial<=437 else 19
            hits['be1']=f'河南政报2001年第10期刊页{page}第{serial}项，古建筑分类号{int(i[-3:])}，{fifth_printed_names[i]}'
        if i=='3-0108-3-056':hits['vgb3p5']='浙江政报刊页15，古建筑第56项风穴寺及塔林'
        if i.startswith('3-') and 137<=int(i[2:6])<=149:
            hits['vgb3']='浙江政报刊页16第'+str(int(i[2:6]))+'项'
        if i=='1-0111-3-064':hits['ba0']='PDF第12页第111项'
        if i=='7-1004-3-302':hits['h2']='PDF第58页第1004项，人工复核'
        if i[:6] in ('3-0105','2-0013'):hits['i0']=note
        if i[:6]=='6-0303':hits['ms3']=note
        if i[:6]=='2-0020':hits['l2']='清单开元寺行'
        if i[:6]=='1-0092':hits.update(db2='白马寺建筑段',oiv0='白马寺镇清单第2页')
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
    common=['塔ID','塔名','省份']
    fields=['国保项目','母项批次','国保关系','纳入批次','合并序号','纳入严格统计','国保核验说明','待补材料','国保来源键','国保核验日']
    nh=common+['对应原库ID','归并原库ID']+fields
    csvout(root/'国保身份.csv',nh,national)
    include_col=nh.index('纳入严格统计')
    csvout(root/'国保核验通过.csv',nh,[r for r in national if r[include_col]=='是'])
    csvout(root/'国保待核.csv',nh,pending)
    metrics=['档案数','纳入严格统计','国保待核','断代未决','历史引用','国保引用']
    csvout(root/'分省统计.csv',['省份']+metrics,[[p]+[c[m] for m in metrics] for p,c in sorted(by_province.items())])
    csvout(root/'古塔考证.csv',common+['地点','对应原库ID','归并原库ID','原条目','原时代','断代意见','采用范围','考证方法','历史与判断依据','异说与证据限度','来源键','复核日']+fields,flat)
    ph=common+['来源键','文献或页面','定位及用途','网址','查阅日']
    csvout(root/'逐塔出处.csv',ph,proof)
    csvout(root/'国保出处.csv',ph,nproof)
    (root/'古塔考证.json').write_text(json.dumps(detail,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    intro=['# 国保古塔逐塔考证','',f'本版有 {len(records)} 份逐塔档案，覆盖 {len(by_province)} 个省级地区，含尚待核对实物的历史候选。按[国保证据标准](使用说明.md)纳入 {total} 座，[待核](国保待核.csv) {len(pending)} 座。历史引用 {len(proof)} 条，国保引用 {len(nproof)} 条。两类可共用来源。详见[分省统计](分省统计.csv)。','',
    '“组内单体待核”表示寺院或塔群已列为国保，但尚缺资料确认这座塔是否属于其中登记保护的建筑。待核塔保留历史档案，暂不计入国保塔数。','',
    '“原列”是仓库对国保项目的时代标注。正文区分建寺、前塔、重建及现存构件。所据为公开文献、报道与图像记录，未实地检测，未经过同行评议。PDF 页码按文件顺序，刊页按印刷页码。','',
    '可先看四门塔的造像和构件断代，再看定州料敌塔的两种竣工说，或按塔名查找。','']
    (root/'逐塔考证.md').write_text('\n'.join(intro+docs),encoding='utf-8')
    (root/'资料'/'批次统计.json').write_text(json.dumps(dict(原始记录=len(us),原名含塔=sum('塔'in x['name'] for x in us.values()),原名含塔且有名单比对=rawhits,分类=counts,主线索=len(main),现有归并数=len(set(x[8] for x in main)),有考证塔数=len(records),断代范围=Counter(r['scope'] for r in records),涉及归并条目=len({parent(i) for i in index}),引用关系=len(proof),国保引用=len(nproof),国保关系=relations,纳入严格统计=total,国保待核=len(pending),分省统计=by_province,尚需整项或部分研究=len(todo)),ensure_ascii=False,indent=2),encoding='utf-8')
if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--check',action='store_true',help='只检查，不重新生成文件')
    parser.add_argument('--next',type=int,default=5,help='显示几条待办')
    args=parser.parse_args()
    build(not args.check,args.next)
