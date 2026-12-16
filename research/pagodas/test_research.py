"""离线检查。只操作临时目录，不执行联网请求。"""
import sys
sys.dont_write_bytecode=True
import csv, json, tempfile, unittest, subprocess
from pathlib import Path
from unittest.mock import patch
import build,study

def table(name):
    with (build.root/(name+'.csv')).open(encoding='utf-8-sig') as f:
        return list(csv.DictReader(f))

class ResearchTest(unittest.TestCase):
    def test_exports(self):
        _,units,_,_,records=build.read()
        rows=table('古塔考证')
        proof=table('逐塔出处')
        self.assertEqual(len(units),5109)
        self.assertEqual(len(rows),len(records))
        self.assertEqual({r['塔ID'] for r in rows},{r['id'] for r in records})
        self.assertEqual(len(proof),sum(len(r['evidence']) for r in records))
        self.assertEqual({r['塔ID'] for r in proof},{r['id'] for r in records})
        with tempfile.TemporaryDirectory() as tmp:
            dst=Path(tmp)
            (dst/'资料').mkdir()
            with patch.object(build,'root',dst):
                build.build(number=0)
            for name in ['国保身份.csv','国保核验通过.csv','国保待核.csv','国保出处.csv','逐塔考证.md','古塔考证.csv','古塔考证.json']:
                self.assertTrue((dst/name).is_file())
            for file in dst.rglob('*'):
                if file.is_file():
                    self.assertEqual(file.read_bytes(),(build.root/file.relative_to(dst)).read_bytes(),file.name)

    def test_national_scope(self):
        rows=table('古塔考证')
        self.assertIn('国保关系',rows[0])
        official=table('国保身份')
        keyed={r['塔ID']:r for r in official}
        self.assertEqual(len(official),len(keyed))
        self.assertEqual(set(keyed),{r['塔ID'] for r in rows})
        detail=json.loads((build.root/'古塔考证.json').read_text(encoding='utf-8'))
        md=(build.root/'逐塔考证.md').read_text(encoding='utf-8')
        for row in rows:
            tower=keyed[row['塔ID']]
            self.assertEqual((tower['省份'],tower['国保关系']),(row['省份'],row['国保关系']))
            self.assertIn('## '+row['塔ID']+'　'+row['省份']+' · '+row['塔名'],md)
        for r in detail:
            self.assertEqual(r['province'],keyed[r['id']]['省份'])
            self.assertEqual(r['national']['relation'],keyed[r['id']]['国保关系'])
            self.assertTrue(r['national']['evidence'])
        for t in ('逐塔出处','国保出处'):
            proof=table(t)
            self.assertEqual({e['塔ID'] for e in proof},set(keyed))
            self.assertTrue(all(keyed[e['塔ID']]['省份']==e['省份'] for e in proof))
        self.assertEqual(keyed['T0012']['国保关系'],'单项列名')
        self.assertEqual(keyed['T0013']['国保关系'],'另见市级记录')
        self.assertEqual(keyed['T0014']['国保关系'],'保护工程点名')
        self.assertEqual(keyed['T0016']['纳入批次'],'第六批')
        self.assertEqual(keyed['T0027']['纳入批次'],'第八批')
        self.assertEqual(keyed['T0027']['省份'],'北京市')
        self.assertEqual(keyed['T0035']['国保关系'],'组项组成')
        self.assertNotEqual(keyed['T0032']['国保关系'],keyed['T0040']['国保关系'])
        pending={t['塔ID'] for t in table('国保待核')}
        self.assertEqual(pending,{i for i,r in keyed.items() if r['纳入严格统计']=='否'})
        self.assertTrue({'T0013','T0014','T0040'}<=pending)

    def test_round_four(self):
        rows={r['塔ID']:r for r in table('古塔考证')}
        for k in range(41,51):
            self.assertIn(f'T{k:04d}',rows)
        self.assertNotEqual(rows['T0001']['省份'],rows['T0041']['省份'])
        self.assertEqual(rows['T0041']['省份'],'青海省')
        self.assertEqual(rows['T0042']['省份'],'四川省')
        self.assertEqual((rows['T0042']['母项批次'],rows['T0042']['纳入批次'],rows['T0042']['合并序号']),('第二批','第六批','41'))
        self.assertEqual(rows['T0043']['采用范围'],'时代未决')
        for q in ('T0044','T0045','T0046'):
            self.assertEqual(rows[q]['归并原库ID'],'7-1004-3-302')
            self.assertEqual(rows[q]['纳入批次'],'第七批' if q=='T0044' else '第八批')
            self.assertEqual(rows[q]['合并序号'],'' if q=='T0044' else '17')
        for q in ['T0014','T0015','T0047','T0048','T0049','T0050']:
            self.assertEqual(rows[q]['归并原库ID'],'2-0020-3-005')
            self.assertEqual(rows[q]['纳入严格统计'],'否')
            self.assertEqual(rows[q]['国保关系'],'保护工程点名' if q in ('T0014','T0015') else '保护范围涵盖')
        self.assertIn('1211',rows['T0049']['断代意见'])
        self.assertEqual(rows['T0050']['采用范围'],'仅取时代或区间')

    def test_round_five(self):
        rows={r['塔ID']:r for r in table('古塔考证')}
        new=[f'T{i:04d}' for i in range(51,68)]
        self.assertTrue(set(new).issubset(rows))
        for k in new:
            self.assertTrue(rows[k]['省份'])
            self.assertGreaterEqual(len(rows[k]['历史与判断依据']),120,k)
        for k in new[:2]:
            self.assertEqual(rows[k]['归并原库ID'],'5-0406-3-212')
            self.assertEqual(rows[k]['纳入严格统计'],'否')
            self.assertEqual(rows[k]['纳入批次'],'待核')
        for k in new[2:]:
            self.assertEqual(rows[k]['纳入批次'],'第二批' if k<'T0056' else '第三批')
            self.assertIn('vgb2' if k<'T0056' else 'vgb3',rows[k]['国保来源键'].split())
        self.assertEqual(rows['T0062']['对应原库ID'],rows['T0063']['对应原库ID'])
        self.assertNotEqual(rows['T0062']['塔名'],rows['T0063']['塔名'])
        self.assertEqual(rows['T0066']['采用范围'],'分期采用')
        self.assertEqual(sum(r['对应原库ID']=='3-0148-3-096' for r in rows.values()),1)
        self.assertIn('8-0000-3-003',{r['原库ID'] for r in table('下一批')})
        self.assertEqual(rows['T0042']['纳入批次'],'第六批')
        self.assertIn('vgb2',rows['T0042']['国保来源键'])

    def test_province_summary(self):
        totals=table('分省统计')
        rows=table('古塔考证')
        self.assertEqual(len(totals),len({r['省份'] for r in rows}))
        for p in totals:
            group=[r for r in rows if r['省份']==p['省份']]
            self.assertTrue(group)
            self.assertEqual(int(p['档案数']),len(group))
            self.assertEqual(int(p['纳入严格统计']),sum(r['纳入严格统计']=='是' for r in group))
            self.assertEqual(int(p['国保待核']),sum(r['纳入严格统计']=='否' for r in group))
            self.assertEqual(int(p['断代未决']),sum(r['采用范围']=='时代未决' for r in group))
            for field,file in [('历史引用','逐塔出处'),('国保引用','国保出处')]:
                self.assertEqual(int(p[field]),sum(e['省份']==p['省份'] for e in table(file)))

    def test_national_rejections(self):
        original=build.load
        for mode in ('missing','upgrade','indirect','duplicate','unit','parent','component','merge','history','batch','evidence','province'):
            def altered(name):
                o=original(name)
                if name=='考证' and mode=='history':o[0].pop('province')
                if name=='国保核验':
                    rows=o['rows']
                    if mode=='upgrade':next(x for x in rows if x['id']=='T0013').update(relation='单项列名',batch=1,next='')
                    if mode=='indirect':next(x for x in rows if x['id']=='T0032').update(relation='组项组成',batch=1,next='')
                    if mode=='missing':rows.pop()
                    if mode=='duplicate':rows.append(rows[0])
                    if mode=='component':next(x for x in rows if x['id']=='T0035')['evidence']={'ba0':'仅有母项'}
                    if mode=='merge':next(x for x in rows if x['id']=='T0027')['merge_item']=36
                    if mode=='parent':rows[0]['parent']='1-0061-3-014'
                    if mode=='unit':rows[0]['unit']='1-0061-3-014'
                    if mode=='batch':next(x for x in rows if x['id']=='T0016')['batch']=3
                    if mode=='evidence':rows[0]['evidence']={'sg1':'仅二手材料'}
                    if mode=='province':rows[0]['province']='陕西省'
                return o
            with self.subTest(mode=mode),patch.object(build,'load',altered),self.assertRaises(ValueError):
                build.read()

    def test_record_links(self):
        towers={r['塔ID']:r for r in table('古塔考证')}
        self.assertIn('原十五层、现存十三层',towers['T0004']['异说与证据限度'])
        ids=[k for k,v in towers.items() if v['对应原库ID']=='1-0066-3-019']
        self.assertTrue(set(['T0031','T0032','T0037','T0038','T0039','T0040']).issubset(ids))
        self.assertEqual(towers['T0027']['归并原库ID'],'6-0810-3-513')
        todo={r['原库ID'] for r in table('下一批')}
        self.assertTrue(set(build.load('未拆完')).issubset(todo))
        prompt=study.prepare('1-0092-3-045')[1]
        self.assertIn('T0013',prompt)
        self.assertIn('洛阳市公布齐云塔',prompt)
        self.assertIn('灵宝塔',study.prepare('2-0013-4-003')[1])

    def test_invalid_records(self):
        original=build.load
        for field,bad in [('id','T0002'),('unit','missing'),('evidence',{})]:
            def changed(name):
                obj=original(name)
                if name=='考证':obj[0][field]=bad
                return obj
            with patch.object(build,'load',changed),self.assertRaises(ValueError):
                build.read()

    def test_fengxue(self):
        row=next(r for r in table('古塔考证') if r['塔ID']=='T0068')
        self.assertEqual((row['省份'],row['国保关系'],row['纳入批次']),('河南省','组项组成','第三批'))
        self.assertEqual(row['对应原库ID'],'3-0108-3-056')
        self.assertTrue({'vgb3p5','fxrz'}<=set(row['国保来源键'].split()))
        self.assertIn('宗本',row['历史与判断依据'])
        self.assertIn('738',row['历史与判断依据'])
        self.assertIn(row['对应原库ID'],{r['原库ID'] for r in table('下一批')})

    def test_chongxing_pair(self):
        twins=[r for r in table('古塔考证') if r['对应原库ID']=='3-0151-3-099']
        self.assertEqual({r['塔ID']:r['塔名'] for r in twins},
                         {'T0069':'崇兴寺东塔','T0070':'崇兴寺西塔'})
        for row in twins:
            self.assertEqual((row['省份'],row['国保关系'],row['纳入批次']),('辽宁省','组项组成','第三批'))
            self.assertTrue({'vgb3p7','lnlt09'}<=set(row['国保来源键'].split()))
            self.assertEqual(row['采用范围'],'仅取时代或区间')
            self.assertIn('1998' if row['塔ID']=='T0069' else '1600',row['历史与判断依据'])

    def test_liaoyang(self):
        rows=[r for r in table('古塔考证') if r['对应原库ID']=='3-0152-3-100']
        self.assertEqual(len(rows),1)
        row=rows[0]
        self.assertEqual((row['塔ID'],row['省份'],row['国保关系']),('T0071','辽宁省','单项列名'))
        self.assertEqual((row['原时代'],row['纳入批次']),('辽至金','第三批'))
        self.assertIn('辽代中晚期',row['断代意见'])
        self.assertEqual(row['采用范围'],'仅取时代或区间')
        self.assertTrue({'vgb3p7','lnlt09'}<=set(row['国保来源键'].split()))
        self.assertTrue({'lybtm','lybtf','lybtwh'}<=set(row['来源键'].split()))

    def test_yinshan_front_group(self):
        key='3-0153-3-101'
        group={r['塔ID']:r for r in table('古塔考证') if r['对应原库ID']==key}
        for n,name in enumerate(['佛觉','晦堂','懿行','虚静','圆通'],72):
            row=group[f'T{n:04d}']
            self.assertTrue(row['塔名'].startswith(name))
            self.assertEqual((row['省份'],row['国保关系'],row['纳入批次']),('北京市','组项组成','第三批'))
            self.assertTrue({'vgb3p7','ysfw','ysbj'}<=set(row['国保来源键'].split()))
        self.assertEqual(group['T0074']['采用范围'],'分期采用')
        self.assertEqual(group['T0075']['采用范围'],'有明确纪年依据')
        self.assertIn('1209',group['T0075']['断代意见'])
        self.assertEqual(group['T0076']['采用范围'],'仅取时代或区间')

    def test_baisikou_pair(self):
        group={r['塔ID']:r for r in table('古塔考证') if r['对应原库ID']=='3-0154-3-102'}
        self.assertEqual(set(group),{'T0077','T0078'})
        for key,side in [('T0077','东'),('T0078','西')]:
            row=group[key]
            self.assertEqual(row['塔名'],'拜寺口'+side+'塔')
            self.assertEqual((row['省份'],row['国保关系'],row['纳入批次']),('宁夏回族自治区','组项组成','第三批'))
            self.assertTrue({'vgb3p7','bsp','bskg','bsdpm'}<=set(row['国保来源键'].split()))
            self.assertEqual(row['采用范围'],'仅取时代或区间')
            self.assertNotIn('大安二年',row['断代意见'])
            self.assertNotIn('1260',row['断代意见'])
        self.assertNotIn('bsxh',group['T0077']['来源键'].split())
        self.assertIn('bsxh',group['T0078']['来源键'].split())

    def test_qingtongxia_top(self):
        row=next(r for r in table('古塔考证') if r['塔ID']=='T0079')
        self.assertEqual((row['对应原库ID'],row['省份']),('3-0155-3-103','宁夏回族自治区'))
        self.assertEqual((row['原时代'],row['采用范围'],row['国保关系']),('元','分期采用','组项组成'))
        self.assertIn('山坡001号',row['塔名'])
        self.assertIn('西夏',row['断代意见'])
        self.assertIn('河滩',row['异说与证据限度'])
        self.assertTrue({'vgb3p7','qtxe','qtxl','qtxw'}<=set(row['国保来源键'].split()))

    def test_guangde_single_monument(self):
        group=[r for r in table('古塔考证') if r['对应原库ID']=='3-0156-3-104']
        self.assertEqual(len(group),1)
        row=group[0]
        self.assertEqual((row['塔ID'],row['省份'],row['国保关系']),('T0080','湖北省','单项列名'))
        self.assertIn('1494—1496',row['断代意见'])
        self.assertIn('共用',row['历史与判断依据'])
        self.assertIn('1991年',row['异说与证据限度'])
        self.assertTrue({'gdf','gdx','gdw','gdgov'}<=set(row['来源键'].split()))
        self.assertTrue({'vgb3p7','gdhb','gdcn'}<=set(row['国保来源键'].split()))

    def test_manfeilong_shared_base(self):
        group=[r for r in table('古塔考证') if r['对应原库ID']=='3-0157-3-105']
        self.assertEqual(len(group),1)
        row=group[0]
        self.assertEqual((row['塔ID'],row['省份'],row['国保关系']),('T0081','云南省','单项列名'))
        self.assertEqual((row['原时代'],row['采用范围']),('清','时代未决'))
        self.assertIn('白塔',row['塔名'])
        self.assertIn('八座附塔',row['历史与判断依据'])
        self.assertIn('塔景恩',row['异说与证据限度'])
        self.assertTrue({'mflt','mfjd','mfxh','mfwb'}<=set(row['来源键'].split()))
        self.assertTrue({'vgb3p7','mfz','mfwh'}<=set(row['国保来源键'].split()))

    def test_hohhot_vajra_seat(self):
        group=[r for r in table('古塔考证') if r['对应原库ID']=='3-0158-3-106']
        self.assertEqual(len(group),1)
        row=group[0]
        self.assertEqual((row['塔ID'],row['省份'],row['塔名']),('T0082','内蒙古自治区','金刚座舍利宝塔'))
        self.assertEqual((row['国保关系'],row['原时代'],row['采用范围']),('单项列名','清','仅取时代或区间'))
        for term in ('雍正','乾隆','1977'):
            self.assertIn(term,row['断代意见'])
        self.assertNotIn('2006',row['断代意见'])
        self.assertIn('2006',row['历史与判断依据'])
        self.assertTrue({'jzmap','jzt','jzpark','jzx'}<=set(row['来源键'].split()))
        self.assertTrue({'vgb3p7','jzold','jzw'}<=set(row['国保来源键'].split()))

    def test_xianyou_relocation(self):
        row=next(r for r in table('古塔考证') if r['塔ID']=='T0083')
        self.assertEqual((row['对应原库ID'],row['省份'],row['塔名']),('4-0080-3-002','陕西省','仙游寺法王塔'))
        self.assertEqual((row['原时代'],row['采用范围'],row['纳入批次']),('隋','分期采用','第四批'))
        for term in ('601','1998','2003'):
            self.assertIn(term,row['断代意见'])
        for term in ('天宫','地宫','旧砖','新砖'):
            self.assertIn(term,row['历史与判断依据'])
        self.assertTrue({'xylr','xywy','xyhs','xyct'}<=set(row['来源键'].split()))
        self.assertTrue({'vgb4','xyidx','xyrep','xyxa'}<=set(row['国保来源键'].split()))
        self.assertNotIn('vgb4',build.register[3])

    def test_zhiping_three_towers(self):
        group={r['塔ID']:r for r in table('古塔考证') if r['对应原库ID']=='4-0081-3-003'}
        self.assertEqual(set(group),{'T0084','T0085','T0086'})
        for key,part,year in [('T0084','大石塔','749'),('T0085','东小石塔','678'),('T0086','西小石塔','740')]:
            row=group[key]
            self.assertIn(part,row['塔名'])
            self.assertNotIn('经幢',row['塔名'])
            self.assertIn(year,row['断代意见'])
            self.assertEqual((row['省份'],row['纳入批次'],row['国保关系']),('河北省','第四批','组项组成'))
            self.assertTrue({'vgb4','zz0','zps'}<=set(row['国保来源键'].split()))
        self.assertIn('移存',group['T0085']['地点'])
        self.assertIn('残存',group['T0086']['断代意见'])

    def test_jingzhou_inscriptions(self):
        row=next(r for r in table('古塔考证') if r['塔ID']=='T0087')
        self.assertEqual((row['对应原库ID'],row['省份'],row['国保关系']),('4-0082-3-004','河北省','单项列名'))
        self.assertEqual((row['原时代'],row['采用范围']),('北宋','仅取时代或区间'))
        self.assertIn('元丰二年（1079）有施砖',row['断代意见'])
        self.assertNotIn('元丰三年',row['断代意见'])
        self.assertIn('1080',row['历史与判断依据'])
        self.assertIn('庚午九月',row['异说与证据限度'])
        self.assertTrue({'kfhj','kfj13','kftm'}<=set(row['来源键'].split()))
        self.assertTrue({'vgb4','zpold','zz0'}<=set(row['国保来源键'].split()))

    def test_songjiang_square_pagoda(self):
        row=next(r for r in table('古塔考证') if r['塔ID']=='T0088')
        self.assertEqual((row['对应原库ID'],row['省份'],row['塔名']),('4-0083-3-005','上海市','兴圣教寺塔'))
        self.assertEqual((row['原时代'],row['采用范围'],row['纳入批次']),('北宋','分期采用','第四批'))
        self.assertNotIn('949',row['断代意见'])
        self.assertIn('南宋初',row['历史与判断依据'])
        self.assertIn('177朵木斗栱',row['异说与证据限度'])
        self.assertIn('圆应塔',row['异说与证据限度'])
        self.assertTrue({'sjfu','sjcat','sjfl'}<=set(row['来源键'].split()))
        self.assertTrue({'vgb4','sjpark','sjplan'}<=set(row['国保来源键'].split()))

    def test_luohan_pair(self):
        group={r['塔ID']:r for r in table('古塔考证') if r['对应原库ID']=='4-0084-3-006'}
        self.assertEqual(set(group),{'T0089','T0090'})
        for key,side,source in [('T0089','东','lhscan'),('T0090','西','lhx')]:
            row=group[key]
            self.assertEqual((row['塔名'],row['省份'],row['国保关系']),('罗汉院'+side+'塔','江苏省','组项组成'))
            self.assertIn('982—987',row['断代意见'])
            self.assertTrue({'vgb4','lhcity',source}<=set(row['国保来源键'].split()))
        self.assertNotIn('lhx',group['T0089']['来源键'].split())
        self.assertNotIn('lhscan',group['T0090']['来源键'].split())

    def test_meilang_pair(self):
        group={r['塔ID']:r for r in table('古塔考证') if r['对应原库ID']=='4-0086-3-008'}
        self.assertEqual(set(group),{'T0091','T0092'})
        for key,part in [('T0091','南塔（姐塔）'),('T0092','北塔（妹塔）')]:
            row=group[key]
            self.assertEqual((row['塔名'],row['省份']),('美榔双塔'+part,'海南省'))
            self.assertEqual((row['国保关系'],row['纳入批次']),('组项组成','第四批'))
            self.assertIn('倾向南宋',row['断代意见'])
            self.assertIn('公布为元',row['断代意见'])
            self.assertTrue({'vgb4','mlgov','mlgz','mlwy','i0'}<=set(row['国保来源键'].split()))
        self.assertIn('五层',group['T0091']['异说与证据限度'])
        self.assertIn('皇宋通宝出自灵照墓',group['T0092']['历史与判断依据'])

    def test_miaozhan_vajra_pagoda(self):
        rows=[r for r in table('古塔考证') if r['对应原库ID']=='4-0087-3-009']
        self.assertEqual(len(rows),1)
        r=rows[0]
        self.assertEqual((r['塔ID'],r['省份'],r['塔名']),('T0093','云南省','妙湛寺金刚塔'))
        self.assertEqual((r['国保关系'],r['纳入批次']),('单项列名','第四批'))
        self.assertIn('四隅小塔',r['国保核验说明'])
        self.assertIn('东西砖塔',r['国保核验说明'])
        self.assertIn('1457）始建',r['断代意见'])
        self.assertIn('1458）落成',r['断代意见'])
        self.assertIn('原址抬升2.6米',r['历史与判断依据'])
        self.assertNotIn('4.6米',r['历史与判断依据'])
        self.assertTrue({'mzcx','mzquake','mzlift'}<=set(r['来源键'].split()))
        self.assertTrue({'vgb4','mzgd','mzdong'}<=set(r['国保来源键'].split()))

    def test_shaolin_fawan(self):
        r=next(r for r in table('古塔考证') if r['塔ID']=='T0094')
        self.assertEqual((r['对应原库ID'],r['省份'],r['塔名']),('4-0089-3-011','河南省','法玩禅师塔'))
        self.assertEqual((r['国保关系'],r['纳入批次']),('组项组成','第四批'))
        self.assertIn('154号',r['地点'])
        self.assertIn('791',r['断代意见'])
        self.assertNotIn('790',r['断代意见'])
        self.assertIn('790',r['历史与判断依据'])
        self.assertIn('塔林外',r['国保核验说明'])
        self.assertTrue({'fwink','fwlu','fwplan'}<=set(r['来源键'].split()))
        self.assertTrue({'vgb4','fwlist','fwplan'}<=set(r['国保来源键'].split()))

    def test_wanfotang_pair(self):
        group={r['塔ID']:r for r in table('古塔考证') if r['对应原库ID']=='5-0200-3-006'}
        self.assertEqual(set(group),{'T0095','T0096'})
        for key,name in [('T0095','万佛堂花塔'),('T0096','龄公和尚舍利塔')]:
            row=group[key]
            self.assertEqual((row['省份'],row['塔名']),('北京市',name))
            self.assertEqual((row['国保关系'],row['纳入批次']),('组项组成','第五批'))
            self.assertEqual(row['采用范围'],'仅取时代或区间')
            self.assertTrue({'be1','wfreg','wfdist'}<=set(row['国保来源键'].split()))
            self.assertNotIn('770',row['断代意见'])
        self.assertIn('不晚于1070年',group['T0095']['历史与判断依据'])
        self.assertIn('金末至蒙元早期',group['T0096']['断代意见'])
        self.assertIn('wfletter',group['T0095']['国保来源键'].split())
        self.assertNotIn('wfletter',group['T0096']['国保来源键'].split())

    def test_qingjing_huacheng(self):
        group=[r for r in table('古塔考证') if r['对应原库ID']=='5-0206-3-012']
        self.assertEqual(len(group),1)
        r=group[0]
        self.assertEqual((r['塔ID'],r['省份'],r['塔名']),('T0097','北京市','清净化城塔'))
        self.assertEqual((r['国保关系'],r['纳入批次']),('单项列名','第五批'))
        self.assertIn('共座',r['国保核验说明'])
        self.assertIn('1781',r['断代意见'])
        self.assertIn('1782',r['断代意见'])
        for year in ('1783','1784'):
            self.assertIn(year,r['异说与证据限度'])
            self.assertNotIn(year,r['断代意见'])
        self.assertTrue({'qjins','qjtz','qjnpm','qjwork'}<=set(r['来源键'].split()))
        self.assertTrue({'be1','qjreg','qjex'}<=set(r['国保来源键'].split()))

    def test_youju_pagoda(self):
        group=[r for r in table('古塔考证') if r['对应原库ID']=='5-0212-3-018']
        self.assertEqual(len(group),1)
        r=group[0]
        self.assertEqual((r['塔ID'],r['省份'],r['塔名']),('T0098','河北省','幽居寺塔'))
        self.assertEqual((r['原时代'],r['国保关系'],r['纳入批次']),('唐','单项列名','第五批'))
        self.assertIn('寨头乡砂子洞村',r['地点'])
        self.assertIn('557',r['断代意见'])
        self.assertIn('唐代重修',r['断代意见'])
        self.assertNotIn('556',r['断代意见'])
        self.assertIn('556',r['历史与判断依据'])
        self.assertIn('仍在编制方案',r['历史与判断依据'])
        self.assertTrue({'yjlu','yjimage','yjkg','yjsjz'}<=set(r['来源键'].split()))
        self.assertTrue({'be1','zz0','yjstele'}<=set(r['国保来源键'].split()))

    def test_yuanying_pagoda(self):
        group=[r for r in table('古塔考证') if r['对应原库ID']=='5-0215-3-021']
        self.assertEqual(len(group),1)
        r=group[0]
        self.assertEqual((r['塔ID'],r['省份'],r['塔名']),('T0099','河北省','源影寺塔'))
        self.assertEqual((r['原时代'],r['国保关系'],r['纳入批次']),('金','单项列名','第五批'))
        self.assertIn('始建年代未确',r['断代意见'])
        self.assertIn('新制铁塔刹',r['断代意见'])
        self.assertIn('1541—1550',r['历史与判断依据'])
        self.assertIn('1620',r['历史与判断依据'])
        self.assertIn('七枚宋钱',r['异说与证据限度'])
        self.assertTrue({'yyzhi','yymus','yyseis','yyfix'}<=set(r['来源键'].split()))
        self.assertTrue({'be1','zz0'}<=set(r['国保来源键'].split()))

    def test_puli_pagoda(self):
        group=[r for r in table('古塔考证') if r['对应原库ID']=='5-0217-3-023']
        self.assertEqual(len(group),1)
        r=group[0]
        self.assertEqual((r['塔ID'],r['省份'],r['塔名']),('T0100','河北省','普利寺塔'))
        self.assertEqual((r['原时代'],r['国保关系'],r['纳入批次']),('北宋','单项列名','第五批'))
        self.assertEqual(r['采用范围'],'仅取时代或区间')
        for year in ('1051','1052'):
            self.assertIn(year,r['断代意见'])
        self.assertNotIn('1538',r['断代意见'])
        self.assertIn('1538',r['历史与判断依据'])
        self.assertTrue({'plzhi','plxu','plgate','plplan'}<=set(r['来源键'].split()))
        self.assertTrue({'be1','zz0','plhb'}<=set(r['国保来源键'].split()))

    def test_zhuozhou_pair(self):
        group={r['塔ID']:r for r in table('古塔考证') if r['对应原库ID']=='5-0218-3-024'}
        self.assertEqual(set(group),{'T0101','T0102'})
        for key,name,side in [('T0101','智度寺塔','南塔'),('T0102','云居寺塔','北塔')]:
            row=group[key]
            self.assertEqual((row['省份'],row['塔名']),('河北省',name))
            self.assertIn(side,row['地点'])
            self.assertEqual((row['国保关系'],row['纳入批次']),('组项组成','第五批'))
            self.assertTrue({'be1','zz0','ztlist','zpold'}<=set(row['国保来源键'].split()))
        self.assertIn('1031',group['T0101']['断代意见'])
        self.assertIn('2001年起',group['T0101']['历史与判断依据'])
        for year in ('1037','1038','1092'):
            self.assertIn(year,group['T0102']['断代意见'])
        self.assertNotIn('1110',group['T0102']['断代意见'])
        self.assertIn('2007年起',group['T0102']['历史与判断依据'])
        self.assertNotIn('ztmeng',group['T0102']['来源键'].split())
        self.assertNotIn('ztliao',group['T0101']['来源键'].split())

    def test_nanan_pagoda(self):
        group=[r for r in table('古塔考证') if r['对应原库ID']=='5-0219-3-025']
        self.assertEqual(len(group),1)
        r=group[0]
        self.assertEqual((r['塔ID'],r['省份'],r['塔名']),('T0103','河北省','南安寺塔'))
        self.assertEqual((r['国保关系'],r['纳入批次']),('单项列名','第五批'))
        self.assertEqual(r['采用范围'],'仅取时代或区间')
        self.assertIn('辽代',r['断代意见'])
        for date in ('北魏','1111','1706','1926','1986'):
            self.assertNotIn(date,r['断代意见'])
            self.assertIn(date,r['历史与判断依据'])
        self.assertTrue({'nazhi','nabu','ztscan','naliu','nawk'}<=set(r['来源键'].split()))
        self.assertTrue({'be1','zz0','ztlist'}<=set(r['国保来源键'].split()))

    def test_qinghua_pagoda(self):
        group=[r for r in table('古塔考证') if r['对应原库ID']=='5-0223-3-029']
        self.assertEqual(len(group),1)
        r=group[0]
        self.assertEqual((r['塔ID'],r['省份'],r['塔名']),('T0104','河北省','庆化寺花塔'))
        self.assertIn('庆化寺华塔',r['地点'])
        self.assertEqual((r['国保关系'],r['纳入批次']),('单项列名','第五批'))
        self.assertEqual(r['采用范围'],'仅取时代或区间')
        self.assertIn('辽代',r['断代意见'])
        self.assertIn('单层',r['断代意见'])
        for date in ('1047','1264','1560','2014'):
            self.assertNotIn(date,r['断代意见'])
            self.assertIn(date,r['历史与判断依据'])
        self.assertTrue({'qhbei','qhru','qhls','ztscan','bzg','qhnews'}<=set(r['来源键'].split()))
        self.assertTrue({'be1','zz0','ztlist','zpold','qhgov'}<=set(r['国保来源键'].split()))

    def test_daixian_ayuwang_pagoda(self):
        group=[r for r in table('古塔考证') if r['对应原库ID']=='5-0234-3-040']
        self.assertEqual(len(group),1)
        r=group[0]
        self.assertEqual((r['塔ID'],r['省份'],r['塔名']),('T0105','山西省','阿育王塔'))
        self.assertIn('圆果寺',r['地点'])
        self.assertEqual((r['原时代'],r['国保关系'],r['纳入批次']),('元','单项列名','第五批'))
        self.assertEqual(r['采用范围'],'仅取时代或区间')
        for label in ('前身','覆钵式砖塔','1274','1275'):
            self.assertIn(label,r['断代意见'])
        self.assertNotIn('1276',r['断代意见'])
        for date in ('1683','1693','1694','2005','2006','2008'):
            self.assertIn(date,r['历史与判断依据'])
        self.assertTrue({'aydz','aydh','ayxs','ayeq','ayxz'}<=set(r['来源键'].split()))
        self.assertTrue({'be1','ayart','ayloc'}<=set(r['国保来源键'].split()))

    def test_minghui_pagoda(self):
        group=[r for r in table('古塔考证') if r['对应原库ID']=='5-0237-3-043']
        self.assertEqual(len(group),1)
        r=group[0]
        self.assertEqual((r['塔ID'],r['省份'],r['塔名']),('T0106','山西省','明惠大师塔'))
        self.assertIn('虹霓村',r['地点'])
        self.assertEqual((r['原时代'],r['国保关系'],r['纳入批次']),('五代','单项列名','第五批'))
        self.assertEqual(r['采用范围'],'仅取时代或区间')
        for label in ('877','932','刊刻'):
            self.assertIn(label,r['断代意见'])
        for event in ('2007年右像失窃','2008年左像坠落破损'):
            self.assertIn(event,r['历史与判断依据'])
        self.assertTrue({'mhyang','mhcz','mhhong','mhtz','mhnews'}<=set(r['来源键'].split()))
        self.assertTrue({'be1','mhhong','mhvisit'}<=set(r['国保来源键'].split()))

    def test_fifth_batch_printed_entries(self):
        entries={r['原库ID']:r for r in table('全国项目线索')}
        for serial in (250,281,295,303,314,324,330,338,341,342,352,353,355,356,359):
            row=entries[f'5-{serial:04d}-3-{serial-194:03d}']
            page=16 if serial in (250,281) else 17
            ref=f"刊页{page}第{serial}项，古建筑分类号{serial-194}，{row['国保条目名']}"
            self.assertIn(ref,row['名单核对或补查依据'])
            self.assertIn('file.henan.gov.cn',row['依据网址'])

    def test_jueshan_pagoda(self):
        unit='5-0245-3-051'
        group=[r for r in table('古塔考证') if r['对应原库ID']==unit]
        self.assertEqual(len(group),1)
        r=group[0]
        self.assertEqual((r['塔ID'],r['省份'],r['塔名']),('T0107','山西省','觉山寺塔'))
        self.assertEqual((r['原时代'],r['国保关系'],r['纳入批次']),('辽','单项列名','第五批'))
        self.assertEqual(r['采用范围'],'仅取时代或区间')
        self.assertIn('1089—1090',r['断代意见'])
        self.assertNotIn('483',r['断代意见'])
        for detail in ('重熙七年','晚清补绘','2014年','2015年'):
            self.assertIn(detail,r['历史与判断依据'])
        self.assertTrue({'jsjin','jsmg','jszhi','jsgc'}<=set(r['来源键'].split()))
        self.assertTrue({'be1','jsdt','jslq','jsmg'}<=set(r['国保来源键'].split()))
        self.assertIn('凤凰台',build.load('未拆完')[unit])

    def test_fanzhou_pagoda(self):
        group=[r for r in table('古塔考证') if r['对应原库ID']=='5-0250-3-056']
        self.assertEqual(len(group),1)
        r=group[0]
        self.assertEqual((r['塔ID'],r['省份'],r['塔名']),('T0108','山西省','泛舟禅师塔'))
        self.assertEqual((r['原时代'],r['国保关系'],r['纳入批次']),('唐','单项列名','第五批'))
        self.assertIn('寺北村',r['地点'])
        self.assertIn('贞元九年（793）',r['断代意见'])
        self.assertIn('长庆二年（822）为塔铭镌刻年',r['断代意见'])
        for label in ('789','壬申','792','癸酉','2014','验收'):
            self.assertIn(label,r['历史与判断依据'])
        self.assertTrue({'fz35sy','fz35jg','gdw','fz35xh'}<=set(r['来源键'].split()))
        self.assertTrue({'be1','fz35qn','fz35xh'}<=set(r['国保来源键'].split()))

    def test_kailu_pagoda(self):
        group=[r for r in table('古塔考证') if r['对应原库ID']=='5-0281-3-087']
        self.assertEqual(len(group),1)
        r=group[0]
        self.assertEqual((r['塔ID'],r['省份'],r['塔名']),('T0109','内蒙古自治区','开鲁县佛塔'))
        self.assertEqual((r['原时代'],r['国保关系'],r['纳入批次']),('元','单项列名','第五批'))
        self.assertIn('开鲁白塔',r['地点'])
        self.assertEqual(r['采用范围'],'仅取时代或区间')
        for year in ('1287','1297','1301','1306'):
            self.assertNotIn(year,r['断代意见'])
            self.assertIn(year,r['历史与判断依据'])
        for year in ('1962','1993'):
            self.assertIn(year,r['断代意见'])
        self.assertTrue({'klwy','klwl','kldb','klnews'}<=set(r['来源键'].split()))
        self.assertTrue({'be1','klwl','klx'}<=set(r['国保来源键'].split()))

    def test_huzhen_pagoda(self):
        group=[r for r in table('古塔考证') if r['对应原库ID']=='5-0295-3-101']
        self.assertEqual(len(group),1)
        r=group[0]
        self.assertEqual((r['塔ID'],r['省份'],r['塔名']),('T0110','浙江省','湖镇舍利塔'))
        self.assertEqual((r['原时代'],r['国保关系'],r['纳入批次']),('宋','单项列名','第五批'))
        self.assertIn('始建年代未详',r['断代意见'])
        self.assertIn('1058',r['断代意见'])
        self.assertIn('重建',r['断代意见'])
        for label in ('934','1044','1057','1680','1992'):
            self.assertNotIn(label,r['断代意见'])
            self.assertIn(label,r['历史与判断依据'])
        self.assertTrue({'lhpm','hz37q','hz37z','hz37f'}<=set(r['来源键'].split()))
        self.assertTrue({'be1','hz37jc','hz37ly'}<=set(r['国保来源键'].split()))

    def test_gongchen_pagoda(self):
        group=[r for r in table('古塔考证') if r['对应原库ID']=='5-0303-3-109']
        self.assertEqual(len(group),1)
        r=group[0]
        self.assertEqual((r['塔ID'],r['省份'],r['塔名']),('T0111','浙江省','功臣塔'))
        self.assertEqual((r['原时代'],r['国保关系'],r['纳入批次']),('五代','单项列名','第五批'))
        self.assertEqual(r['国保项目'],'功臣塔及功臣寺遗址')
        self.assertEqual(r['合并序号'],'')
        self.assertEqual(r['采用范围'],'仅取时代或区间')
        self.assertIn('功臣山之奇峰',r['历史与判断依据'])
        self.assertTrue({'be1','h2','gc38yr'}<=set(r['国保来源键'].split()))

    def test_shuixi_inscriptions(self):
        group={r['塔名']:r for r in table('古塔考证') if r['对应原库ID']=='5-0314-3-120'}
        self.assertEqual(set(group),{'大观塔','小方塔'})
        for name,year in [('大观塔','1108'),('小方塔','1161')]:
            r=group[name]
            self.assertEqual((r['省份'],r['国保关系'],r['纳入批次']),('安徽省','组项组成','第五批'))
            self.assertIn(year,r['断代意见'])
            self.assertIn('sx39s2',r['国保来源键'].split())

    def test_batch040(self):
        members=[r for r in table('古塔考证') if 'T0114'<=r['塔ID']<='T0136']
        self.assertEqual(len(members),23)
        self.assertEqual(len({r['对应原库ID'] for r in members}),20)
        self.assertEqual(len({r['省份'] for r in members}),8)
        units={r['原库ID']:r for r in table('全国项目线索')}
        for r in members:
            i=r['对应原库ID']
            n=int(i[2:6])
            page=17 if n<=359 else 18 if n<=437 else 19
            self.assertIn(f'刊页{page}第{n}项',units[i]['名单核对或补查依据'])
            self.assertIn('be1',r['国保来源键'].split())
            self.assertEqual(r['省份'],units[i]['省区'])
        ids={r['塔ID']:r for r in members}
        self.assertIn('954',ids['T0117']['断代意见'])
        self.assertEqual(ids['T0118']['国保关系'],'组项组成')
        self.assertIn('1041',ids['T0129']['历史与判断依据'])
        self.assertEqual(ids['T0129']['原时代'],'唐')
        self.assertIn('758',ids['T0134']['断代意见'])
        self.assertNotIn('758',ids['T0135']['断代意见'])

    def test_batch040_pending(self):
        pending={r['塔ID'] for r in table('国保待核') if 'T0114'<=r['塔ID']<='T0136'}
        self.assertEqual(pending,{'T0121','T0122','T0123','T0134','T0135'})
        for r in table('古塔考证'):
            if r['塔ID'] in pending:
                self.assertEqual((r['母项批次'],r['纳入批次']),('第五批','待核'))
                self.assertTrue(r['待补材料'])

    def test_verified_export(self):
        verified=table('国保核验通过')
        self.assertEqual(verified,[r for r in table('国保身份') if r['纳入严格统计']=='是'])
        self.assertFalse({r['塔ID'] for r in verified} & {r['塔ID'] for r in table('国保待核')})
        self.assertEqual(len(verified)+len(table('国保待核')),len(table('古塔考证')))

    def test_hebei_four_pagodas(self):
        towers={r['塔ID']:r for r in table('古塔考证')}
        for n,unit,name in [(137,'6-0316-3-019','解村兴国寺塔'),(138,'6-0318-3-021','宝云塔'),
                            (139,'6-0319-3-022','修德寺塔'),(140,'6-0320-3-023','庆林寺塔')]:
            r=towers[f'T{n:04d}']
            self.assertEqual((r['对应原库ID'],r['塔名'],r['省份']),(unit,name,'河北省'))
            self.assertEqual((r['国保关系'],r['纳入批次']),('单项列名','第六批'))
            self.assertTrue({'i0','zz0','ztlist'}<=set(r['国保来源键'].split()))
        self.assertIn('710',towers['T0137']['断代意见'])
        self.assertIn('1019',towers['T0139']['断代意见'])
        self.assertEqual(towers['T0139']['采用范围'],'分期采用')

    def test_batch041(self):
        batch=[r for r in table('古塔考证') if 'T0137'<=r['塔ID']<='T0157']
        self.assertEqual(len(batch),21)
        self.assertEqual(len({r['对应原库ID'] for r in batch}),20)
        self.assertEqual({r['省份'] for r in batch},{'河北省','山西省','辽宁省','上海市','江苏省'})
        for r in batch:
            self.assertEqual(r['母项批次'],'第六批')
            self.assertIn('i0',r['国保来源键'].split())
        self.assertEqual({r['塔名'] for r in batch if r['纳入严格统计']=='否'},
                         {'泽公和尚灵塔','妙道寺东塔','妙道寺西塔'})
        self.assertIn('6-0317-3-020',build.load('未拆完'))
        self.assertEqual([r['已有考证ID'] for r in table('下一批')
                          if r['原库ID']=='6-0317-3-020'],['T0141'])

    def test_batch041_evidence_limits(self):
        t={r['塔ID']:r for r in table('古塔考证')}
        self.assertEqual(t['T0144']['原时代'],'辽')
        self.assertIn('金',t['T0144']['断代意见'])
        self.assertNotIn('1069',t['T0147']['断代意见'])
        self.assertIn('1069',t['T0148']['断代意见'])
        for year in ('1916','1976'):
            self.assertIn(year,t['T0153']['历史与判断依据'])
        for year in ('1023','1026','1031','1032'):
            self.assertIn(year,t['T0155']['历史与判断依据'])
        self.assertEqual(t['T0156']['原时代'],'宋至清')
        self.assertIn('1292',t['T0156']['历史与判断依据'])
        self.assertIn('推断',t['T0157']['断代意见'])

    def test_batch042_identity(self):
        batch=[r for r in table('古塔考证') if 'T0158'<=r['塔ID']<='T0181']
        self.assertEqual(len(batch),24)
        self.assertEqual(len({r['对应原库ID'] for r in batch}),20)
        self.assertEqual({r['省份'] for r in batch},
                         {'江苏省','浙江省','安徽省','福建省','江西省','山东省','河南省'})
        for r in batch:
            self.assertEqual(r['母项批次'],'第六批')
            self.assertIn('i0',r['国保来源键'].split())
        self.assertEqual([r['塔名'] for r in batch if r['纳入严格统计']=='否'],
                         ['真如寺道膺禅师塔'])
        group=[r for r in batch if r['对应原库ID']=='6-0603-3-306']
        self.assertEqual({r['塔名'] for r in group},
                         {'慈云塔','嘉祐寺塔','大圣寺塔','无为寺塔','宝福院塔'})
        for r in group:
            self.assertEqual(r['国保关系'],'组项组成')
            self.assertIn('b42jp',r['国保来源键'].split())
        for unit in ('6-0582-3-285','6-0601-3-304'):
            self.assertIn(unit,build.load('未拆完'))

    def test_batch042_inscriptions_and_repairs(self):
        t={r['塔ID']:r for r in table('古塔考证')}
        self.assertIn('重修',t['T0158']['断代意见'])
        self.assertIn('砖铭',t['T0159']['断代意见'])
        self.assertIn('推考',t['T0162']['断代意见'])
        self.assertEqual(t['T0165']['采用范围'],'时代未决')
        for year in ('1097','1134'):
            self.assertIn(year,t['T0170']['断代意见'])
        self.assertIn('四年',t['T0171']['历史与判断依据'])
        self.assertIn('上三层',t['T0177']['断代意见'])
        for event in ('三月二十一日毕功','六月廿七日','2025年验收合格'):
            self.assertIn(event,t['T0179']['历史与判断依据'])
        self.assertIn('铸铁塔刹',t['T0180']['历史与判断依据'])

    def test_batch043_first_nine(self):
        t={r['塔ID']:r for r in table('古塔考证')}
        rows=[t[f'T{i:04d}'] for i in range(182,191)]
        self.assertEqual(len({r['对应原库ID'] for r in rows}),9)
        self.assertEqual([r['省份'] for r in rows],['河南省']*5+['湖北省']*3+['广东省'])
        for r in rows:
            self.assertEqual(r['国保关系'],'单项列名')
            self.assertEqual(r['母项批次'],'第六批')
            self.assertIn('i0',r['国保来源键'].split())
        self.assertEqual(t['T0183']['原时代'],'金')
        self.assertIn('692',t['T0183']['断代意见'])
        self.assertIn('1615',t['T0184']['断代意见'])
        self.assertIn('1567',t['T0185']['断代意见'])
        self.assertEqual(t['T0186']['原时代'],'明')
        self.assertIn('1032',t['T0186']['断代意见'])
        self.assertIn('复建',t['T0187']['断代意见'])
        self.assertEqual(t['T0190']['原时代'],'宋')

    def test_batch043_temple_groups_and_dates(self):
        batch=[r for r in table('古塔考证') if 'T0182'<=r['塔ID']<='T0204']
        self.assertEqual(len(batch),23)
        self.assertEqual(len({r['对应原库ID'] for r in batch}),20)
        for unit,names,key in [
            ('6-0698-3-401',{'云居院塔','镇国寺塔','正觉寺塔'},'c43sa'),
            ('6-0739-3-442',{'惠光寺塔','常乐寺塔'},'d43kp1')]:
            group=[r for r in batch if r['对应原库ID']==unit]
            self.assertEqual({r['塔名'] for r in group},names)
            for r in group:
                self.assertEqual(r['国保关系'],'组项组成')
                self.assertIn(key,r['国保来源键'].split())
        self.assertIn('6-0738-3-441',build.load('未拆完'))
        t={r['塔ID']:r for r in batch}
        self.assertIn('敖平镇',t['T0196']['地点'])
        for year in ('1202','1204'):
            self.assertIn(year,t['T0198']['断代意见'])
        self.assertIn('西寺塔',t['T0202']['地点'])
        self.assertIn('东寺塔',t['T0203']['地点'])
        self.assertIn('1883',t['T0203']['断代意见'])

    def test_batch044_identity_and_reuse(self):
        allrows=table('古塔考证')
        batch=[r for r in allrows if 'T0205'<=r['塔ID']<='T0234']
        self.assertEqual(len(batch),30)
        self.assertEqual(len({r['对应原库ID'] for r in batch}),20)
        self.assertEqual({r['塔ID'] for r in batch if r['纳入严格统计']=='否'},
                         {'T0206','T0207','T0213','T0215','T0230','T0231'})
        fawang=[r['塔ID'] for r in allrows if r['对应原库ID']=='5-0356-3-162']
        self.assertEqual(fawang,['T0025','T0205','T0206','T0207','T0208','T0209'])
        self.assertIn('6-0805-3-508',build.load('未拆完'))
        for r in batch:
            key={'第五批':'be1','第六批':'i0','第七批':'h2'}[r['母项批次']]
            self.assertIn(key,r['国保来源键'].split())
            self.assertTrue(r['省份'])

    def test_batch044_multiple_dates(self):
        t={r['塔ID']:r for r in table('古塔考证')}
        self.assertEqual(t['T0208']['原时代'],'唐')
        self.assertIn('1316',t['T0208']['断代意见'])
        self.assertIn('重建',t['T0219']['断代意见'])
        self.assertIn('1107',t['T0225']['断代意见'])
        self.assertIn('1558',t['T0227']['断代意见'])
        self.assertEqual(t['T0230']['采用范围'],'时代未决')
        self.assertEqual(t['T0231']['采用范围'],'时代未决')
        self.assertEqual(t['T0232']['原时代'],'清')
        self.assertIn('1820',t['T0232']['断代意见'])
        for key in ('T0233','T0234'):
            self.assertEqual(t[key]['母项批次'],'第七批')
            self.assertEqual(t[key]['省份'],'北京市')

    def test_batch045_first_six(self):
        t={r['塔ID']:r for r in table('古塔考证')}
        for i,province in enumerate(['北京市']*2+['天津市']+['河北省']*3,235):
            r=t['T%04d'%i]
            self.assertEqual(r['省份'],province)
            self.assertEqual(r['母项批次'],'第七批')
            self.assertEqual(r['国保关系'],'单项列名')
            self.assertIn('h2',r['国保来源键'].split())
        self.assertIn('石函纪年',t['T0237']['断代意见'])
        self.assertIn('待核',t['T0238']['断代意见'])
        self.assertIn('西南',t['T0240']['历史与判断依据'])
        self.assertIn('西北',t['T0240']['历史与判断依据'])

    def test_batch045_group_evidence_and_dates(self):
        t={r['塔ID']:r for r in table('古塔考证')}
        rows=[t['T%04d'%i] for i in range(235,259)]
        self.assertEqual(len({r['对应原库ID'] for r in rows}),20)
        self.assertTrue(all('h2' in r['国保来源键'].split() for r in rows))
        self.assertEqual([r['塔ID'] for r in rows if r['国保关系']=='组项组成'],
                         ['T0245','T0246','T0250','T0251','T0252','T0253'])
        self.assertEqual(t['T0253']['省份'],'河北省')
        self.assertIn('元代',t['T0253']['断代意见'])
        self.assertIn('1536',t['T0255']['断代意见'])
        self.assertIn('1923',t['T0255']['异说与证据限度'])
        self.assertEqual(t['T0257']['原时代'],'唐')
        self.assertIn('966',t['T0257']['断代意见'])
        self.assertIn('庚申朔',t['T0258']['历史与判断依据'])

    def test_batch046_identity(self):
        rows=[r for r in table('古塔考证') if 'T0259'<=r['塔ID']<='T0281']
        self.assertEqual(len(rows),23)
        self.assertEqual(len({r['对应原库ID'] for r in rows}),20)
        self.assertEqual([r['省份'] for r in rows],['山西省']*18+['辽宁省']*5)
        self.assertTrue(all('h2' in r['国保来源键'].split() for r in rows))
        self.assertEqual([r['塔ID'] for r in rows if r['国保关系']=='组项组成'],['T0268','T0269'])
        self.assertEqual([r['塔ID'] for r in rows if r['纳入严格统计']=='否'],
                         ['T0273','T0274','T0275'])
        for r,year in zip(rows[14:17],['1305','1350','1353']):
            self.assertEqual(r['国保关系'],'组内单体待核')
            self.assertEqual(r['对应原库ID'],'7-0803-3-101')
            self.assertIn(year,r['断代意见'])
            self.assertTrue(r['待补材料'])

    def test_batch046_distinct_events(self):
        t={r['塔ID']:r for r in table('古塔考证')}
        self.assertIn('覆钵',t['T0259']['断代意见'])
        self.assertIn('1087',t['T0262']['断代意见'])
        self.assertIn('995',t['T0268']['断代意见'])
        self.assertNotIn('995',t['T0269']['断代意见'])
        for y in ('1125','1158','1576','1616'):
            self.assertIn(y,t['T0272']['历史与判断依据'])
        self.assertIn('1092',t['T0278']['断代意见'])
        self.assertEqual(t['T0280']['原时代'],'辽')
        self.assertIn('待证',t['T0280']['断代意见'])
        self.assertIn('24.4',t['T0281']['历史与判断依据'])

    def test_batch047_first_nine(self):
        t={r['塔ID']:r for r in table('古塔考证')}
        rows=[t['T%04d'%i] for i in range(282,291)]
        self.assertEqual(len({r['对应原库ID'] for r in rows}),8)
        for r in rows:
            self.assertEqual(r['省份'],'辽宁省')
            self.assertEqual(r['母项批次'],'第七批')
            self.assertIn('h2',r['国保来源键'].split())
            self.assertEqual(r['纳入严格统计'],'是')
        self.assertEqual([r['塔ID'] for r in rows if r['国保关系']=='组项组成'],
                         ['T0287','T0288'])
        self.assertIn('西塔',t['T0287']['塔名'])
        self.assertIn('东塔',t['T0288']['塔名'])
        self.assertIn('1023',t['T0289']['断代意见'])
        self.assertIn('1044',t['T0290']['断代意见'])
        for year in ('1637','1640','1641'):
            self.assertIn(year,t['T0290']['历史与判断依据'])

    def test_batch047_full(self):
        t={r['塔ID']:r for r in table('古塔考证')}
        rows=[t['T%04d'%i] for i in range(282,304)]
        self.assertEqual(len({r['对应原库ID'] for r in rows}),20)
        self.assertEqual([r['省份'] for r in rows],['辽宁省']*13+['吉林省']+['江苏省']*8)
        self.assertEqual([r['塔ID'] for r in rows if r['国保关系']=='组项组成'],
                         ['T0287','T0288','T0291','T0292'])
        self.assertIn('天祚',t['T0291']['断代意见'])
        self.assertNotIn('天祚',t['T0292']['断代意见'])
        self.assertIn('1206',t['T0294']['断代意见'])
        self.assertIn('1993',t['T0298']['断代意见'])
        self.assertIn('1078',t['T0302']['断代意见'])
        self.assertIn('1306',t['T0303']['断代意见'])

    def test_batch048_membership(self):
        t={r['塔ID']:r for r in table('古塔考证')}
        rows=[t['T%04d'%i] for i in range(304,336)]
        self.assertEqual(len({r['对应原库ID'] for r in rows}),20)
        self.assertEqual([r['省份'] for r in rows],['江苏省']*2+['浙江省']*26+['安徽省']*4)
        self.assertTrue(all('h2' in r['国保来源键'].split() for r in rows))
        pending={'T0313'} | {'T%04d'%i for i in range(319,330)}
        self.assertEqual({r['塔ID'] for r in rows if r['纳入严格统计']=='否'},pending)
        for key in pending:
            self.assertEqual(t[key]['国保关系'],'组内单体待核')
            self.assertEqual(t[key]['采用范围'],'时代未决')
            self.assertTrue(t[key]['待补材料'])
        for unit,count in [('7-0989-3-287',2),('7-0994-3-292',2),
                           ('7-1000-3-298',4),('7-1002-3-300',7)]:
            self.assertEqual(len({r['塔名'] for r in rows if r['对应原库ID']==unit}),count)

    def test_batch048_chronology(self):
        t={r['塔ID']:r for r in table('古塔考证')}
        self.assertIn('第一层',t['T0311']['断代意见'])
        self.assertIn('壬申',t['T0314']['历史与判断依据'])
        self.assertNotIn('元祐五年',t['T0314']['断代意见']+t['T0314']['历史与判断依据'])
        for n in [323,324,328]:
            self.assertIn('1999',t['T%04d'%n]['断代意见'])
        for n in [325,326,327,329]:
            self.assertIn('推',t['T%04d'%n]['断代意见'])
        self.assertIn('癸亥',t['T0330']['历史与判断依据'])
        self.assertIn('1159',t['T0333']['断代意见'])

    def test_batch049_same_name_different_pages(self):
        lines=(build.root/'第049批分工.md').read_text(encoding='utf-8').splitlines()
        rows=[[col.strip() for col in line.split('|')[1:-1]]
              for line in lines if line.startswith('| 049')]
        self.assertEqual(len(rows),20)
        self.assertEqual(len({row[1] for row in rows}),20)
        self.assertEqual({row[1]:(row[2],row[4]) for row in rows if row[3]=='兴国寺塔'},
                         {'7-1138-3-436':('山东省聊城市高唐县','64'),
                          '7-1163-3-461':('河南省许昌市鄢陵县','65')})

    def test_batch049_anhui_fujian(self):
        t={r['塔ID']:r for r in table('古塔考证')}
        rows=[t['T%04d'%i] for i in range(336,341)]
        self.assertEqual([r['省份'] for r in rows],['安徽省']*2+['福建省']*3)
        self.assertEqual([r['塔名'] for r in rows],
                         ['仙人塔','法云寺塔','龙华双塔东塔','龙华双塔西塔','罗星塔'])
        self.assertTrue(all(r['纳入严格统计']=='是' and
                            'h2' in r['国保来源键'].split() for r in rows))
        self.assertEqual(len({r['对应原库ID'] for r in rows}),4)
        for r,term in zip(rows,['绍兴十三年','明代','24.56米','25.66米','1761']):
            self.assertIn(term,r['历史与判断依据'])
        for r in rows[2:4]:
            self.assertEqual(r['国保关系'],'组项组成')
            self.assertEqual(r['对应原库ID'],'7-1074-3-372')

    def test_batch049_complete(self):
        t={r['塔ID']:r for r in table('古塔考证')}
        rows=[t['T%04d'%i] for i in range(336,363)]
        self.assertEqual(len({r['对应原库ID'] for r in rows}),20)
        self.assertEqual([r['省份'] for r in rows],
                         ['安徽省']*2+['福建省']*8+['江西省']*6+['山东省']*8+['河南省']*3)
        pending={'T%04d'%i for i in range(341,348)} | {'T0360','T0361'}
        self.assertEqual({r['塔ID'] for r in rows if r['纳入严格统计']=='否'},pending)
        self.assertTrue(all(t[q]['待补材料'] and t[q]['国保关系']=='组内单体待核' for q in pending))
        self.assertEqual({r['塔ID']:r['对应原库ID'] for r in rows if r['塔名']=='兴国寺塔'},
                         {'T0354':'7-1138-3-436','T0362':'7-1163-3-461'})
        for key in ['T0346','T0347']:
            self.assertIn(t[key]['塔名'],t[key]['国保项目'])
            self.assertIn('实名',t[key]['国保核验说明'])
        self.assertIn('b49b',t['T0348']['来源键'].split())
        self.assertNotIn('b',t['T0348']['来源键'].split())

    def test_batch049_inscriptions(self):
        t={r['塔ID']:r for r in table('古塔考证')}
        for key,term in [('T0341','1323'),('T0343','1361'),('T0343','1284'),
                         ('T0355','元丰四年'),('T0356','1063'),('T0357','1984')]:
            self.assertIn(term,t[key]['历史与判断依据'])
        self.assertNotIn('750',t['T0360']['断代意见'])
        self.assertIn('750',t['T0361']['断代意见'])
        self.assertIn('天宝九载',t['T0361']['历史与判断依据'])

    def test_batch050_membership_and_dates(self):
        t={r['塔ID']:r for r in table('古塔考证')}
        rows=[t['T%04d'%i] for i in range(363,384)]
        self.assertEqual(len({r['对应原库ID'] for r in rows}),20)
        self.assertEqual([r['省份'] for r in rows],['河南省']*14+['湖北省']*4+['湖南省']*3)
        self.assertTrue(all(r['纳入严格统计']=='是' and 'h2' in r['国保来源键'].split() for r in rows))
        for key,side,height in [('T0364','东塔','四层'),('T0365','西塔','七层')]:
            self.assertIn(side,t[key]['塔名'])
            self.assertIn(height,t[key]['断代意见'])
            self.assertEqual(t[key]['对应原库ID'],'7-1165-3-463')
        self.assertEqual(t['T0377']['采用范围'],'时代未决')
        self.assertIn('省保名录却列元',t['T0377']['历史与判断依据'])
        self.assertEqual(t['T0377']['原时代'],'宋')
        self.assertIn('塔林遗址',build.load('未拆完')['7-1172-3-470'])
        self.assertEqual(sum(r['对应原库ID']=='7-1172-3-470' for r in rows),1)

    def test_batch050_sources(self):
        t={r['塔ID']:r for r in table('古塔考证')}
        for key,term in [('T0366','迁葬'),('T0370','裴村'),('T0372','崇祯元年'),
                         ('T0373','甲寅'),('T0376','商水'),('T0383','疊藿')]:
            r=t[key]
            self.assertIn(term,r['历史与判断依据']+r['地点'])
        self.assertIn('1242',t['T0381']['历史与判断依据'])
        self.assertIn('1963',t['T0378']['断代意见'])
        self.assertIn('1984',t['T0379']['断代意见'])

    def test_batch051_first_group(self):
        t={r['塔ID']:r for r in table('古塔考证')}
        rows=[t['T%04d'%i] for i in range(384,391)]
        self.assertEqual([r['省份'] for r in rows],
                         ['湖南省','广东省','广西壮族自治区','广西壮族自治区','海南省','四川省','四川省'])
        self.assertEqual({r['塔ID'] for r in rows if r['纳入严格统计']=='否'},{'T0386','T0387'})
        for key in ['T0386','T0387']:
            self.assertEqual(t[key]['对应原库ID'],'7-1283-3-581')
            self.assertTrue(t[key]['待补材料'])
        self.assertIn('大圆',build.load('未拆完')['7-1283-3-581'])
        self.assertEqual(t['T0389']['国保关系'],'组项组成')
        self.assertIn('1941',t['T0389']['历史与判断依据'])
        self.assertIn('F4',t['T0390']['历史与判断依据'])

    def test_batch051_sichuan_yunnan_shaanxi(self):
        t={r['塔ID']:r for r in table('古塔考证')}
        rows=[t['T%04d'%i] for i in range(391,406)]
        self.assertEqual(len({r['对应原库ID'] for r in rows}),14)
        self.assertEqual([r['省份'] for r in rows],['四川省']*9+['云南省']*3+['陕西省']*3)
        self.assertTrue(all(r['纳入严格统计']=='是' and 'h2' in r['国保来源键'].split() for r in rows))
        self.assertEqual({r['塔ID'] for r in rows if r['采用范围']=='时代未决'},
                         {'T0395','T0403','T0405'})
        for key,place in [('T0401','章驮乡'),('T0402','忙畔街道')]:
            self.assertIn(place,t[key]['历史与判断依据'])
            self.assertEqual(t[key]['对应原库ID'],'7-1377-3-675')
            self.assertEqual(t[key]['国保关系'],'组项组成')
            self.assertIn('d51f',t[key]['国保来源键'].split())
        self.assertIn('眉县',t['T0405']['地点'])
        self.assertNotIn('扶风',t['T0405']['地点'])
        self.assertIn('第5项亦列眉县国保',t['T0405']['国保核验说明'])

    def test_batch051_later_repairs(self):
        t={r['塔ID']:r for r in table('古塔考证')}
        for key,term in [('T0391','委托'),('T0393','1228'),('T0394','雁塔题名'),
                         ('T0397','1934'),('T0398','1798'),('T0398','1801'),
                         ('T0399','1832'),('T0399','1833'),('T0405','0.62米')]:
            self.assertIn(term,t[key]['历史与判断依据'])
        self.assertIn('依据不足',t['T0394']['断代意见'])

    def test_batch052_shaanxi_table_rows(self):
        t={r['塔ID']:r for r in table('古塔考证')}
        rows=[t['T%04d'%i] for i in range(406,426)]
        self.assertEqual(len({r['对应原库ID'] for r in rows}),20)
        self.assertEqual([r['省份'] for r in rows],['陕西省']*16+['甘肃省']*4)
        self.assertTrue(all(r['国保关系']=='单项列名' and r['纳入严格统计']=='是'
                            and 'h2' in r['国保来源键'].split() for r in rows))
        refs={r['塔ID']:r['定位及用途'] for r in table('国保出处') if r['来源键']=='d51sx'}
        for key,place in [('T0405','宝鸡市眉县'),('T0409','咸阳市武功县'),
                          ('T0412','印台区'),('T0415','西安市鄠邑区')]:
            self.assertIn(place,refs[key])
            self.assertNotIn('省保',refs[key])
        self.assertIn('序3神德寺塔属耀州区',refs['T0412'])

    def test_batch052_tower_specific_evidence(self):
        t={r['塔ID']:r for r in table('古塔考证')}
        self.assertEqual(t['T0408']['采用范围'],'时代未决')
        for key,term in [('T0407','1986'),('T0411','1984至1986'),('T0417','八边九层'),
                         ('T0417','六角九层'),('T0418','铁狮'),('T0423','1832'),
                         ('T0423','1879'),('T0425','1008')]:
            self.assertIn(term,t[key]['历史与判断依据'])
        self.assertNotIn('1986',t['T0413']['断代意见'])
        self.assertIn('神德寺塔',t['T0412']['异说与证据限度'])
        for kind in ['国保出处','逐塔出处']:
            for r in table(kind):
                self.assertNotIn('accesscode=',r['网址'].lower())
                self.assertNotIn('rewritten summary',r['网址'])

    def test_batch053_registration_and_scope(self):
        t={r['塔ID']:r for r in table('古塔考证')}
        rows=[t['T%04d'%i] for i in range(426,441)]
        self.assertEqual(len({r['对应原库ID'] for r in rows}),14)
        self.assertEqual([r['省份'] for r in rows],['甘肃省']*5+['宁夏回族自治区']*4+
                         ['山东省','河南省','陕西省','河北省','河北省','山西省'])
        self.assertEqual([r['塔ID'] for r in rows if r['纳入严格统计']=='否'],['T0429','T0430'])
        for i,r in enumerate(rows):
            self.assertIn('h2' if i<12 else 'bh1',r['国保来源键'].split())
        for key,direction in [('T0429','现西侧一号'),('T0430','现东侧二号')]:
            self.assertEqual(t[key]['国保关系'],'组内单体待核')
            self.assertIn(direction,t[key]['待补材料'])
        self.assertEqual(t['T0435']['采用范围'],'时代未决')
        self.assertEqual(t['T0435']['国保关系'],'组项组成')

    def test_batch053_chronology(self):
        t={r['塔ID']:r for r in table('古塔考证')}
        for key,term in [('T0427','施砖'),('T0431','政和通宝'),('T0433','十四级'),
                         ('T0436','勍公'),('T0437','崇祯二年'),('T0438','元祐六年'),
                         ('T0439','万历二十三年重修'),('T0440','康熙四十四年')]:
            self.assertIn(term,t[key]['历史与判断依据'])

    def test_batch053_shanxi(self):
        t={r['塔ID']:r for r in table('古塔考证')}
        rows=[t['T%04d'%i] for i in range(441,449)]
        self.assertTrue(all(r['省份']=='山西省' and 'bh1' in r['国保来源键'].split() for r in rows))
        self.assertEqual([r['纳入严格统计'] for r in rows],['否']*3+['是']*5)
        self.assertEqual([r['对应原库ID'] for r in rows[:3]],['8-0207-3-010']*3)
        for r,term in zip(rows[:3],['天宝十三载','同光三年','隋仁寿二年']):
            self.assertIn(term,r['历史与判断依据'])
            self.assertTrue(r['待补材料'])
        self.assertIn('1564',t['T0446']['断代意见'])
        self.assertIn('1563',t['T0446']['异说与证据限度'])
        self.assertEqual(t['T0448']['国保关系'],'组项组成')

    def test_documented_totals_match_exports(self):
        history=len(table('逐塔出处'))
        status=len(table('国保出处'))
        total=len(table('古塔考证'))
        passed=len(table('国保核验通过'))
        pending=len(table('国保待核'))
        todo=len(table('下一批'))
        readme=(build.root/'README.md').read_text(encoding='utf-8')
        guide=(build.root/'使用说明.md').read_text(encoding='utf-8')
        for doc,terms in [(readme,[f'**{total} 份逐塔档案**',f'**{passed} 座**',
                                  f'历史考证有 {history} 条引用',f'国保核验有 {status} 条引用',
                                  f'**{pending} 座待核**',f'| {todo} 条仍需调查']),
                          (guide,[f'共 {total} 份档案',f'共 {passed} 座',f'、{history} 条塔与资料',
                                  f'本版有 {status} 条国保引用',f'[{pending} 座待核]',
                                  f'列出 {todo} 条主线待办'])]:
            for term in terms:
                self.assertTrue(term in doc,term)

    def test_batch054_groups(self):
        t={r['塔ID']:r for r in table('古塔考证')}
        rows=[t['T%04d'%i] for i in range(449,473)]
        self.assertEqual(len({r['对应原库ID'] for r in rows}),20)
        self.assertTrue(all(r['省份'] and 'bh1' in r['国保来源键'].split() for r in rows))
        self.assertEqual([r['纳入严格统计'] for r in rows],['是']*23+['否'])
        for unit,count in [('8-0275-3-078',4),('8-0279-3-082',2)]:
            parts=[r for r in rows if r['对应原库ID']==unit]
            self.assertEqual(len({r['塔名'] for r in parts}),count)
            self.assertTrue(all(r['国保关系']=='组项组成' for r in parts))
        self.assertEqual(t['T0470']['塔名'],'郓城观音寺塔')
        self.assertIn('筠溪和公',t['T0472']['待补材料'])

    def test_batch054_distinguish_dates(self):
        t={r['塔ID']:r for r in table('古塔考证')}
        for key,term in [('T0452','首次修塔'),('T0457','绍定戊子'),('T0458','巽峰才开基'),
                         ('T0459','戊申五月告成'),('T0461','董役'),('T0466','金盒')]:
            self.assertIn(term,t[key]['历史与判断依据'])
        self.assertIn('未验收',t['T0458']['历史与判断依据'])
        self.assertIn('2002年重造',t['T0466']['断代意见'])
        self.assertNotIn('1031',t['T0467']['断代意见'])

    def test_batch055_last_unstudied_projects(self):
        t={r['塔ID']:r for r in table('古塔考证')}
        rows=[t['T%04d'%i] for i in range(473,487)]
        self.assertEqual(len({r['对应原库ID'] for r in rows}),14)
        self.assertEqual([r['省份'] for r in rows],['河南省']*2+['湖北省']*2+['广东省']*2+
                         ['广西壮族自治区']*2+['云南省']+['陕西省']*4+['甘肃省'])
        self.assertTrue(all(r['纳入严格统计']=='是' and 'bh1' in r['国保来源键'].split() for r in rows))
        self.assertEqual(t['T0481']['国保关系'],'组项组成')
        self.assertEqual(t['T0484']['采用范围'],'时代未决')
        self.assertIn('1609',t['T0485']['断代意见'])
        self.assertIn('咸丰',t['T0475']['异说与证据限度'])
        self.assertIn('1793',t['T0476']['断代意见'])
        self.assertIn('2006年11月竣工',t['T0482']['断代意见'])
        self.assertIn('圣佛寺塔',t['T0483']['异说与证据限度'])
        self.assertIn('33米',t['T0486']['异说与证据限度'])

    def test_archived_source_urls(self):
        for path in (build.root/'资料'/'已复核').glob('*.json'):
            for key,src in json.loads(path.read_text(encoding='utf-8'))['sources'].items():
                self.assertNotRegex(src['url'],r'\s|rewritten summary of|[?&](?:token|accessCode)=',key)

    def test_batch056_first_group(self):
        t={r['塔ID']:r for r in table('古塔考证')}
        rows=[t['T%04d'%i] for i in range(487,491)]
        self.assertEqual([r['省份'] for r in rows],['北京市','北京市','青海省','河南省'])
        self.assertEqual([r['国保关系'] for r in rows],['组内单体待核']*3+['组项组成'])
        self.assertTrue(all(r['待补材料'] and 'ba0' in r['国保来源键'].split() for r in rows[:3]))
        self.assertIn('fxrz',rows[-1]['国保来源键'].split())
        self.assertIn('乾宁五年四月',rows[1]['历史与判断依据'])
        self.assertIn('1948',rows[2]['断代意见'])
        self.assertIn('明清',rows[-1]['断代意见'])

    def test_shuimu_pagoda_distinct_from_north_ridge(self):
        t={r['塔ID']:r for r in table('古塔考证')}['T0201']
        self.assertNotIn('渊公塔',t['地点'])
        self.assertIn('大理国',t['断代意见'])
        self.assertNotIn('1220',t['断代意见'])
        self.assertIn('北岗',t['历史与判断依据'])
        self.assertIn('s56stele',t['来源键'].split())
        self.assertEqual(t['纳入严格统计'],'是')

    def test_status(self):
        result=subprocess.run([sys.executable,str(build.root/'study.py'),'--status'],text=True,
                              stdout=subprocess.PIPE,check=True)
        for r in table('国保待核'):
            self.assertIn(r['塔ID']+' '+r['省份']+' '+r['塔名'],result.stdout)

    def test_resume(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(study,'root',Path(tmp)),patch('shutil.which',return_value='codex'):
            p=Path(tmp)
            (p/'下一批.csv').write_bytes((build.root/'下一批.csv').read_bytes())
            key,prompt=study.prepare(None)
            with patch('subprocess.run',side_effect=subprocess.TimeoutExpired('codex',1200)),self.assertRaises(SystemExit):
                study.run_once(key,prompt)
            self.assertEqual(study.latest()[key]['status'],'超时')
            self.assertNotEqual(study.prepare(None)[0],key)
            self.assertEqual(study.prepare(key)[0],key)
            with patch('subprocess.run',return_value=subprocess.CompletedProcess([],0,stdout='{"records":[]}')):
                study.run_once(key,prompt)
            self.assertEqual(study.latest()[key]['status'],'待补证')
            self.assertTrue(list((p/'草稿').glob('*.json')))
            self.assertFalse((p/'资料').exists())

if __name__=='__main__':
    unittest.main()
