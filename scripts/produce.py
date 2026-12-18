"""Mr. Su School Video 5.0. All paths relative to the job, no network during render."""
from visual import *
from daylight_v4.planning import PROGRAM_DM_LINES, cta
import os,sys,subprocess as sp,json,shutil,textwrap,hashlib
from scipy.io import wavfile
cv2.setNumThreads(3)
profile=json.loads((A/'profile.json').read_text())
ff=os.getenv('FFMPEG') or shutil.which('ffmpeg')
if not ff:
 import imageio_ffmpeg
 ff=imageio_ffmpeg.get_ffmpeg_exe()
def require(ok,msg):
 if not ok: raise ValueError(msg)
def stamp(t):
 m,s=divmod(round(t*1000),60000)
 return f'00:{m:02}:{s//1000:02},{s%1000:03}'
def card(j,bg):
 im=Image.blend(ImageOps.fit(Image.open(bg).convert('RGB'),(W,H)).filter(ImageFilter.GaussianBlur(3)),Image.new('RGB',(W,H),'#0b1025'),.79)
 d=ImageDraw.Draw(im)
 def tx(x,y,s,sz,c='white',b=750):
  while sz>=33 and ft(sz,b).getlength(s)>966-x:sz-=1
  require(sz>=33,'Shorten card text: '+s)
  d.text((x,y),s,font=ft(sz,b),fill=c,anchor='lm')
 logo=asset('mrsu-lockup-h-white.png',335);im.paste(logo,(85,141),logo)
 tx(620,190,str(j['year']) if 'dm_request' in j else f"{j['keyword']}  /  {j['year']}",38,C)
 tx(80,333,'Can I apply?',115,Y,900);tx(85,445,j['school'],50)
 a,b,c,d1,e,f,g,h=j['card']
 tx(85,530,a,39,'white',560)
 for y,end,col in [(609,1050,Y),(1092,1340,C)]:d.rounded_rectangle((76,y,987,end),30,K,outline=col,width=4)
 for y,msg,size,col in [(680,'01   '+b,40,Y),(762,c,50,'white'),(842,d1,44,C),(927,e,43,'white'),(990,f,42,'white'),(1162,'02   '+g,40,C),(1262,h,50,'white')]:tx(118,y,msg,size,col)
 d.rounded_rectangle((76,1402,988,1534),24,Y)
 if 'dm_request' in j:
  lines=PROGRAM_DM_LINES if j['dm_request']=='program_contact' else [cta(j)]
  for i,line in enumerate(lines):tx(108,1466+(i-(len(lines)-1)/2)*52,line,43,K,800)
 else:
  tx(123,1466,'DM MR. SU   “'+j['keyword']+'”',62,K,900)
  tx(88,1603,'Include your age and preferred program.',39,'white',650)
 return im
def decode(p):
 return np.frombuffer(sp.check_output([ff,'-v','error','-i',str(p),'-ac','1','-ar','24000','-f','f32le','-']),dtype='<f4')
def mix(x,t,pause,dest):
 from beat import b,g,S
 u=.79*b+.82*g
 take=lambda a,c:u[round(a*S):round(c*S)]
 def fill(z,n):return np.resize(z,round(n*S))
 l,r=pause
 bg=np.concatenate([fill(take(0,38),l),fill(take(38,43),r-l),fill(take(43,61.5),t-r)])
 if abs(l-38)+abs(r-43)>.01 or t!=61.5:
  bg[round(l*S):round(r*S)]=0
 v=np.zeros(round(t*S));v[:min(len(v),len(x))]=x[:len(v)]
 v*=.106/max(.001,np.mean(v*v)**.5)
 main=np.tanh((v*1.66+bg[:len(v)])*1.12)
 main[-5500:]*=np.linspace(1,0,5500)
 tail=fill(take(16,24),profile['tail'])*.88
 tail[-S:]*=np.linspace(1,0,S)
 wavfile.write(dest,S,(np.clip(np.r_[main,tail],-.99,.99)*31800).astype('int16'))
