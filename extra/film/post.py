from PIL import Image,ImageDraw,ImageFilter,ImageEnhance,ImageChops
import math,sys
D='/tmp/reel/'
def card(size,r):
 mask=Image.new('L',(size[0]*2,size[1]*2))
 ImageDraw.Draw(mask).rounded_rectangle((0,0,mask.width-1,mask.height-1),2*r,fill=255)
 return mask.resize(size,Image.Resampling.LANCZOS)
def onwhite(bg,source,w,h,y):
 p=Image.open(D+source+'.png').convert('RGBA').resize((w,h),Image.Resampling.LANCZOS)
 p=ImageEnhance.Color(p).enhance(.74)
 x=(bg.width-w)//2
 for distance,k,op in [(9,13,.17),(4,5,.11)]:
  mask=p.getchannel('A').filter(ImageFilter.GaussianBlur(k)).point(lambda a:a*op)
  bg.paste((50,64,53),(x,y+distance,x+w,y+distance+h),mask)
 bg.paste(p,(x,y),p)
paper=(223,226,225)
base=Image.new('RGB',(1920,1080),paper)
top=Image.new('RGB',(640,502),(249,248,244))
onwhite(top,'botanical',510,300,8)
onwhite(top,'edge',520,240,265)
base.paste(top,(1252,24),card(top.size,28))
dark=Image.new('RGB',(640,502),(13,22,29))
mask=card(dark.size,28)
bgmask=card((1204,1032),28)
icon=Image.new('RGBA',(320,320));d=ImageDraw.Draw(icon)
d.ellipse((4,4,316,316),fill=paper)
d.ellipse((25,25,295,295),fill=(34,91,92))
d.line((160,93,160,222),fill='white',width=16)
d.line((102,165,160,223,218,165),fill='white',width=16,joint='curve')
icon=icon.resize((80,80),Image.Resampling.LANCZOS)
def frame(i):
 scene=Image.open(D+'profile%03d.png'%min(max(i,12),356)).convert('RGB')
 scene=scene.resize((1204,986),Image.Resampling.LANCZOS)
 framed=Image.new('RGB',(1204,1032))
 framed.paste(scene,(0,23))
 framed.paste(scene.crop((0,0,1204,23)).transpose(Image.Transpose.FLIP_TOP_BOTTOM),(0,0))
 framed.paste(scene.crop((0,963,1204,986)).transpose(Image.Transpose.FLIP_TOP_BOTTOM),(0,1009))
 scene=framed
 img=base.copy()
 img.paste(scene,(24,24),bgmask)
 recon=Image.open(D+'orbit%03d.png'%(i%180)).convert('RGB')
 # Keep a narrow margin around the entire reconstructed volume.
 recon=recon.resize((630,404),Image.Resampling.LANCZOS)
 view=dark.copy()
 view.paste(ImageChops.screen(recon,Image.new('RGB',recon.size,(13,22,29))),(5,49))
 img.paste(view,(1252,554),mask)
 img.paste(icon,(1532,500),icon)
 return img
if __name__=='__main__':
 if len(sys.argv)>1:frame(int(sys.argv[1])).save(D+'proof.png')
 else:
  for i in range(360):sys.stdout.buffer.write(frame(i).tobytes())
