"""Prepare the hardware for the self-contained WebGL assembly explainer.
Run using the Blender tool with project and view set as in other render scripts.
All part coordinates from the imported hardware library. No CAD edits.
"""
exec(compile(open(view+'loading.py').read(),'loading.py','exec'))
import zlib,base64,hashlib,struct
def encode_mesh(o,mesh):
    n=len(mesh.vertices);m=len(mesh.loops)
    if not n or not m:return
    loc=np.empty(3*n,dtype=np.float32);mesh.vertices.foreach_get('co',loc)
    M=np.array(o.matrix_world,dtype=float)
    points=loc.reshape(-1,3)@M[:3,:3].T*1.e3+M[:3,3]*1.e3
    # Keep one byte in each colour for prototyping materials. Normals are
    # corner normals so the physical edges and smooth cylinder faces differ.
    mats=[]
    for mat in mesh.materials:
        if mat is None:mats.append([.5,.5,.5]);continue
        color=np.clip(np.array(mat.diffuse_color[:3]),0,1)
        if o.get('ref')=='LEAF':color=np.array([.093,.326,.168])
        mats.append(color)
    if not mats:mats=[[.4,.4,.4]]
    mats=np.array(mats)
    mats=np.round(np.clip(np.where(mats<=.0031308,12.92*mats,1.055*mats**(1/2.4)-.055),0,1)*255).astype('u1')
    mesh.calc_loop_triangles()
    faces=mesh.loop_triangles
    l=np.empty(len(faces)*3,dtype=np.int32);faces.foreach_get('loops',l)
    ff=np.empty(len(faces),dtype=np.int32);faces.foreach_get('material_index',ff)
    uses=np.empty(m,dtype=np.int32);mesh.loops.foreach_get('vertex_index',uses)
    normals=np.empty(m*3,dtype=np.float32)
    mesh.corner_normals.foreach_get('vector',normals)
    normals=normals.reshape(-1,3)@np.linalg.inv(M[:3,:3])
    normals/=np.maximum(1.e-9,np.linalg.norm(normals,axis=1,keepdims=True))
    dtype=np.dtype([('pos','<i2',(3,)),('normal','i1',(3,)),('rgb','u1',(3,))])
    pos=np.rint(points*140)
    if np.max(abs(pos))>=32766:raise ValueError((o.name,points.min(0).tolist(),points.max(0).tolist()))
    buf=np.empty(len(l),dtype=dtype)
    buf['pos']=pos[uses[l]]
    buf['normal']=np.rint(normals[l]*127)
    buf['rgb']=mats[np.repeat(ff,3)]
    vertices,idx=np.unique(buf.view('V12').ravel(),return_inverse=True)
    return vertices,idx.reshape(-1),points.min(0),points.max(0)
def bundle():
    global cables
    cables=json.loads((engineering/'paths-short.json').read_text())
    M,rig,starts,cam=load_setup()
    # Keep a lightweight *display copy* of the illustrative plant. Neither
    # manufactured hardware nor the scalar reconstruction is simplified.
    opt=rig['LEAF'][0]
    mod=opt.modifiers.new('Web specimen only','DECIMATE');mod.ratio=.052
    bpy.context.view_layer.update()
    objs=[o for o in scr.objects if o.get('motion')and o.get('ref')and o.get('part')and o.type in ('MESH','CURVE')]
    def group(o):
        return o['ref'],o['part'],o.get('assembly','plant'),o['motion']
    buckets=defaultdict(list)
    for o in objs:
        if o['part']=='dressing' and o['ref'] not in ['SEND','TANK','motor lead','G1 lead','G2 lead']:continue
        if o['part'] in ('gradient','console') and '_soldermask' in o.name:
            # Remove translucent mask *only in this browser explainer*. Expose
            # etched copper rather than rendering a second opaque green layer.
            continue
        buckets[group(o)].append(o)
    indices=[];positions=[];info=[];start=0;offset=0
    deps=bpy.context.evaluated_depsgraph_get()
    for (ref,part,assembly,motion),all_o in buckets.items():
        low=[];high=[];n=0
        for o in all_o:
            if o.type=='CURVE' or o.get('ref')=='LEAF':
                obj=o.evaluated_get(deps)
                mesh=obj.to_mesh()
            else:mesh=o.data
            encoded=encode_mesh(o,mesh)
            if o.type=='CURVE' or o.get('ref')=='LEAF':obj.to_mesh_clear()
            if encoded is None:continue
            pp,ii,a,b=encoded
            positions.append(pp)
            indices.append((ii+offset).astype('<u4'))
            low.append(a);high.append(b);offset+=len(pp);n+=len(ii)
        if n==0:continue
        info.append(dict(ref=ref,part=part,group=assembly,motion=motion,first=start,n=n,low=np.min(low,0).round(4).tolist(),high=np.max(high,0).round(4).tolist()))
        start+=n
    index=np.concatenate(indices)
    vertex=np.concatenate(positions)
    assert index.max()<len(vertex) and len(index)%3==0
    assert {q['ref']for q in info}.issuperset(byRef)
    assert len(vertex)==offset
    packet=vertex.tobytes()+index.tobytes()
    angle=[[round(r,8)for r in travel(k/100).values()]for k in range(1501)]
    hdr=dict(nodes=info,n=offset,triangles=start//3,angles=angle,packing='LE short x3 / 140 mm, snorm8 x3, rgb8 x3, uint32 indices',
        packet_sha256=hashlib.sha256(packet).hexdigest(),
        inputs={p.name:hashlib.sha256(p.read_bytes()).hexdigest()for p in (studio/'hardware.blend',root/'extra/design/placements.json',engineering/'movement.npz',engineering/'paths-short.json')})
    compressed=zlib.compress(packet,8)
    (cache/'browser.bin').write_bytes(compressed)
    (cache/'browser.json').write_text(json.dumps(hdr,separators=(',',':')))
    return dict(bytes=len(compressed),vertices=offset,triangles=start//3,groups=len(info),case=info[-1])

