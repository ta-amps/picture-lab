"""Exercise the measurement and persistence contracts in isolated temporary directories."""
import unittest
from pathlib import Path
import sys,os,tempfile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from journal import *
from metrics import *
from policy import *
from lab import convergence
class LedgerTests(unittest.TestCase):
 def setUp(self):
  self.home=tempfile.TemporaryDirectory();self.root=Path(self.home.name)
  self.db=Journal(self.root,Budget(floor=0))
 def tearDown(self):self.db.close();self.home.cleanup()
 def result(self,p):
  atomic(p/'frame','test');return {'score':3},['frame']
 def test_dedup_tamper_and_noop(self):
  j={'lens':.3};out=self.db.execute('a',j,self.result)
  self.assertEqual(self.db.execute('b',dict(j),None),out)
  self.assertEqual(len(self.db.items()),1)
  p=self.root/'evidence'/out['id']/'frame';p.write_bytes(b'badd')
  self.db.recover();self.assertEqual(self.db.items()[0]['phase'],'waiting')
  self.db.execute('a',j,self.result)
  self.assertEqual(p.read_bytes(),b'test');self.assertEqual(self.db.items()[0]['attempts'],2)
 def test_configuration_collision_guard(self):
  a=self.db.execute('a',{'x':1},self.result)
  p=self.root/'evidence'/a['id']/'receipt.json'
  x=read(p);x['config']['x']=2;dump(p,x)
  self.assertIsNone(self.db.load(a['id']))
  self.assertNotEqual(uid(x['config']),a['id'])
 def test_interrupted_before_receipt(self):
  j={'x':1};k=self.db.queue('a',j);self.db.transition(k,'running','open')
  out=self.root/'evidence'/k;out.mkdir(parents=True);atomic(out/'frame','incomplete')
  self.db.recover();self.assertEqual(self.db.items()[0]['phase'],'waiting')
  self.db.execute('a',j,self.result);self.assertEqual((out/'frame').read_text(),'test')
 def test_abrupt_exit_and_file_commit(self):
  # A child exits after recording running, with a second uncommitted change in the WAL.
  key=self.db.queue('test',{'key':4})
  code="""import sqlite3,sys,os
d=sqlite3.connect(sys.argv[1])
d.execute("update jobs set phase='running'");d.commit()
d.execute("update jobs set phase='done'");os._exit(17)
"""
  self.assertEqual(subprocess.run([sys.executable,'-c',code,self.root/'trials.sqlite3']).returncode,17)
  self.assertEqual(self.db.items()[0]['phase'],'running')
  self.db.recover();self.assertEqual(self.db.items()[0]['phase'],'waiting')
  r=self.db.execute('test',{'key':4},self.result)
  self.db.transition(key,'running','Simulate committed files before journal change')
  self.db.recover();self.assertEqual(self.db.load(key),r)
  self.assertEqual(self.db.items()[0]['phase'],'done')
 def test_lock_budget_and_backup(self):
  with exclusive(self.root/'lock'):
   with self.assertRaisesRegex(RuntimeError,'owns'):
    with exclusive(self.root/'lock'):pass
  self.db.budget=Budget(jobs=1,floor=0)
  self.db.execute('1',{'x':1},self.result)
  with self.assertRaises(Pause):self.db.execute('2',{'x':2},self.result)
  self.assertEqual(self.db.items()[-1]['phase'],'waiting')
  self.db.backup()
  with sqlite3.connect(self.root/'checkpoint.sqlite3') as d:
   self.assertEqual(d.execute('pragma integrity_check').fetchone()[0],'ok')
   self.assertEqual(d.execute('select count(*) from jobs').fetchone()[0],2)
 def test_failure_and_retry(self):
  def fail(p):raise RuntimeError('synthetic')
  with self.assertRaisesRegex(RuntimeError,'synthetic'):self.db.execute('1',{},fail)
  self.assertEqual(self.db.items()[0]['phase'],'failed')
  self.db.execute('1',{},self.result);self.assertEqual(self.db.items()[0]['phase'],'done')
 def test_disk_guard(self):
  with self.assertRaises(Pause):Budget(floor=1e8).start(self.root)
class VisualTests(unittest.TestCase):
 def setUp(self):
  rgb0=np.zeros((216,384,3),dtype=np.uint8)
  rgb0[:]=[22,31,58];rgb0[::16]=[99,33,101];rgb0[:,::16]=[130,201,196]
  rgb0[50:125,15:133]=[201,67,97];rgb0[88:116,46:95]=[216,223,238]
  self.a=rgb0;self.b=np.roll(rgb0,4,axis=1);self.ref=features(rgb0)
 def sample(self,a,b):
  row={**features(a),**matching(a,self.a),**motion(a,b,self.a,self.b)}
  row.update(rank(row,self.ref))
  return dict(mean=row,shots={'0':row})
 def test_identity_alignment_and_shift(self):
  x=luma(self.a);self.assertAlmostEqual(ssim(x,x),1,places=5)
  self.assertLess(ssim(x,luma(self.b)),.97)
  with self.assertRaises(ValueError):ssim(x,luma(self.a[:100]))
  self.assertEqual(matching(self.a,self.a)['mae'],0)
 def test_flat_white_blur_and_noise_cannot_win(self):
  original=self.sample(self.a,self.b)
  rng=np.random.default_rng(91)
  for fn in (lambda x:np.ones_like(x)*255,lambda x:np.zeros_like(x),lambda x:uniform_filter(x,size=(7,7,1)),
    lambda x:np.clip(x.astype('f')+rng.normal(0,25,x.shape),0,255).astype('uint8')):
   variant=self.sample(fn(self.a),fn(self.b))
   self.assertLess(variant['mean']['score'],original['mean']['score'])
   self.assertTrue(validate(variant,original))
 def test_freeze_and_ringing(self):
  ref=self.sample(self.a,self.b)
  self.assertIn('freeze at frame 0',validate(self.sample(self.a,self.a),ref))
  self.assertIn('halo',str(validate({**ref,'optics':{'rebound':113}},ref)))
 def test_heldout_failure_blocks_promotion(self):
  ref=self.sample(self.a,self.b);candidate={**ref,'mean':{**ref['mean'],'score':ref['mean']['score']+4}}
  bad=self.sample(self.a,self.a)
  self.assertFalse(convergence(ref,candidate,bad,ref)['eligible'])
  self.assertTrue(convergence(ref,candidate,candidate,ref)['eligible'])
 def test_determinism_and_search(self):
  lead={'recipe':edit(ORIGINAL),'mean':self.sample(self.a,self.b)['mean'],'tag':'base'}
  opts=options(1,lead,[lead],self.ref,'market')
  self.assertEqual(len(set(uid(x['recipe']) for x in opts)),len(opts))
  a=options(5,lead,[lead],self.ref,'market');b=options(5,lead,[lead],self.ref,'market')
  self.assertEqual(a,b)
  self.assertNotEqual(a,options(5,lead,[lead],self.ref,'market',seed=7))
  with self.assertRaises(ValueError):edit(ORIGINAL,signs=300)
  with self.assertRaises(ValueError):edit(ORIGINAL,unknown=True)
  with self.assertRaises(ValueError):edit(ORIGINAL,shutter=1)
if __name__=='__main__':unittest.main(verbosity=2)
