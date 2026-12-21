"""Parts inventory from actual source meshes. All dimensions in millimetres.
This is a separated presentation. De-energized assemblies only. Never lay out
real, loose NdFeB cubes like this. Keep them separated and mechanically captured.
"""
exec(compile(open(view+'motion.py').read(),'motion.py','exec'))
from collections import Counter
import itertools
def box3(os,mat=Matrix.Identity(4)):
    a=[mat@Vector(p) for o in os for p in o.bound_box]
    return [Vector(min(q[i]for q in a)for i in range(3)),Vector(max(q[i]for q in a)for i in range(3))]
def inv_rows(all_parts=False,tools=False):
    a=placements if all_parts else [r for r in placements if r['ref'] in ('CTRL','G1','G2')]
    add=[dict(file=k,ref=k.upper(),group='Tooling',motion='fixed',cad=[1,0,0,0,0,1,0,0,0,0,1,0])
         for k in ['fit_tile','fit_plug','loading_mask']]
    return sorted(a+(add if tools else []),key=lambda p:p['ref'])
def to_mat(rot=(0,0,0)):
    if isinstance(rot,Matrix):return rot.copy()
    return Euler(tuple(radians(v)for v in rot),'XYZ').to_matrix().to_4x4()
def position(model,r,ref,x,y,rot=(0,0,0),z=0,pivot=None):
    R=to_mat(rot)
    a,b=box3(r[ref],R)
    off=(a+b)*.5
    off[2]=a[2]
    off=mm((x,y,z))-off
    pose=Matrix.Translation(off)@R
    for o in r[ref]:o.matrix_world=pose
    model[ref]=[r[ref][0].get('part'),mm3(a+off),mm3(b+off)]
    return pose
def init(rows):
    reset()
    colours=palette()
    r=create_assets(rows,colours)
    bpy.context.view_layer.update()
    return colours,r,{}
def overhead(centre,span):
    cam=view_from((centre[0],centre[1],1000.),centre,span)
    cam.rotation_euler=(0,0,0)
    return cam
def check_lay(d,min_xy=2.):
    gaps=[]
    for a,b in itertools.combinations(d,2):
        f,m,M=d[a]
        g,n,N=d[b]
        p=np.maximum(np.maximum(np.array(m)-N,np.array(n)-M),0)
        if p[2]<.01 and np.linalg.norm(p[:2])<min_xy:gaps.append((a,b,float(np.linalg.norm(p[:2]))))
    if gaps:raise ValueError(gaps[:10])
def flat_light(M,large=False):
    mult=2.4 if large else 1.
    floor(-.01,M['table'])
    w=bpy.data.worlds.new("Ambient");scr.world=w;w.use_nodes=True
    n=w.node_tree.nodes['Background'];n.inputs[0].default_value=(.85,.94,1.,1.)
    n.inputs[1].default_value=.36
    for name,p,E,size,c in [
         ("Overhead softbox",(-270,205,474),6.2,(395,342),(1.,.945,.84)),
         ("Printed legend",(260,-210,382),2.72,(380,320),(.835,.935,1.)),
         ("Edge light",(343,212,166),1.85,(150,395),(.97,.96,1.))]:
        centre=Vector((500,278,0)) if large else Vector((0,0,0))
        if large:E*={'Overhead softbox':1.16,'Printed legend':.56,'Edge light':.26}[name]
        area(name,centre+Vector(p)*mult,centre,E*mult**2,size[0]*mult,size[1]*mult,c)
def boards(q=0,front=True):
    colors,r,d=init(inv_rows())
    if not q:
        position(d,r,'CTRL',-74,0)
        position(d,r,'G1',42,0)
        position(d,r,'G2',113,0,(0,180,0))
        check_lay(d)
        cam=view_from((0,-340,1000.),(0,0,3),327)
    elif q==1:
        position(d,r,'CTRL',0,0)
        cam=overhead((0,0,3),160)
        for k in ['G1','G2']:
            for o in r[k]:o.hide_render=True
    elif q==2:
        for o in r['CTRL']:o.hide_render=True
        position(d,r,'G1',-36,0)
        position(d,r,'G2',36,0,(0,180,0))
        cam=overhead((0,0,3),147)
    else:
        position(d,r,'CTRL',0,0)
        for k in ['G1','G2']:
            for o in r[k]:o.hide_render=True
        cam=view_from((393,-555,570),(8,0,5),185)
    flat_light(colors)
    bpy.context.view_layer.update()
    return colors,r,d,cam
