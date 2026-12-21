"""Optical counterpart of the volume. Reuses the analytical outline, thickness,
and branching model in engineering/specimen.py. No source photograph."""
exec(compile(open(view+'style.py').read(),'style.py','exec'))
import numpy as np
samples={'np':np}
exec(compile(open(root/'extra/engineering/specimen.py').read(),'specimen.py','exec'),samples)
def leaf_material():
    m=mkmat('Succulent','388046',.48,.00,.09,shine=.26)
    p,add,link=tex(m)
    p.inputs['Subsurface Weight'].default_value=.12
    p.inputs['Subsurface Scale'].default_value=.00035
    p.inputs['Subsurface Radius'].default_value=(.82,1.,.55)
    col=add('Attribute',(-849,182));col.attribute_name='green'
    tc=add('TexCoord',(-1390,-160))
    noise=add('TexNoise',(-1080,-100));noise.inputs['Scale'].default_value=1540
    noise.inputs['Detail'].default_value=4.5;noise.inputs['Roughness'].default_value=.7
    link(tc.outputs['Object'],noise.inputs['Vector'])
    cells=add('TexVoronoi',(-1080,-610))
    cells.inputs['Scale'].default_value=8800.
    link(tc.outputs['Object'],cells.inputs[0])
    bump=add('MixRGB',(-678,-400))
    bump.inputs[0].default_value=.57
    link(noise.outputs[0],bump.inputs[1]);link(cells.outputs[0],bump.inputs[2])
    c=add('ValToRGB',(-712,-94))
    c.color_ramp.elements[0].color=srgb('3E6335')
    c.color_ramp.elements[1].color=srgb('FFF6B7')
    c.color_ramp.elements[0].position=.23;c.color_ramp.elements[1].position=.72
    link(noise.outputs[0],c.inputs[0])
    mx=add('MixRGB',(-421,125));mx.blend_type='MULTIPLY';mx.inputs[0].default_value=.58
    link(col.outputs[0],mx.inputs[1]);link(c.outputs[0],mx.inputs[2])
    link(mx.outputs[0],p.inputs['Base Color'])
    relief(m,bump.outputs[0],.000031,.38)
    return m
def optical():
    turn=452
    length=600
    z,a=np.meshgrid(np.linspace(-10.6497,9.6995,length),np.arange(turn)*np.pi*2/turn,indexing='ij')
    c,w,u=samples['outline'](z)
    x=c+w*np.cos(a)*(1+.024*np.sign(np.cos(a))*np.sin(z*1.53))
    h,l,r,stem,edge,v,minor=samples['surface'](x,z)
    y=np.where(np.sin(a)>=0,h,l)
    # Hue variation follows the same veins, petiole and margin as in the phantom.
    leaf=np.array(srgb('125135')[:3])
    sun=np.array(srgb('489344')[:3])
    vein=np.array(srgb('C4C576')[:3])
    border=np.array(srgb('BB6741')[:3])
    def mix(a,b,x):
        d=np.clip(x,0,1)[...,None]
        return a*(1-d)+b*d
    light=.10+.76*u+.074*np.sin(z*1.81+x*2.7)+.047*np.cos(x*3.1)+.14*np.sin(1.40*z-2.61*x)*np.sin(.84*x-.75*z)
    color=mix(leaf,sun,light)
    veinweight=np.maximum.reduce([.68*stem**3,.50*v**3,.16*minor**1.5])
    veinweight*=np.where(np.sin(a)>0,1.,.38)
    color=mix(color,vein,veinweight)
    color=mix(color,border,(edge-.974)*31.3*u+np.clip((u-.933)*9.1,0.,1.))
    color=mix(color,np.array(srgb('90BF63')[:3]),np.clip(-(z+8.45)*2.1,0,1)*.46)
    color=mix(color,np.array(srgb('774F29')[:3]),np.clip(-(z+10.33)*5.8,0,1)*.79)
    # Freckles vary in size, hue, and density towards the leaf margin.
    rand=np.random.default_rng(1284)
    for i in range(220):
        X=rand.uniform(-6.,6.);Z=rand.uniform(-8.,9.2)
        sl=(np.abs(z[:,0]-Z)<.52)
        R=rand.uniform(.018,.075)
        weight=np.exp(-((x[sl]-X)**2+(z[sl]-Z)**2)/R**2)
        color[sl]=mix(color[sl],np.array(srgb('B9BF66' if i%7 else '5F3B1C')[:3]),weight*.65)
    # World basis z,x,y, matching the machine.
    pts=(np.stack([z,x,y],-1).reshape(-1,3)*.001)
    faces=[]
    for i in range(length-1):
        for j in range(turn):
            s=i*turn+j;t=i*turn+(j+1)%turn
            faces.append((s,t,t+turn,s+turn))
    faces.append(tuple(reversed(range(turn))))
    faces.append(tuple(range((length-1)*turn,length*turn)))
    data=bpy.data.meshes.new("Optical surface")
    data.from_pydata(pts.tolist(),[],faces);data.update()
    ob=bpy.data.objects.new('Leaf',data)
    scr.collection.objects.link(ob)
    data.materials.append(leaf_material())
    attr=data.color_attributes.new(name='green',type='FLOAT_COLOR',domain='POINT')
    data.polygons.foreach_set('use_smooth',np.ones(len(faces),np.bool_))
    rgba=np.c_[color.reshape(-1,3),np.ones(len(pts))]
    attr.data.foreach_set("color",rgba.astype(np.float32).ravel())
    return ob,pts
def shoot(preset=0,width=920,height=705,roll=8,alpha=False,samples=42):
    reset()
    plant,pts=optical()
    # Broad soft lights with slight transmission through the leaf edges.
    w=bpy.data.worlds.new("Overcast")
    scr.world=w;w.use_nodes=True
    n=w.node_tree.nodes['Background'];n.inputs[0].default_value=(.89,.94,1.,1.)
    n.inputs[1].default_value=.28
    area("North",(-33,-17,50),(0,0,0),.034,37,29,(1.,.948,.82))
    area("Fill",(29,-22,27),(0,0,1),.012,36,37,(.86,.94,1.))
    area("Edge",(11,36,15),(0,0,0),.045,28,21,(1.,.975,.88))
    if not alpha:floor(np.min(pts[:,2])*1000-.11,mkmat('Table','EEEEEA',.84))
    el,pitch,span=[(42,-8,23.9),(76,-12,23.3),(14,7,23.3),(40,25,23.3)][preset]
    obs=Vector((cos(radians(el))*sin(radians(pitch)),-cos(radians(el))*cos(radians(pitch)),sin(radians(el))))
    camera=view_from(obs*110,(-.29,.03,.00),span)
    camera.rotation_euler=(camera.rotation_euler.to_quaternion()@Quaternion((0,0,1),radians(-roll))).to_euler()
    settings(width,height,samples,alpha)
    scr.view_settings.look='AgX - Medium High Contrast'
    scr.view_settings.exposure=-.45
    return plant,camera

