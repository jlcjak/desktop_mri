"""Generate quantitative figures directly from simulated data. No scanner connection."""
from study import *
from scipy.ndimage import map_coordinates
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
from matplotlib import font_manager
import subprocess
bg='#0B171E';text='#F0F6F5';soft='#A4B8BF';mint='#79DCCB';berry='#FF8896'
cmap=LinearSegmentedColormap.from_list('spin',[bg,'#17303F','#365B69','#699CA5','#B7DADC','#F2FAFA'])
red=LinearSegmentedColormap.from_list('plant',[bg,'#3F1423','#841F3B','#C83252','#E75364','#FF99A2'])
plt.rcParams.update({'font.family':'IBM Plex Sans' if any(f.name=='IBM Plex Sans' for f in font_manager.fontManager.ttflist) else 'DejaVu Sans','font.size':12,'text.color':text,'axes.facecolor':bg,'figure.facecolor':bg})
iv=Inverse(g,tau)
def data(name):
    a=np.load(D/(name+'-overnight.npz'))
    b=np.load(D/(name+'-quick.npz'))
    v=iv.solve(a['sampled'])
    q=reconstruct(b['sampled'],Grid(**json.loads(str(b['meta']))['g']),tau,n=161,window=.73).real[0]
    return v/v.max(),q/q.max()
def canvas(n=3,h=5):
    return plt.figure(figsize=(n*4,h),dpi=128)
def box(fig,i,img,title,tag,cm=cmap,n=3):
    ax=fig.add_axes([(i+.025)/n,.112,.95/n,.717])
    a=ax.imshow(img,cmap=cm,origin='lower',extent=(-10,10,-10,10),vmin=0,vmax=1,interpolation='bilinear')
    ax.set_axis_off()
    fig.text((i+.5)/n,.89,title,ha='center',va='center',size=16,weight='bold')
    fig.text((i+.5)/n,.06,tag,ha='center',va='center',size=11,color=soft)
    return ax,a
t=np.linspace(-10,10,321)
Y,X=np.meshgrid(t,t,indexing='ij')
def along(v):
    return map_coordinates(v,np.array([Y*29/24+14,np.full_like(Y,12),X/.8+12]),order=1)
def across(v,z):
    return map_coordinates(v,np.array([np.full_like(Y,z*29/24+14),Y/.8+12,X/.8+12]),order=1)
def bar(ax):
    ax.plot([4.2,9.2],[-9,-9],lw=2,c=soft)
    ax.text(6.7,-8.5,'5 mm',size=9,color=soft,ha='center')
def main():
    v,q=data('raspberry')
    a=density(X,0*X,Y,'raspberry')/.825
    fig=canvas()
    ax,_=box(fig,0,a,'Raspberry model','Cut lengthwise   /   7 mm cavity',red)
    bar(ax)
    box(fig,1,q,'23 min   ·   Projection','Looking down the hollow center')
    box(fig,2,along(v),'7 h 48 min   ·   3D scan','Simulated slice through the middle')
    fig.savefig(D/'raspberry.png'); plt.close(fig)
    fig=canvas()
    left,_=box(fig,0,a,'Raspberry model','Cut lengthwise',red)
    mid,_=box(fig,1,along(v),'Simulated MRI','Longitudinal slice')
    right,frame=box(fig,2,across(v,0),'Simulated MRI','Cross section at the line')
    for ax in [left,mid,right]:bar(ax)
    marks=[a0.axhline(0,color=mint,lw=1.5,xmin=.05,xmax=.95) for a0 in [left,mid]]
    h,w=fig.canvas.get_width_height()[::-1]
    command=['ffmpeg','-loglevel','error','-y','-f','rawvideo','-pix_fmt','rgba','-s',f'{w}x{h}','-r','30','-i','-','-an','-vcodec','libx264','-pix_fmt','yuv420p','-preset','fast','-crf','15','-movflags','+faststart',str(D/'raspberry.mp4')]
    with subprocess.Popen(command,stdin=subprocess.PIPE) as stream:
        for i in range(240):
            z=7.65*np.cos(2*np.pi*i/240)
            for m in marks:m.set_ydata([z,z])
            frame.set_data(across(v,z))
            fig.canvas.draw()
            stream.stdin.write(fig.canvas.buffer_rgba())
    assert stream.returncode==0
    plt.close(fig)
    fig=plt.figure(figsize=(14,9),dpi=128)
    for j,(key,label) in enumerate(zip(names,['Raspberry','Olive with pit','Hollow pepper','Solid control','Cored cucumber'])):
        v,q=data(key)
        for i,img in enumerate([density(X,0*X,Y,key)/.825,q,along(v)]):
            ax=fig.add_axes([.12+.175*j,.04+.293*(2-i),.175,.275])
            ax.imshow(img,cmap=red if i==0 else cmap,origin='lower',extent=(-10,10,-10,10),vmin=0,vmax=1,interpolation='bilinear')
            ax.set_axis_off()
            if i==0:ax.set_title(label,size=14,weight='bold',pad=10)
        if j==0:
            for i,tag in enumerate(['Input model\nSide view','23 min\nEnd view','7 h 48 min\nMiddle slice']):
                fig.text(.02,.177+.293*(2-i),tag,va='center',color=soft,size=13)
    fig.text(.02,.96,'Simulated samples',size=20,weight='bold')
    fig.text(.985,.965,'20 mm field shown    /    intensity adjusted per panel',ha='right',color=soft)
    fig.savefig(D/'candidates.png')
if __name__=='__main__':main()
