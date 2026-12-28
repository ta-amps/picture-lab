"""Crash-recoverable local experiments. One writer per Lab, explicit content checks before reusing evidence."""
from pathlib import Path
import hashlib, sys, json, time, datetime, fcntl, sqlite3, os, contextlib, signal, subprocess, tempfile, shutil
LAB=Path(__file__).resolve().parent
def now():
 return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')
def encoded(v):return json.dumps(v,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False)
def uid(v):return hashlib.sha256(encoded(v).encode('utf8')).hexdigest()[:20]
def digest(p):
 h=hashlib.sha256()
 with open(p,'rb') as f:
  for b in iter(lambda:f.read(1<<20),b''):h.update(b)
 return h.hexdigest()
def hashrow(p):
 return {'size':p.stat().st_size,'sha256':digest(p)}
def atomic(p,data):
 p=Path(p);p.parent.mkdir(parents=True,exist_ok=True)
 tmp=p.with_name('.'+p.name+'.'+str(os.getpid())+'.tmp')
 with tmp.open('wb') as file:
  file.write(data if isinstance(data,bytes) else data.encode('utf8'));file.flush();os.fsync(file.fileno())
 os.replace(tmp,p)
 try:
  fd=os.open(p.parent,os.O_RDONLY)
  try:os.fsync(fd)
  finally:os.close(fd)
 except OSError:pass
def dump(p,obj):atomic(p,json.dumps(obj,indent=2,ensure_ascii=False,allow_nan=False)+'\n')
def read(p):return json.loads(Path(p).read_text())
def check(p,expected):
 try:return p.is_file() and p.stat().st_size==expected['size'] and digest(p)==expected['sha256']
 except (OSError,ValueError,KeyError,TypeError):return False
@contextlib.contextmanager
def exclusive(file):
 file=Path(file);file.parent.mkdir(exist_ok=True,parents=True)
 with file.open('a') as lock:
  try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
  except BlockingIOError:raise RuntimeError('Another local worker owns '+str(file))
  yield lock
def invoke(args,log,limit=1080):
 with open(log,'a') as file:
  file.write(now()+' '+str(args[0])+' '+str(args[1])+'\n');file.flush()
  p=subprocess.Popen(args,stdout=file,stderr=subprocess.STDOUT,cwd=LAB,start_new_session=True)
  try:
   code=p.wait(timeout=limit)
   if code:raise RuntimeError('Process exit '+str(code)+' · '+str(log)+'\n'+Path(log).read_text()[-950:])
  finally:
   if p.poll() is None:
    try:os.killpg(p.pid,signal.SIGTERM);p.wait(6)
    except subprocess.TimeoutExpired:
     try:os.killpg(p.pid,signal.SIGKILL)
     except ProcessLookupError:pass
     p.wait()
    except ProcessLookupError:pass
class Pause(Exception):pass
class Budget:
 def __init__(self,jobs=0,seconds=0,floor=4):
  self.stop=time.monotonic()+seconds if seconds else None;self.jobs=jobs;self.used=0;self.floor=floor
 def start(self,p):
  if self.jobs and self.used>=self.jobs:raise Pause('Work-unit budget reached')
  if self.stop is not None and time.monotonic()>=self.stop:raise Pause('Time budget reached')
  if shutil.disk_usage(p).free<self.floor*2**30:raise Pause('Free space under '+str(self.floor)+' GiB')
  self.used+=1
