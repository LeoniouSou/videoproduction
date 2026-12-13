from PIL import Image,ImageFont,ImageDraw,ImageOps,ImageFilter
from pathlib import Path
from functools import lru_cache
import numpy as np, cv2
A=Path(__file__).resolve().parents[1]/'assets'
D=A
W,H=1080,1920
def asset(p,w):
 a=Image.open(D/p).convert('RGBA');return a.resize((w,int(w*a.height/a.width)),Image.Resampling.LANCZOS)
@lru_cache(None)
def ft(sz,weight=800):
 f=ImageFont.truetype(str(A/'m.ttf'),int(sz));f.set_variation_by_axes([weight]);return f
def resize(frame,w,h,r,focus):
 oh,ow=frame.shape[:2];m=max(w/ow,h/oh)*(1.02+.085*r)
 return cv2.warpAffine(frame,np.float32([[m,0,(w-ow*m)*focus],[0,m,(h-oh*m)*.46]]),(w,h),flags=cv2.INTER_LINEAR)
def rgb(img):return np.array(img)[:,:,[2,1,0]].copy()
def overlay(im,tile,x=0,y=0):
 ar,alpha=tile
 a=im[y:y+len(ar),x:x+ar.shape[1]]
 cv2.blendLinear(a,ar,1-alpha,alpha,dst=a)
def parts(o):
 a=np.asarray(o)
 return rgb(o),a[:,:,3].astype('float32')/255
Y='#ffdf22';P='#ff345d';K='#110f1f';C='#52fff1'
items=[]
def add(t,e,s,y,w,h,col=Y,r=3,style=0,x=516):
 col=globals().get(col,col)
 o=Image.new('RGBA',(1120,500));d=ImageDraw.Draw(o)
 if style:
  f=ft(72,900);size=min(72,int(72*(w-64)/f.getlength(s)))
  f=ft(size,900);w=min(w,int(f.getlength(s))+69);h=size+45
  for off,fill in [(10,K),(0,col)]:
   d.rectangle((560-w//2+off,250-h//2+off,560+w//2+off,250+h//2+off),fill,outline=K,width=6)
  d.text((560,246),s,font=f,anchor='mm',fill=K if col!=P else 'white')
 else:
  f=ImageFont.truetype(str(A/'Anton-Regular.ttf'),240)
  z=Image.new('RGBA',(int(f.getlength(s))+100,415));dz=ImageDraw.Draw(z)
  for off,fill,stroke,border in [(13,K,22,K),(0,'white',20,'white'),(0,col,12,K)]:dz.text((44+off,4+off),s,font=f,fill=fill,stroke_width=stroke,stroke_fill=border)
  z=z.crop(z.getbbox());h=min(h,round(z.height*w/z.width*1.2));w=min(w,round(z.width*h/z.height*1.35));z=z.resize((w,h),1)
  o.alpha_composite(z,((1120-w)//2,(500-h)//2))
 o=o.rotate(r,3,expand=True);o=o.crop(o.getbbox());items.append((t,e,x,y,o))
def host(t,e,y,w):
 z=asset('mrsu-portrait-cutout.webp',w);z=z.crop(z.getbbox())
 z=z.crop((0,0,z.width,int(z.height*.72)))
 a=Image.new('RGBA',(z.width+32,z.height+32));a.alpha_composite(z,(16,16))
 mask=np.array(a.getchannel('A'));mask=cv2.dilate(mask,np.ones((21,21),np.uint8))
 edge=Image.new('RGBA',a.size,'white');edge.putalpha(Image.fromarray(mask));edge.alpha_composite(a)
 items.append((t,e,513,y,edge))
def reaction(t,e,n,w):
 a=Image.open(A/('mrsu-host-'+n+'.jpg')).convert('RGBA').resize((w,w),1)
 mask=Image.new('L',a.size);ImageDraw.Draw(mask).ellipse((1,1,w-2,w-2),fill=255)
 a.putalpha(mask);ImageDraw.Draw(a).ellipse((1,1,w-2,w-2),outline='white',width=14)
 items.append((t,e,510,753,a))
