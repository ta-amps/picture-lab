"""Reference statistics for unaligned frames. Pixel comparisons only for matching renders."""
from pathlib import Path
import os, math, json, subprocess, re
os.environ.setdefault('OPENBLAS_NUM_THREADS','1')
os.environ.setdefault('OMP_NUM_THREADS','1')
import numpy as np
from PIL import Image,ImageOps
from scipy.ndimage import uniform_filter
import imageio_ffmpeg
FF=os.environ.get('FFMPEG') or imageio_ffmpeg.get_ffmpeg_exe()
def ff(*args,quiet=True):
 out=subprocess.run([FF,'-hide_banner','-nostdin','-loglevel','error' if quiet else 'info',*map(str,args)],capture_output=True)
 if out.returncode:raise RuntimeError(out.stderr.decode('utf8','replace')[-2800:])
 return out
def rgb(src,normalize=False):
 with Image.open(src) as im:
  if normalize:im.draft('RGB',(640,360))
  im=ImageOps.exif_transpose(im)
  a=np.asarray(im.convert('RGB'))
 return scaled(a) if normalize else a
def scaled(a):
 # Normalize the pixel area before measuring scale-sensitive photo features. No stretching or letterboxing.
 h,w=a.shape[:2];ratio=math.sqrt((640*360)/(h*w))
 if not .2<w/h<5:raise ValueError('Reference aspect ratio outside 1:5 through 5:1')
 return np.asarray(Image.fromarray(a).resize((round(w*ratio),round(h*ratio)),Image.Resampling.LANCZOS))
def luma(a):
 return a[:,:,0].astype('f')*.2126+a[:,:,1].astype('f')*.7152+a[:,:,2].astype('f')*.0722
def mean(a):return float(np.mean(a,dtype=np.float64))
def rms(a):return math.sqrt(mean(np.square(a)))
def psnr(x,y):
 e=rms(x.astype('f')-y)
 return 20*math.log10(255/max(e,1e-6))
def smooth(x):return uniform_filter(x,7,mode='reflect')
def ssim(x,y):
 # One channel, 7 x 7 box window, population covariance, crop the incomplete border.
 if x.shape!=y.shape or min(x.shape)<8:raise ValueError('SSIM needs aligned frames')
 if x.dtype!=np.float32:x=x.astype('f')
 if y.dtype!=np.float32:y=y.astype('f')
 a,b=smooth(x),smooth(y);va=np.maximum(0,smooth(x*x)-a*a);vb=np.maximum(0,smooth(y*y)-b*b)
 cov=smooth(x*y)-a*b
 m=((2*a*b+6.5025)*(2*cov+58.5225))/((a*a+b*b+6.5025)*(va+vb+58.5225))
 return mean(m[3:-3,3:-3].clip(-1,1))
def gradient(x):
 return np.hypot(x[1:,1:]-x[1:,:-1],x[1:,1:]-x[:-1,1:])