class Journal:
 def __init__(self,root,budget=None):
  self.root=Path(root);self.budget=budget or Budget();self.root.mkdir(parents=True,exist_ok=True)
  self.db=sqlite3.connect(self.root/'trials.sqlite3',timeout=30)
  self.db.row_factory=sqlite3.Row
  self.db.executescript("""
  pragma journal_mode=WAL;
  pragma synchronous=FULL;
  CREATE TABLE IF NOT EXISTS jobs (
   id TEXT PRIMARY KEY,tag TEXT,phase TEXT NOT NULL,attempts INTEGER NOT NULL DEFAULT 0,
   config TEXT,updated TEXT,detail TEXT,receipt TEXT);
  CREATE TABLE IF NOT EXISTS events (
   seq INTEGER PRIMARY KEY,job TEXT,phase TEXT,stamp TEXT,note TEXT);
  """)
  if self.db.execute("pragma quick_check").fetchone()[0]!='ok':raise RuntimeError('Trial database needs repair')
 def close(self):
  self.db.execute('pragma wal_checkpoint(PASSIVE)');self.db.close()
 def __enter__(self):return self
 def __exit__(self,*args):self.close()
 def backup(self):
  temp=self.root/('.backup-'+str(os.getpid())+'.tmp')
  with contextlib.closing(sqlite3.connect(temp)) as copy:
   self.db.backup(copy)
   if copy.execute('pragma integrity_check').fetchone()[0]!='ok':raise RuntimeError('Copy failed integrity check')
   copy.execute('pragma journal_mode=delete')
  os.replace(temp,self.root/'checkpoint.sqlite3')
 def items(self):return [dict(r) for r in self.db.execute('select id,tag,phase,attempts,updated,detail from jobs order by rowid')]
 def transition(self,key,state,note,receipt=None):
  with self.db:
   cur=self.db.execute("update jobs set phase=?,updated=?,detail=?,attempts=attempts+?,receipt=? where id=?",(state,now(),note,int(state=='running'),receipt,key))
   if cur.rowcount!=1:raise KeyError(key)
   self.db.execute('insert into events(job,phase,stamp,note) values(?,?,?,?)',(key,state,now(),note))
 def queue(self,tag,config):
  key=uid(config)
  with self.db:
   cur=self.db.execute("insert or ignore into jobs(id,tag,phase,config,updated,detail) values(?,?,'waiting',?,?,'planned')",(key,tag,encoded(config),now()))
   if cur.rowcount:self.db.execute("insert into events(job,phase,stamp,note) values(?,'waiting',?,?)",(key,now(),tag))
  return key
 def load(self,key):
  folder=self.root/'evidence'/key;meta=folder/'receipt.json'
  row=self.db.execute("select * from jobs where id=?",(key,)).fetchone()
  if not row:return None
  try:
   if row['receipt'] and digest(meta)!=row['receipt']:return None
   report=read(meta)
   if report['id']!=key or encoded(report['config'])!=row['config'] or not report['files']:return None
   for n,s in report['files'].items():
    if Path(n).name!=n or not check(folder/n,s):return None
   result=read(folder/'result.json')
  except (ValueError,TypeError,KeyError,OSError,UnicodeError):return None
  if row['phase']!='done':self.transition(key,'done','Recovered committed files',digest(meta))
  return result
 def recover(self):
  for r in self.items():
   if r['phase'] in ('running','done') and self.load(r['id']) is None:self.transition(r['id'],'waiting','Retry interrupted or invalid evidence')
 def execute(self,tag,config,handler):
  key=self.queue(tag,config)
  data=self.load(key)
  if data is not None:return data
  self.budget.start(self.root)
  folder=self.root/'evidence'/key;folder.mkdir(parents=True,exist_ok=True)
  self.transition(key,'running','Collecting '+tag)
  print(now(),tag,key,flush=True)
  try:
   with tempfile.TemporaryDirectory(prefix='scratch-',dir=folder) as td:
    tmp=Path(td);dump(tmp/'plan.json',config)
    data,files=handler(tmp)
    data.update(id=key,tag=tag)
    dump(tmp/'result.json',data)
    hashes={}
    for f in sorted(set(files+['plan.json','result.json'])):
     if Path(f).name!=f or f=='receipt.json':raise ValueError('Invalid evidence name')
     p=tmp/f
     if p.stat().st_size<1:raise ValueError('Missing evidence '+f)
     hashes[f]=hashrow(p);os.replace(p,folder/f)
    dump(folder/'receipt.json',dict(id=key,config=config,files=hashes,completed=now()))
   self.transition(key,'done','Verified '+str(len(hashes))+' evidence files',digest(folder/'receipt.json'))
   return data
  except BaseException as exc:
   self.transition(key,'waiting' if isinstance(exc,(KeyboardInterrupt,Pause)) else 'failed',str(exc)[:350])
   raise
