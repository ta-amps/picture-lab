"""Search policy. The optimizer only receives training scores and the training reference."""
import math,random
from journal import LAB,read,uid
ORIGINAL=read(LAB/'studio/recipe.json')
LIMITS={'lift':(-.03,.26),'chroma':(.76,1.16),'warmth':(-.062,.07),'shoulder':(0,1.65),'water':(.15,.92),
        'wetGain':(.56,1.27),'scatter':(.32,1.48),'exposure':(.89,1.52),'shop':(.58,1.34),
        'glow':(.45,1.55),'spread':(.6,1.98),'rain':(.35,1.24),'haze':(.63,1.37)}
# Frame numbers are locked across all candidates. Adjacent pairs are away from editorial cuts.
MARKET={'train':[339,1167,3929,9289], 'validation':[929,6646,11677], 'test':[737,2937,6123,8939,12841]}
RAY={'train':[521,3863,8127,11267],'validation':[1907,5566,13687],'test':[504,3792,7652,11473,14040]}
FRAMES={'market':MARKET,'ray':RAY}
def edit(r,**updates):
 if not set(updates)<=set(ORIGINAL):raise ValueError('Unknown control')
 row={**r,**updates}
 for k,(lo,hi) in LIMITS.items():row[k]=round(min(hi,max(lo,float(row[k]))),5)
 for k,v in ORIGINAL.items():
  if isinstance(v,bool) and type(row[k]) is not bool:raise ValueError('Expected a switch for '+k)
 if row['shutter'] not in [0,.09,.15,.18,.24,.32,.4]:raise ValueError('Unsupported shutter width')
 if row['mirror'] not in [0,.25,.375,.5,.625,.75,1] or row['signs'] not in [1,2,3] or row['street'] not in [0,1,2]:raise ValueError('Recipe dimensions')
 return row