def features(a):
 y=luma(a)
 p10,p50,p90,p99=np.percentile(y,[10,50,90,99])
 peak=a.max(axis=2);chroma=peak-a.min(axis=2)
 grad=gradient(y)
 # A frame with only outlines has many flat tiles. Robust local contrast emphasizes legible internal detail.
 h,w=[d//12 for d in y.shape]
 tiles=y[:h*12,:w*12].reshape(h,12,w,12)
 spread=tiles.std(axis=(1,3))
 high=y-uniform_filter(y,3);mid=uniform_filter(y,3)-uniform_filter(y,11)
 deep=mean(y<10)
 return {k:round(float(v),6) for k,v in dict(median=p50,white=p90,span=p99-p10,black=deep,clip=mean(y>248),
   rail=mean(peak>=254),saturation=mean(chroma/(peak.astype('f')+32)),chroma=mean(chroma),
   mids=mean((y>35)&(y<184)),detail=mean(np.minimum(spread,33))/33,
   rich=mean(spread>8),texture=mean(np.minimum(np.abs(mid),25))/25,
   edge=mean(grad>18),fine=mean(np.minimum(np.abs(high),22))/22,noise=mean(np.abs(high))/(mean(np.abs(mid))+.25),
   bright=mean(y),contrast=float(y.std()),blue=mean(a[:,:,2])-mean(a[:,:,0])).items()}
def center(rows):
 return {k:round(float(np.median([row[k] for row in rows])),6) for k in rows[0]}
def avg(rows):
 return {k:round(float(np.mean([row[k] for row in rows])),6) for k in rows[0]}
# Weight, tolerance in native units. The photo prior is one diagnostic among several.
PHOTO={'median':(1.,40.),'white':(.8,76.),'chroma':(.6,53.),'black':(.8,.2),'mids':(.88,.27),
       'span':(.48,65.),'detail':(1.1,.29),'rich':(1.2,.35),'texture':(.95,.21),'noise':(.65,.48)}
def similarity(row,target):
 delta={k:min(2,abs(row[k]-target[k])/t) for k,(_,t) in PHOTO.items()}
 dist=sum(delta[k]*w for k,(w,t) in PHOTO.items())/sum(w for w,_ in PHOTO.values())
 return 100*math.exp(-dist)
def largest_gap(row,target):
 k=max(PHOTO,key=lambda k:abs(row[k]-target[k])/PHOTO[k][1]*PHOTO[k][0])
 return [k,round(row[k]-target[k],4)]
def matching(a,b):
 if a.shape!=b.shape:raise ValueError('Resolution mismatch')
 x,y=map(luma,(a,b))
 # Never reward sharpness that is absent from the denser sample.
 g=gradient(x);h=gradient(y)
 detail=mean(np.minimum(np.minimum(g,h),42))/42
 unmatched=mean(np.maximum(0,g-h-2))
 return dict(ssim=ssim(x,y),psnr=psnr(x,y),rmse=rms(x-y),supported=detail,excess=unmatched,
             mae=mean(np.abs(x-y)),rgb=psnr(a,b))
def motion(a0,a1,b0,b1):
 x,y=luma(a1)-luma(a0),luma(b1)-luma(b0)
 if x.shape!=y.shape:raise ValueError('Motion reference dimensions do not match')
 return dict(delta=mean(np.abs(x)),expected=mean(np.abs(y)),temporal=rms(x-y),motionGap=mean(np.abs(x-y)))
def rank(row,target):
 # Inputs are matched images, a denser-sampling comparison and a photo descriptor.
 # Fixed curves discourage optimizing an unbounded gradient, white pixels or noise.
 ref=similarity(row,target)
 coherent=100*math.exp(-row['temporal']/24)
 fidelity=100*max(0,min(1,(row['ssim']-.68)/.32))
 density=100*(.39*min(1,row['rich']/.78)+.34*min(1,row['detail']/.56)+.27*min(1,row['supported']/.17))
 clarity=100*math.exp(-row['excess']/5.5)
 guard=(140*max(0,row['clip']-.012)+27*max(0,row['rail']-.082)+36*max(0,row['black']-.19)+
        65*max(0,row['noise']-.78)+70*max(0,.255-row['saturation'])+100*max(0,row['saturation']-.75))
 scores={'photo':ref,'coherence':coherent,'sampling':fidelity,'structure':density,'clarity':clarity,'penalty':guard}
 scores['score']=.26*ref+.178*coherent+.222*fidelity+.275*density+.065*clarity-guard
 return {k:round(v,5) for k,v in scores.items()}
def analyze(folder,pairs,target):
 rows=[]
 for first in pairs:
  now=[rgb(folder/f'base-{k}.png') for k in [first,first+1]]
  dense=[rgb(folder/f'dense-{k}.png') for k in [first,first+1]]
  feat=avg([features(scaled(z)) for z in now])
  tests=avg([matching(a,b) for a,b in zip(now,dense)])
  row={**feat,**tests,**motion(*now,*dense)}
  row.update(rank(row,target))
  rows.append({k:round(v,6) for k,v in row.items()})
 metrics=avg(rows)
 return {'mean':metrics,'shots':dict(zip(map(str,pairs),rows)),'gap':largest_gap(metrics,target)}
def validate(candidate,base):
 """Guard against regressions even when the average score increases."""
 problems=[]
 if candidate.get('optics',{}).get('rebound',0)>6:problems.append('visible secondary halo on the 4K test line')
 for frame,r in candidate['shots'].items():
  b=base['shots'][frame]
  if r['delta']<.3 and b['delta']>1:problems.append('freeze at frame '+frame)
  if r['contrast']<max(9,b['contrast']*.52):problems.append('flat exposure at '+frame)
  if r['clip']>max(.048,b['clip']+.025):problems.append('clipped whites at '+frame)
  if r['black']>max(.38,b['black']+.056):problems.append('blocked shadows at '+frame)
  if r['ssim']<b['ssim']-.037:problems.append('sampling loss at '+frame)
  if r['score']<b['score']-4.5:problems.append('shot regression at '+frame)
  if r['noise']>max(.98,b['noise']*1.28):problems.append('excess high-frequency energy at '+frame)
 a,b=candidate['mean'],base['mean']
 if a['temporal']>b['temporal']*1.12+.9:problems.append('temporal error exceeds tolerance')
 if a['supported']<.86*b['supported']:problems.append('loss of supported edges')
 if a['saturation']<.62*b['saturation']:problems.append('lost neon color separation')
 return problems
