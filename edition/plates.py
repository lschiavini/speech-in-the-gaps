"""Draw the frontispiece and the audio strip as monochrome vector engravings."""
from pathlib import Path
import math,wave
import numpy as np
p=Path('edition')
def pol(a,r):return 160+r*math.cos(a),130+r*math.sin(a)
def pt(a,r):return '%.2f,%.2f'%pol(a,r)
def path(d,w=.45,f='none'):return f'<path d="{d}" fill="{f}" stroke="black" stroke-width="{w}"/>'
def disk(r,fill='none',w=.45):return f'<circle cx="160" cy="130" r="{r}" stroke="black" stroke-width="{w}" fill="{fill}"/>'
def begin(w,h):return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}">'
with wave.open('work/jobs.wav') as f:
 f.setpos(5319360)
 a=np.frombuffer(f.readframes(82880),dtype='<i2').astype(float)
def env(n):
 y=np.array([max(abs(z)) for z in np.array_split(a,n)])
 return np.log1p(y)/np.log1p(y.max())
s=begin(320,260)
for i in range(240):
 t=i*math.pi/120
 r=84+16*math.cos(16*t)+9*math.cos(32*t)+13*abs(math.cos(4*t))
 s+=path(f'M{pt(t-.006,45)}L{pt(t,r)}L{pt(t+.006,45)}Z',.17,'black' if i%3 else 'white')
for k in range(8):
 t=k*math.pi/4
 for sign in (-1,1):
  for j in range(7):
   b=t+sign*.195
   s+=path(f'M{pt(t+sign*.11,67)}Q{pt(b-sign*.086,83+j*2)} {pt(b,105)}Q{pt(b+sign*.086,83+j*2)} {pt(t+sign*.28,67)}',.5)
  for j in range(8):
   b=t+sign*.097
   s+=path('M'+'L'.join(pt(b+sign*(.0013*(100-v)*math.cos(v/17)),v+j*.3) for v in range(63,99,2)),.3)
s+=disk(76,'white',1.1)+disk(73)+disk(69,'black',.6)+disk(67,'white')
for i in range(120):
 t=math.pi*i/60
 s+=path(f'M{pt(t,70)}L{pt(t,72)}',.75)
for i,v in enumerate(env(480)):
 t=i*math.pi/240
 s+=path(f'M{pt(t,32)}L{pt(t,35+31*v**3)}',.55 if i%2 else .32)
s+=disk(33,'white',1.3)+disk(30)+disk(27,'black')
for k in range(22):
 u=k-10.5
 h=math.sqrt(25**2-(2.18*u)**2)
 s+=f'<path d="M{160-h} {130+2.18*u}h{2*h}" stroke="white" stroke-width="{.3+.06*k}"/>'
s+=f'<path d="M132 130Q160 98 188 130Q160 162 132 130Z" fill="white" stroke="black" stroke-width="1.4"/>'
s+=disk(12,'white')+disk(9,'black')+'<circle cx="163" cy="126" r="2.6" fill="white"/>'
for sign in (-1,1):
 for k in range(5):
  x=160+sign*(127+k*6)
  s+=path(f'M{x-2.1} 130l2.1 -2.1l2.1 2.1l-2.1 2.1Z',.3,'black')
(p/'sun.svg').write_text(s+'</svg>')
s=begin(680,134)
for i,b in enumerate(np.array_split(a,680)):
 amp=60*max(abs(b))/np.max(abs(a))
 s+=path(f'M{i} {67-amp:.2f}v{2*amp+.75:.2f}',.96)
(p/'pause.svg').write_text(s+'</svg>')
