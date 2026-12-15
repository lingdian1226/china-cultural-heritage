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
            for name in ['国保身份.csv','国保待核.csv','国保出处.csv','逐塔考证.md','古塔考证.csv','古塔考证.json']:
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