def frames(path,count,focus,pad,preview):
 cap=None
 if path.suffix.lower() in ('.mp4','.mov','.mkv','.webm'):
  cap=cv2.VideoCapture(str(path));fps=cap.get(5);last=-1
  require(fps>0 and cap.get(7)/fps+.045>=count/30,'Short clip '+path.name)
 else:
  a=Image.open(path).convert('RGB');z=rgb(a)
  if pad<0:z=z[int(-pad*len(z)):]
  if pad>0:z=cv2.copyMakeBorder(z,int(pad*len(z)),0,0,0,cv2.BORDER_REPLICATE)
 for i in ([int(count*.65)] if preview else range(count)):
  if cap:
   while last<int(i*fps/30):
    ok,z=cap.read();last+=1
    require(ok,'Decode failure '+path.name)
  yield i,z
 if cap:cap.release()
def produce(path,out,mode):
 j=json.loads(path.read_text(encoding='utf-8-sig'));root=path.parent.resolve()
 def local(n):
  p=(root/n).resolve();require(root in p.parents and p.is_file(),'Missing local asset '+n);return p
 lines=j['lines'];t=lines[-1][1];pause=j['pause']
 require(0<=pause[0]<pause[1]<t and t<=180,'Invalid break or duration')
 require(len(j['hooks'])>=5 and lines[0][0]==0 and lines[0][1]<=5,'Need five hooks and early payoff')
 ending=' '.join(a[2] for a in lines[-6:])
 if 'dm_request' in j:
  require(cta(j) in ' '.join(ending.split()),'Missing DM request')
 else:
  require(j['keyword'].lower() in ending.lower().replace(' ',''),'Missing DM keyword')
 require(j['sources'] and j['post'] and j['brief'] and set(j['bd'])==set(j['brief']),'Check sources, post and BD map')
 for key,ids in j['bd'].items():require(ids and all(0<=i<len(lines) for i in ids),key)
 sub='';end=0
 for i,(a,b,msg) in enumerate(lines):
  require(end<=a<b and msg.strip(),'Invalid caption '+str(i));end=b
  sub+=f'{i+1}\n{stamp(a)} --> {stamp(b)}\n'+textwrap.fill(msg,40)+'\n\n'
 media=j['media'];require(media[0][0]==0,'Missing opening shot')
 seen={};hashes=[];warn=[]
 for i,(start,n,url,focus,pad) in enumerate(media+[[t,j['background'],'card',.5,0]]):
  require(url and (i==0 or start>media[i-1][0]),n)
  p=local(n);h=hashlib.sha256(p.read_bytes()).digest()
  require(h not in seen,'Repeated file '+n);seen[h]=n
  count=round((media[i+1][0] if i+1<len(media) else t)*30)-round(start*30)
  _,z=next(frames(p,max(count,1),focus,pad,True))
  g=cv2.resize(cv2.cvtColor(z,cv2.COLOR_BGR2GRAY),(17,16),interpolation=cv2.INTER_AREA)
  h=g[:,1:]>g[:,:-1]
  for k,v in hashes:
   diff=np.sum(h!=v)
   require(diff>2,'Duplicate view '+n+' / '+k)
   if diff<15:warn.append(n+' vs '+k)
  hashes.append((n,h))
 items.clear()
 for tag,a,b,*args in j['layers']:
  require(0<=a<b<=t,'Layer outside timeline')
  {'add':add,'reaction':reaction,'host':host}[tag](a,b,*args)
 require(any(r[0]=='host' for r in j['layers']),'Missing Mr. Su portrait')
 endcard=card(j,local(j['background']))
 out.mkdir(exist_ok=True,parents=True)
 endcard.save(out/'05-entry.png')
 (out/'03-en.srt').write_text(sub,encoding='utf8')
 (out/'06-social.md').write_text(j['post'],encoding='utf8')
 (out/'07-research.md').write_text('# '+j['school']+'\n\n'+ '\n\n'.join(j['sources']+['- '+k+' · '+v for k,v in j['brief'].items()]+[f'- {a}s {n} {u}' for a,n,u,*_ in media]),encoding='utf8')
 if mode=='render':
  x=decode(local(j['voice']))
  require(abs(len(x)/24000-t)<.24 and np.std(x)>.005,'Align voice before rendering')
  mix(x,t,pause,out/'mix.wav')
  sp.run([ff,'-v','error','-y','-i',str(local(j['voice'])),'-b:a','192k',str(out/'02-voice.mp3')],check=True)
  pipe=sp.Popen([ff,'-v','error','-y','-f','rawvideo','-pix_fmt','bgr24','-s','1080x1920','-r','30','-i','-','-i',str(out/'mix.wav'),'-i',str(out/'03-en.srt'),'-map','0:v','-map','1:a','-map','2:s','-c:s','mov_text','-metadata:s:s:0','language=eng','-disposition:s:0','0','-af','loudnorm=I=-14:TP=-1.5:LRA=8','-ar','48000','-c:v','libx264','-preset','veryfast','-crf','17','-pix_fmt','yuv420p','-threads','7','-c:a','aac','-b:a','192k','-movflags','+faststart',str(out/'01-video.mp4')],stdin=sp.PIPE)
 mask=cv2.merge([np.tile(np.interp(np.arange(H),[0,460,780,1450,H],[.8,1,1,.68,.49]).astype('float32')[:,None],(1,W))]*3)
 thumb=[]
 for idx,(a,n,url,focus,pad) in enumerate(media):
  end=media[idx+1][0] if idx+1<len(media) else t
  count=round(end*30)-round(a*30);cache={}
  for i,z in frames(local(n),count,focus,pad,mode!='render'):
   dt=i/30;now=round(a*30)/30+dt;u=i/count if idx%2==0 else 1-i/count
   im=resize(z,W,H,1.65*u+max(0,1-dt*7)**2,focus)
   cv2.multiply(im,mask,dst=im,dtype=cv2.CV_8U)
   if i<2 and a in j['flash']:im=cv2.convertScaleAbs(im,alpha=1.15,beta=55)
   if pause[0]<=now<pause[1]:im=cv2.convertScaleAbs(im,alpha=.56)
   for ix,(st,en,x,y,o) in enumerate(items):
    if st<=now<en:
     k=min(6,round((now-st)*30))
     if (ix,k) not in cache:
      m=min([.8,.99,1.07,1.055,1.018,.99,1][k],W/o.width,H/o.height)
      q=o.resize((round(o.width*m),round(o.height*m)),2)
      cache[ix,k]=parts(q),min(W-q.width,max(0,x-q.width//2)),min(H-q.height,max(0,y-q.height//2))
     overlay(im,*cache[ix,k])
   if i==int(count*.65):
    thumb.append(cv2.resize(im,(126,224),interpolation=3))
    if idx==0:Image.fromarray(im[:,:,::-1]).save(out/'04-cover.png')
   if mode=='render':pipe.stdin.write(im)
 thumb.extend([thumb[0]*0]*((-len(thumb))%7))
 Image.fromarray(np.vstack([np.hstack(thumb[j:j+7]) for j in range(0,len(thumb),7)])[:,:,::-1]).save(out/'shots.jpg')
 if mode=='render':
  for _ in range(30*profile['tail']):pipe.stdin.write(rgb(endcard))
  pipe.stdin.close();require(pipe.wait()==0,'Encoding failed')
  vid=out/'01-video.mp4';cap=cv2.VideoCapture(str(vid));total=round((t+profile['tail'])*30)
  require([cap.get(k) for k in (3,4,5,7)]==[1080,1920,30,total],'Video metadata mismatch')
  cap.release()
  sound=decode(vid);require(abs(len(sound)/24000-total/30)<.1,'A/V drift')
  r=sp.run([ff,'-v','info','-i',str(vid),'-vf','blackdetect=d=0.2:pix_th=0.04','-f','null','-'],stderr=sp.PIPE,check=True)
  require(b'black_start' not in r.stderr,'Black frames detected')
  (out/'mix.wav').unlink()
 report=f'# {mode} · {len(media)} shots · {t}s + {profile["tail"]}s\n\nChecked timeline, BD references, portrait, CTA, clip lengths and duplicate fingerprints.\n\nSimilar views to review: {warn}\n\n'
 if mode=='render':report+='Decoded video and audio. 1080 × 1920, 30 fps. No black interval >= 0.2s. Peak %.3f.\n\n'%max(abs(sound))
 report+='Editorial review required for campus identity, scholarship conditions, pronunciation and pacing.'
 (out/'08-QA.md').write_text(report,encoding='utf8');print(report)
if __name__=='__main__':
 import argparse
 p=argparse.ArgumentParser();p.add_argument('mode',choices=['preview','render']);p.add_argument('job',type=Path);p.add_argument('out',type=Path)
 args=p.parse_args();produce(args.job,args.out,args.mode)