def components(show_wires=True):
    rows=inv_rows(True,True)
    M,r,d=init(rows)
    def place(*args):return position(d,r,*args)
    def together(anchor,ref,coord='scanner'):
        # The shaft, field inserts and coil stay with their parent assemblies.
        P=plac[anchor]@matrix(byRef[anchor][coord]).inverted()@matrix(byRef[ref][coord])
        for o in r[ref]:o.matrix_world=P
        a,b=box3(r[ref],P)
        coupled[ref]=[r[ref][0].get('part'),mm3(a),mm3(b)]
    plac={};coupled={}
    place("PLY",191,116,(90,0,90))
    place("CTRL",112,135,(0,0,0),12.04)
    place("G1",236,137,(0,0,180),12.04)
    place("G2",316,137,(0,0,180),12.04)
    place("REAR",99,471)
    place("FRONT",283,471)
    place("LOADING_MASK",84,310)
    place("BRIDGE",227,333)
    place("FIT_TILE",202,255)
    place("FIT_PLUG",270,255)
    place("GUARD",335,353)
    place("CAP",335,275)
    for i,x in enumerate([460,614,768,922],1):
        key="PAN"+str(i)
        plac[key]=place(key,x,471)
        for k in range(16):together(key,"M"+str((i-1)*16+k+1))
        place("LID"+str(i),x,312)
    horizontal=(0,90,0)
    # From the field cage to its two end fasteners for each tie.
    for i in range(4):
        k=str(i+1)
        y=207-17*i
        place("STUD"+k,524,y,horizontal)
        for kind,x in [('RN',397),('RW',412),('FW',636),('FN',651)]:
            place(kind+k,x,y)
        place("SLEEVE"+k,426,121.5-29*i,horizontal)
        for j in range(3):place('SP'+str(j+1)+'-'+k,481+24*j,121.5-29*i)
        place('POST'+k,553,121.5-29*i)
    for i in range(6):
        x=593+26*(i%3)
        y=131-30*(i//3)
        place('WS'+str(i+1),x,y,(-90,0,0))
        nm=('CB'+str(i+1) if i<4 else 'MB'+str(i-3))
        place(nm,x,y-64,(-90,0,0))
        place(('CN'+str(i+1) if i<4 else 'MN'+str(i-3)),x+11,y-64)
    plac['MOTOR']=place('MOTOR',710,182,(0,0,90))
    together('MOTOR','SHAFT')
    plac['FORMER']=place('FORMER',738,107,horizontal)
    together('FORMER','L1')
    place("DRIVE",738,44,horizontal)
    place("TUBE",891,116,horizontal)
    place("INSERT1",892,69,(-90,0,-90))
    place("INSERT2",892,30,(-90,0,-90))
    check_lay(d)
    d.update(coupled)
    assert sorted(d)==sorted(i['ref']for i in rows)
    # Display leads only, dimensions of plugs to be confirmed on receipt.
    if show_wires:display_leads(M)
    M['table'].node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value=srgb('A7B2B0')
    M['nickel'].node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value=srgb('849498')
    flat_light(M,True)
    cam=overhead((500,278,2),1035.)
    bpy.context.view_layer.update()
    record=dict(positions=d,counts=Counter(o[0]for o in d.values()),extent=[1035,582.1875],centre=[500,278])
    (engineering/'laid-out-parts.json').write_text(json.dumps(record,indent=2)+'\n')
    return M,r,d,cam
def display_leads(M):
    cc=bpy.data.collections.new("Cable examples");scr.collection.children.link(cc)
    wire=[mkmat("Wire "+str(i),v,.57) for i,v in enumerate(['355784','A04F4F','D3AC54','2B3237','C57536'])]
    def harness(pts,z,n=4,plug=True):
        # World X and Y in the tabletop shot, converted to scanner coordinates.
        path=[[y,z,x]for x,y in pts]
        c={'path':path,'key':'G1' if n==4 else 'motor','od':4.2 if n==4 else 4.65}
        if n==5:
            # Show loose crimped extensions separately at full nominal length.
            for j in range(n):
                polyline('Wire '+str(j),[[y+1.6*(j-2),z,x]for x,y in pts],1.46,wire[j],cc,'motor lead')
            for i in ([0,-1] if plug else [-1]):
                x,y=pts[i]
                polyline('Socket',[[y-4.5,z,x],[y+4.5,z,x]],6.5,M['nylon'],cc,'motor lead')
        else:
            tube_group(c,M,wire,M['jade'])(cc)
    for j in range(2):harness([(92,33+18*j),(292,33+18*j)],14.45)
    # Two 150 mm extensions, with the motor's own cable curled between them.
    for j in range(2):harness([(821,154+57*j),(971,154+57*j)],3.3,5)
    # Parallel wire curves on the fitted motor's pigtail.
    p=np.linspace(0,1,65)
    a=np.stack([726+225*p,182+6*np.sin(2*np.pi*p)],1)
    harness(a,3.3,5,False)

