from PIL import ImageEnhance,Image,ImageFilter,ImageChops
from functools import lru_cache
import sys,math
D='/tmp/reel/'
plant=Image.open(D+'botanical.png').convert('RGBA')
plant=ImageEnhance.Color(plant).enhance(.58)
top=Image.new('RGB',(600,540),(230,229,224))
for offset,k,opacity in [(15,19,.24),(7,6,.16)]:
 shadow=plant.getchannel('A').filter(ImageFilter.GaussianBlur(k)).point(lambda x:x*opacity)
 top.paste((37,45,33),(19,104+offset,587,437+offset),shadow)
top.paste(plant,(16,104),plant)
@lru_cache(maxsize=85)
def volume(i):
 return Image.open(D+'soft%02d.png'%i).convert('RGB').resize((554,341),Image.Resampling.LANCZOS)
def frame(i):
 scene=Image.open(D+'satin%03d.png'%min(max(i,12),300)).convert('RGB')
 img=Image.new('RGB',(1920,1080),(19,19,19))
 img.paste(scene)
 img.paste(top,(1320,0))
 angle=42+41*math.sin(2*math.pi*i/360)
 n=int(angle)
 layer=Image.blend(volume(n),volume(n+1),angle-n)
 img.paste(ImageChops.screen(layer,Image.new('RGB',layer.size,(19,19,19))),(1343,639))
 return img
if __name__=='__main__':
 if len(sys.argv)>1:frame(int(sys.argv[1])).save(D+'proof.png')
 else:
  for i in range(360):sys.stdout.buffer.write(frame(i).tobytes())
