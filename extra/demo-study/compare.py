from plot import *
from short import volume
from side import view
def series(name):
    coarse=volume(np.load(D/(name+'-coarse.npz'))['sampled'])
    coarse=coarse/coarse.max()
    s=view(np.load(D/(name+'-side.npz'))['sampled'])
    s=s/s.max()
    fine,q=data(name)
    return [map_coordinates(s,[Y*145/24+72,X*121/20+60],order=1),map_coordinates(coarse,[Y*61/24+30,np.full_like(Y,30),X*61/24+30],order=1),along(fine)]
def main():
    fig=plt.figure(figsize=(12,8),dpi=128)
    for i,name in enumerate(['raspberry','olive']):
        for j,img in enumerate(series(name)):
            ax=fig.add_axes([.105+.295*j,.055+.4*(1-i),.296,.393])
            ax.imshow(img,cmap=cmap,origin='lower',extent=(-10,10,-10,10),vmin=0,vmax=1,interpolation='bilinear')
            ax.set_axis_off()
            if i==0:ax.set_title(['29 min   /   Projection','74 min   /   3D slice','7 h 48 min   /   3D slice'][j],size=14,weight='bold',pad=8)
    fig.text(.028,.65,'Raspberry',va='center',color=mint,size=13)
    fig.text(.028,.25,'Whole olive',va='center',color=mint,size=13)
    fig.text(.03,.94,'Simulated scans',size=19,weight='bold')
    fig.text(.969,.94,'Same orientation and scale    /    20 mm across',ha='right',size=12,color=soft)
    fig.savefig(D/'timing.png');plt.close(fig)
    v,q=data('olive')
    fig=canvas()
    left,_=box(fig,0,density(X,0*X,Y,'olive')/.74,'Whole olive model','Assumed pit width   /   6.7 mm',LinearSegmentedColormap.from_list('green',[bg,'#455331','#A8C46E']))
    mid,_=box(fig,1,along(v),'Simulated MRI','Longitudinal slice')
    right,frame=box(fig,2,across(v,0),'Simulated MRI','Cross section at the line')
    for ax in [left,mid,right]:bar(ax)
    marks=[a0.axhline(0,color=mint,lw=1.5,xmin=.05,xmax=.95) for a0 in [left,mid]]
    h,w=fig.canvas.get_width_height()[::-1]
    command=['ffmpeg','-loglevel','error','-y','-f','rawvideo','-pix_fmt','rgba','-s',f'{w}x{h}','-r','30','-i','-','-an','-vcodec','libx264','-pix_fmt','yuv420p','-preset','fast','-crf','15','-movflags','+faststart',str(D/'olive.mp4')]
    with subprocess.Popen(command,stdin=subprocess.PIPE) as stream:
        for i in range(240):
            z=7.65*np.cos(2*np.pi*i/240)
            for m in marks:m.set_ydata([z,z])
            frame.set_data(across(v,z))
            fig.canvas.draw()
            stream.stdin.write(fig.canvas.buffer_rgba())
    assert stream.returncode==0
if __name__=='__main__':main()
