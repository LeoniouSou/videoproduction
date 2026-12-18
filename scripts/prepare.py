"""Prepare a job from a school plan and timestamped narration."""
from produce import *
import argparse, urllib.request, urllib.parse
def fetch(j,d):
 for n,url in j.get('downloads',{}).items():
  require(Path(n).name==n and Path(n).suffix.lower() in ['.jpg','.png','.webp','.mp4','.mov'],'Use plain media filenames')
  if (d/n).exists():continue
  require(urllib.parse.urlsplit(url).scheme=='https','HTTPS only')
  with urllib.request.urlopen(url,timeout=45) as r:
   b=r.read(100000001)
   require(0<len(b)<=100000000,'Empty or oversized media')
   (d/(n+'.part')).write_bytes(b)
   (d/(n+'.part')).replace(d/n)
def prompt(j):return '\n'.join(row['text'] for row in j['beats'])
def speak(j,d):
 from daylight_v4.copydesk import approved_speech
 approved_speech(j,d)
 require(not (d/'raw.mp3').exists(),'Reuse existing raw.mp3')
 vid=urllib.parse.quote(os.environ['ELEVENLABS_VOICE_ID'],safe='')
 req=urllib.request.Request('https://api.elevenlabs.io/v1/text-to-speech/'+vid,data=json.dumps({'model_id':os.getenv('ELEVENLABS_MODEL','eleven_v3'),'text':prompt(j)}).encode(),headers={'xi-api-key':os.environ['ELEVENLABS_API_KEY'],'Content-Type':'application/json','Accept':'audio/mpeg'})
 with urllib.request.urlopen(req,timeout=150) as r:
  b=r.read()
  require(len(b)>1000,'Empty generation')
  (d/'raw.mp3').write_bytes(b)
def tune(x):
 import parselmouth as pm
 from parselmouth.praat import call
 from scipy.ndimage import uniform_filter1d
 m=call(pm.Sound(x.astype(float),24000),'To Manipulation',.01,75,380)
 pt=call(m,'Extract pitch tier')
 pts=[(call(pt,'Get time from index',i),call(pt,'Get value at index',i)) for i in range(1,call(pt,'Get number of points')+1)]
 require(len(pts)>20,'Too little voiced audio')
 lo,mid,hi=np.percentile([v for _,v in pts],[10,50,90])
 if hi-mid>12 and mid-lo>12:
  call(pt,'Remove points between',0,len(x)/24000)
  for t,f in pts:
   goal=np.interp(f,[70,lo,mid,hi,390],[72,112,profile['median'],profile['p90'],300])
   call(pt,'Add point',t,float(np.clip(goal,.76*f,1.15*f)))
  call([pt,m],'Replace pitch tier')
  x=call(m,'Get resynthesis (overlap-add)').values[0]
 env=np.sqrt(np.maximum(1e-8,uniform_filter1d(x*x,3600)))
 return x*np.maximum(1,env/max(.001,np.std(x)))**(-.32)
def build(j,d):
 x=decode(d/'raw.mp3')
 if j.get('tune',True):x=tune(x)
 lines=[];media=[];layers=[];flash=[];bd={};chunks=[];clock=0;prev=0
 for i,row in enumerate(j['beats']):
  a,b=row['cut']
  require(prev<=a<b<=len(x)/24000+.05,'Invalid cut '+str(i));prev=b
  z=x[round(a*24000):round(b*24000)].copy()
  require(len(z)>4800 and np.std(z)>.001,'Empty phrase '+str(i))
  z[:180]*=np.linspace(0,1,180);z[-180:]*=np.linspace(1,0,180)
  dur=float(np.ceil((len(z)/24000+.04)*2)/2)
  chunks.append(np.pad(z,(0,round(dur*24000)-len(z))))
  end=clock+dur
  lines.append([clock,end,row['text']])
  for k in row.get('bd',[]):bd.setdefault(k,[]).append(i)
  shots=row['shots']
  require(shots and len(shots)<=dur*2,'Each shot needs half a second')
  for q,shot in enumerate(shots):
   start=clock+round(q*dur*2/len(shots))/2
   media.append([start,*shot,*([.5,0] if len(shot)==2 else [])])
  if row.get('hit'):flash.append(clock)
  if row.get('host'):layers.append(['host',clock,end,840,670])
  if row.get('face'):layers.append(['reaction',clock,end,row['face'],610])
  layers.extend([['add',clock,end,row['label'],300,856,90,'C',-3,1],['add',clock,end,row['headline'],1260,892,192,'Y',3]])
  clock=end
 require(('dm_request' in j) != ('keyword' in j),'Choose one DM action')
 action='dm_request' if 'dm_request' in j else 'keyword'
 p={k:j[k] for k in ['school','year',action,'brief','hooks','card','background','sources','post']}
 l,r=j['break_rows']
 require(0<l<r<len(lines),'Break needs a re-entry')
 p.update(lines=lines,layers=layers,media=media,bd=bd,voice='voice.wav',flash=flash,pause=[lines[l][0],lines[r][0]])
 v=np.concatenate(chunks);v=.96*np.tanh(v*.12/np.std(v))
 wavfile.write(d/'voice.wav',24000,(v*32767).astype('int16'))
 (d/'job.json').write_text(json.dumps(p,ensure_ascii=False,indent=2),encoding='utf8')
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('action',choices=['fetch','speak','build','text']);p.add_argument('plan',type=Path)
 a=p.parse_args();j=json.loads(a.plan.read_text(encoding='utf-8-sig'))
 if a.action in ('fetch','build') and j.get('copy_folder'):
  from daylight_v4.copydesk import approved_speech
  approved_speech(j,a.plan.parent)
 if a.action=='text':print(prompt(j))
 else:dict(fetch=fetch,speak=speak,build=build)[a.action](j,a.plan.parent)
