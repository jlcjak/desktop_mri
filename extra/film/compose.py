from PIL import Image,ImageDraw,ImageFont,ImageChops,ImageFilter
import numpy as np,sys,math,os
D='/tmp/reel/'
teal='#6be8dd';white='#eff6fa';gray='#97aebf';muted='#54718a';panel='#0a1521';gold='#ffbb73'
def font(size,kind):
 return ImageFont.truetype('/usr/share/fonts/TTF/JetBrainsMonoNerdFont-Regular.ttf' if kind=='m' else os.path.expanduser('~/.local/share/fonts/ibm-plex/IBMPlexSans-'+kind+'.ttf'),size)
fonts={}
leaf=Image.open(D+'leaf.png').convert('RGBA')
scan=Image.open(D+'vol00.png').convert('RGB')
def frame(i):
 j=min(312,max(24,i));t=j-24;pos=t/12
 phase=t%12
 count=min(24,int(pos)+(phase>=9))
 scene=Image.open(D+'cam%03d.png'%j).convert('RGB')
 img=Image.new('RGB',(1920,1080),panel);img.paste(scene)
 draw=ImageDraw.Draw(img)
 def line(x,y,x1,y1,color,w=1):draw.line((x,y,x1,y1),color,w)
 def txt(x,y,text,size,color=white,k='m',anchor='lt'):
  if (size,k) not in fonts:fonts[size,k]=font(size,k)
  draw.text((x,y),text,font=fonts[size,k],fill=color,anchor=anchor)
 def arrow(x,y,down,col):
  if down:draw.line((x-8,y-9,x,y,x+8,y-9),col,3)
  else:draw.line((x-10,y-8,x,y,x-10,y+8),col,3)
 line(1320,0,1320,1080,'#2c4151',2)
 txt(66,56,'MR   /   01     •     CONCEPT STUDY',20,teal)
 txt(62,99,'Desktop MRI',62,white,'SemiBold')
 txt(67,188,'Rotary acquisition   /   24 axial slices',24,'#c1d1df','Regular')
 # A leader connects the field center to the enlarged specimen.
 x,y=854,419
 pulse=0 if i<24 or i>=312 else (1-phase/12)
 for radius in [10,18+int(pulse*11)]:
  draw.ellipse((x-radius,y-radius,x+radius,y+radius),outline=teal if radius==10 else '#79a7aa',width=2)
 draw.line((x+15,y-15,1105,263,1360,263),teal,2)
 arrow(1360,263,False,teal)
 txt(1117,227,'SAMPLE',18,teal)
 txt(1366,55,'01',22,teal);txt(1425,49,'Succulent leaf',34,white,'Medium')
 txt(1425,99,'Virtual specimen   /   24 mm',21,gray,'Regular')
 img.paste(leaf,(1320,122),leaf)
 # active slice at corresponding anatomical position
 if 24<=i<312:
  mid=1350+round(22.5*(min(23,int(pos))+.5))
  img.paste(Image.new('RGB',(22,284),gold),(mid-11,151),Image.new('L',(22,284),36))
  line(mid,151,mid,435,gold,2)
  draw.polygon([(mid-6,146),(mid+6,146),(mid,153)],fill=gold)
 for n in range(25):
  q=1350+round(n*22.5)
  line(q,461,q,461-(11 if n%6==0 else 5),teal if n<=pos else muted,2)
 line(1620,479,1620,539,teal,2);arrow(1620,539,True,teal)
 line(1350,509,1584,509,'#243b4c');line(1656,509,1890,509,'#243b4c')
 txt(1366,575,'02',22,teal);txt(1425,569,'Ideal reconstruction',32,white,'Medium')
 txt(1425,616,'Simulated MR volume',21,gray,'Regular')
 roi=(1328,641,1913,1001);bg=img.crop(roi)
 for n in range(12):
  for m in range(7):bg.putpixel((28+n*48,30+m*48),(50,77,91))
 if i>=312:display=Image.open(D+'vol%02d.png'%round((i-312)*48/47)).convert('RGB')
 else:
  u=round(22.5*pos)+23
  display=Image.new('RGB',scan.size)
  if i>24:display.paste(scan.crop((0,0,u,360)))
  if i>=24:
   d=ImageDraw.Draw(display)
   d.line((u,32,u,328),fill='#418a99',width=1)
   d.line((u-6,32,u+6,32),fill=teal,width=2)
   d.line((u-6,328,u+6,328),fill=teal,width=2)
 img.paste(ImageChops.screen(bg,display),roi[:2])
 line(1350,1010,1890,1010,'#263848')
 txt(1350,1032,'1 mm slices',19,gray)
 txt(1890,1032,'36 views per slice',19,gray,anchor='rt')
 # instrument readout
 img.paste(Image.new('RGB',(1320,110),'#081420'),(0,970),Image.new('L',(1320,110),218))
 status='READY' if i<24 else 'VOLUME COMPLETE' if i>=312 else 'ACQUIRING'
 draw.ellipse((63,1015,78,1030),fill=teal if status!='ADVANCING' else gold)
 txt(96,1013,status,21,white)
 for n in range(24):
  x=356+n*30
  draw.rounded_rectangle((x,1016,x+24,1029),radius=2,fill=teal if n<count else gold if n==count and i>=24 else '#304354')
 txt(1255,1012,'%02d / 24'%count,23,white,anchor='rt')
 return img
if __name__=='__main__':
 for i in range(*map(int,sys.argv[1:])):
  im=frame(i)
  if os.environ.get('PIPE'):sys.stdout.buffer.write(im.tobytes())
  else:im.save(D+'frame%d.png'%i)