def options(roundno,leader,archive,target,world,count=5,seed=1703,custom=()):
 # All new generations come from the actual incumbent or the best previous branch.
 r=leader['recipe'];m=leader['mean'];market=world=='market'
 seen={uid(a['recipe']) for a in archive};pool=[]
 def add(title,cause,base=r,**updates):
  item=edit(base,**updates);key=uid(item)
  if key not in seen:
   seen.add(key)
   pool.append(dict(title=title,reason=cause,recipe=item))
 density=dict(msaa=True,coherent=True,diffuse=True)
 if market:density.update(mirror=.5,signs=2)
 if roundno==1:
  add('Four samples','Isolate the effect of multisampling',msaa=True)
  if market:
   pilot=read(LAB/'studio/previous.json')
   add('First study','Re-test the first six-round winner at the new trial size',base=pilot)
   add('Diffusion','Keep the first winner and fix its repeated glow edges',base=pilot,diffuse=True)
   add('Carp and cab','Use finer moving models under the corrected lens',base=pilot,diffuse=True,koi=True,tram=True)
   add('Short exposure','Integrate three camera positions across 18 percent of each frame interval',base=pilot,diffuse=True,koi=True,tram=True,shutter=.18)
   add('Printed signs','Test a second typographic design on the detailed street',base=pilot,diffuse=True,koi=True,tram=True,signArt=True)
  else:
   add('Diffusion','Protect thin wing markings at UHD',**density)
   add('Dense wing','Raise wing mesh density and tail resolution',**density,mesh=True)
   add('Deep mirror','Render a half-width reflection and a denser hero',**density,mesh=True,mirror=.5)
   add('Cloud light','Lift the city at night and reduce highlight clipping',**density,mesh=True,mirror=.5,lift=.077,shoulder=.88,chroma=.97)
  return pool
 if roundno==2:
  for t in custom:add(t['name'],t.get('reason','User supplied variant'),**t['overrides'])
  if market:
   add('Steady type','Combine the winning light balance with the simpler print',diffuse=True,koi=True,tram=True,signArt=False,shutter=0)
   add('Open shutter','Check how motion integration affects fine type',diffuse=True,koi=True,tram=True,shutter=.32)
   add('High signs','Increase sign canvas size and the reflection sample count',diffuse=True,koi=True,tram=True,mirror=.75,signs=3)
   add('Fine exposure','Reduce trails on nearby flying cabs with a narrower shutter',diffuse=True,koi=True,tram=True,shutter=.09)
   add('Still water','Keep the animated models and reduce the reflection disturbance',diffuse=True,koi=True,tram=True,scatter=.68,water=.52)
   add('Ceramic light','Cool the shadow lift and recover warm lantern highlights',diffuse=True,koi=True,tram=True,warmth=-.01,shoulder=1.05,glow=1.16,spread=1.15,lift=.169)
  else:
   for i,(lift,sat,warm,shoulder,glow) in enumerate([(.041,1.03,-.02,.64,.93),(.12,.96,.04,1.19,.87),(.161,.94,-.02,.77,1.09),(.066,.89,.05,1.24,1.23)]):
    add('Tide '+str(i+1),'Vary illumination of the detailed manta and the city',**density,lift=lift,mesh=True,mirror=.5,chroma=sat,warmth=warm,shoulder=shoulder,glow=glow)
   add('Under glass','Measure close reflections at three quarters of final resolution',**density,mesh=True,mirror=.75,shutter=.15)
  return pool
 rng=random.Random((seed+roundno)*7381+int(uid(r)[:6],16))
 # Feedback from descriptor gaps chooses the direction. A bounded search radius contracts with time.
 decay=max(.25,.81**(roundno-3));step=1 if m['median']<target['median'] else -1
 shade=max(-.061,min(.102,(target['median']-m['median'])/224))*decay
 cold=max(-.026,min(.026,(m['blue']-target['blue'])/1000))*decay
 sat=max(-.082,min(.082,(target['chroma']-m['chroma'])/130))*decay
 add('Midtone fit','Median brightness differs from the study by %.1f levels'%(m['median']-target['median']),
     lift=r['lift']+shade,exposure=r['exposure']+.055*decay*step,shoulder=r['shoulder']+.31*step*decay)
 add('Color fit','Use the measured chroma and blue-channel difference',chroma=r['chroma']+sat,warmth=r['warmth']+cold,lift=r['lift']+.43*shade)
 if market and roundno==3:
  add('Fewer fixtures','Check the contribution of the detailed condenser meshes',street=2,units=not r['units'])
  add('Wet cobbles','Test a sharper reflected image against uneven, less flooded stone',mirror=.75,pavement=True,scatter=.65,water=.4,wetGain=.87)
  add('Rolling fog','Trace the soft end of the reflection and stretch the glow radius',mirror=.625,pavement=True,scatter=.83,wetGain=.9,haze=1.15,spread=1.29)
  add('Cyan shopfront','Evaluate a secondary street with fuller windows and a cooler grade',street=2,units=True,shop=1.13,warmth=-.033,signArt=True,lift=r['lift']+.043)
 elif market and roundno==4:
  add('Scale test','Increase reflection and lettering resolution together',mirror=.75,signs=3)
  add('Budget mirror','Check whether a smaller mirror can hold the effect',mirror=.375)
  add('Amber spill','Let colored lamps illuminate a denser street',street=2,units=True,lamps=True,shop=1.21,glow=1.27,spread=1.51,warmth=.028)
 # Blend the best-scoring different choices and reserve space for independent exploratory mutations.
 ranked=sorted(archive,key=lambda a:-a['mean']['score'])
 parents=[a for a in ranked if a['recipe']!=r][:4]
 for idx in range(60):
  if len(pool)>=max(6,count):break
  rr=dict(r)
  if idx%4==0 and parents:
   other=rng.choice(parents)
   for k in sorted(rr):
    if rng.random()<.39:rr[k]=other['recipe'][k]
   why='Combine incumbent with '+other['tag'].split(' · ')[-1]
  else:why='Search a new direction near the current winner'
  choices=['lift','chroma','warmth','glow','shoulder','exposure','spread']
  if market:choices+=['haze','shop','rain','scatter','water','wetGain']
  for k in rng.sample(choices,3):
   low,high=LIMITS[k]
   rr[k]+=rng.uniform(-.30,.30)*(high-low)*decay
  if market and idx%3==1:
   rr['koi']=rr['tram']=rr['diffuse']=True
   rr['shutter']=rng.choice([0,.09,.18,.24])
  if market and idx%3==2:
   rr['mirror']=rng.choice([.375,.5,.625,.75])
   rr['street']=rng.choice([1,2]);rr['units']=True
  add('Branch %02d.%02d'%(roundno,idx+1),why,base=rr)
 return pool[:max(6 if roundno==3 else 5,count)]
