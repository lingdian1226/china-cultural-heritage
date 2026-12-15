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
            for file in dst.rglob('*'):
                if file.is_file():
                    self.assertEqual(file.read_bytes(),(build.root/file.relative_to(dst)).read_bytes(),file.name)

    def test_record_links(self):
        towers={r['塔ID']:r for r in table('古塔考证')}
        self.assertIn('原十五层、现存十三层',towers['T0004']['异说与证据限度'])
        ids=[k for k,v in towers.items() if v['对应原库ID']=='1-0066-3-019']
        self.assertTrue(set(['T0031','T0032','T0037','T0038','T0039','T0040']).issubset(ids))
        self.assertEqual(towers['T0027']['归并原库ID'],'6-0810-3-513')
        todo={r['原库ID'] for r in table('下一批')}
        self.assertTrue(set(build.load('未拆完')).issubset(todo))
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
