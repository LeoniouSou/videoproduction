import sys

from scipy.io import wavfile
from scipy.signal import butter,sosfilt
import numpy as np
S=24000
N=int(61.5*S)
v=np.zeros(N);b=v.copy();g=v.copy()
rng=np.random.default_rng(86)
def put(a,s,x):
 i=round(s*S);n=min(len(x),N-i);a[i:i+n]+=x[:n]
def t(d):return np.arange(round(S*d))/S
def noise(x,f):return sosfilt(butter(2,f,fs=S,btype='bandpass',output='sos'),rng.normal(size=len(x)))
p=np.pi*2
for i in range(123):
 s=i*.5
 if s in (4,9,9.5,15.5,16,23,23.5,24,35.5,38,38.5,39,39.5,40,40.5,41,41.5,42,42.5,44.5,45,51.5,55.5,60.5,61):continue
 x=t(.38)
 kick=.49*np.tanh(1.9*np.sin(p*(55*x+3.3*(1-np.exp(-37*x)))))*np.exp(-9*x)+.13*noise(x,[1500,7000])*np.exp(-230*x)
 if i not in (20,22,26,28,50,52,72):put(b,s,kick)
 if i in [2,7,11,15,17,26,31,35,43,45,52,86,87,93,99,104,111,114]:put(b,s+.25,kick*.7)
 if i%2:
  x=t(.2);put(g,s,.23*noise(x,[960,8200])*(np.exp(-18*x)+.5*(x%.012<.005)*(x<.036))+.09*np.sin(p*188*x)*np.exp(-31*x))
 x=t(.14);put(g,s+.25,.115*noise(x,[5800,10700])*np.exp(-28*x))
 if i>=40 or i<8:put(g,s+.375,.064*noise(x,[6200,10000])*np.exp(-65*x))
 root=[55,55,65.406,49,43.65,43.65,49,51.91][i%8]
 if i in (9,12,27,32,40,47,54):root=55
 x=t(.29 if i%4!=3 else .18)
 y=p*root*x
 put(b,s+.155,.192*np.tanh(1.7*np.sin(y)+.69*np.sin(2*y)+.42*np.sin(3*y))*np.minimum(1,120*x)*np.minimum(1,(x[-1]-x)*50))
 if i%4 in [0,3] or 34<=i<=45 or 75<=i<=79 or 85<=i<=92 or 102<=i<=116 or i in (9,27,47):
  x=t(.30)
  for k in [4,6,9]:
   z=p*root*k*x
   a=.045*(np.sin(z+.95*np.sin(z*2)*np.exp(-16*x))+.5*np.sin(2*z))*np.minimum(1,100*x)*np.exp(-11*x)
   put(g,s+.035,a);put(g,s+.41,a*.24)
for s in (2,4.5,6,9,12,17,20,23,25,27.5,30.5,33,36,43,45.5,47,49.5,52,54,56,57,60):
 x=t(.27);put(g,s-.27,.14*noise(x,[600,8700])*(x/.27)**3)
 x=t(.4);put(g,s,.13*noise(x,[3600,10300])*np.exp(-10*x))
for s in (2,17,30.5,36,43,47,54,60):
 for j,f in enumerate([880,1318,1760]):
  x=t(.45);put(g,s+.085*j,.073*np.sin(p*f*x)*np.exp(-10*x))
for s in (4.5,12,18.5,21,25,29,30,33,38,40.33,43.5,49.5,52,57.5):
 x=t(.13);put(g,s,.14*np.sin(p*(790*x-2170*x*x))*np.exp(-24*x))
for s in (5.5,11.5,16.5,22.5,27,32.5,35.5,46.5,49,53.5,55,59.5):
 for j in range(4):
  x=t(.105);put(g,s+j*.125,.105*noise(x,[600,6500])*np.exp(-31*x)*(1+j*.27))
# Leave the host's question exposed before the downbeat.
for track in (b,g):
 track[int(37.92*S):38*S]*=np.linspace(1,0,38*S-int(37.92*S))
 track[38*S:int(42.8*S)]=0
x=t(.19)
put(g,38,.083*np.sin(p*(930*x-1920*x*x))*np.exp(-14*x))
put(g,40.33,.067*np.sin(p*(680*x+1180*x*x))*np.exp(-17*x))
x=t(.34)
put(b,43,.17*np.sin(p*(45*x+2.8*(1-np.exp(-26*x))))*np.exp(-9*x))
