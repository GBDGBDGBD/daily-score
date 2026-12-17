"""Offline Blender recipes. Coordinates use Z up. No user code or sockets."""
import bpy as b
import bmesh
from math import pi, sin, cos, tau
from mathutils import Vector
from pathlib import Path
import sys, json, hashlib
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
OUT=Path(sys.argv[sys.argv.index('--')+1]).resolve()
assert OUT.parent==(ROOT/'cloud3d/runs').resolve()
sys.path.insert(0,str(ROOT/'.agents/skills/blender-workbench/scripts'))
import scene_probe

def mat(name,color,rough=.32,metal=.0):
    m=b.data.materials.new(name)
    m.use_nodes=True
    p=m.node_tree.nodes.get('Principled BSDF')
    p.inputs[0].default_value=(*color,1)
    p.inputs['Metallic'].default_value=metal
    p.inputs['Roughness'].default_value=rough
    return m

def finish(name,m,smooth=True):
    o=b.context.object
    o.name=name
    o.data.materials.append(m)
    for f in o.data.polygons:
        f.use_smooth=smooth
    return o

def sphere(pos,size,m,name):
    b.ops.mesh.primitive_uv_sphere_add(segments=32,ring_count=16,location=pos)
    o=finish(name,m)
    o.scale=size
    return o

def ring(pos,r,w,m,rotation=(0,0,0)):
    b.ops.mesh.primitive_torus_add(major_segments=80,minor_segments=12,major_radius=r,minor_radius=w,location=pos,rotation=rotation)
    return finish('Fillet',m)

def lathe(name,profile,m,flute=0,n=96):
    verts=[];faces=[]
    for j,(z,r) in enumerate(profile):
        for i in range(n):
            a=tau*i/n
            rr=r*(1+flute*cos(16*a+z*1.3)*sin(pi*j/(len(profile)-1)))
            verts.append((rr*cos(a),rr*sin(a),z))
            if j:
                k=i+j*n;l=(i+1)%n+j*n
                faces.append((k-n,l-n,l,k))
    faces.extend([list(reversed(range(n))),list(range(len(verts)-n,len(verts)))])
    g=b.data.meshes.new(name);g.from_pydata(verts,[],faces);g.update()
    obj=b.data.objects.new(name,g);b.context.collection.objects.link(obj)
    g.materials.append(m)
    for p in g.polygons:p.use_smooth=len(p.vertices)==4

def build(key):
    teal=mat('Glazed jade',(.017,.245,.19),.21,.16)
    gold=mat('Brushed brass',(.84,.355,.066),.25,.68)
    pink=mat('Porcelain',(.87,.32,.24))
    if key=='gem':
        lathe('Amber', [(-.81,.025),(-.14,1),(-.07,1),(.33,.57)],gold,n=10)
        for f in b.data.objects['Amber'].data.polygons:f.use_smooth=False
    elif key=='vase':
        lathe('Fluted vase',[(-1.25,.55),(-1.20,.59),(-1.1,.57),(-.91,.63),(-.62,.84),(-.3,.9),(.07,.86),(.4,.71),(.67,.45),(.84,.32),(1.12,.31),(1.23,.39),(1.23,.32),(1.12,.24),(.8,.25),(.62,.38),(.38,.64),(.05,.79),(-.3,.83),(-.6,.77),(-.89,.56),(-1.07,.5)],teal,.047,160)
        for z,r in [(-1.21,.57),(.85,.32),(1.22,.378)]:ring((0,0,z),r,.026,gold)
    elif key=='orrery':
        lathe('Plinth',[(-1.74,.91),(-1.62,.94),(-1.53,.76),(-1.43,.72),(-1.37,.33),(-1.05,.13)],teal)
        ring((0,0,-1.6),.92,.04,gold)
        sphere((0,0,0),(.57,)*3,teal,'Planet')
        for j in range(5):
            ring((0,0,(j-2)*.18),(.571**2-((j-2)*.18)**2)**.5,.009,gold)
        for j in range(3):
            r=.83+j*.22
            ring((0,0,0),r,.027,gold,(1.16+j*.34,.3,j*1.05))
        for i in range(24):
            a=tau*i/24
            sphere((1.48*cos(a),0,1.48*sin(a)),(.065 if i%3 else .104,)*3,pink if i%3==0 else gold,'Bead')
        ring((0,0,0),1.48,.023,gold,(pi/2,0,0))
    else:raise ValueError(key)

def point(obj,target):
    obj.rotation_euler=(target-obj.location).to_track_quat('-Z','Y').to_euler()

def run(key):
    b.ops.wm.read_factory_settings(use_empty=True)
    s=b.context.scene
    d=OUT/key;d.mkdir()
    build(key)
    objs=list(s.objects)
    coords=[o.matrix_world@Vector(p) for o in objs for p in o.bound_box]
    b.context.view_layer.update()
    coords=np.array([list(o.matrix_world@Vector(p)) for o in objs for p in o.bound_box])
    center=Vector((coords.max(0)+coords.min(0))/2)
    invalid=0
    for o in objs:
        bm=bmesh.new();bm.from_mesh(o.data)
        invalid+=sum(not e.is_manifold for e in bm.edges)
        bm.free()
    assert not invalid and np.isfinite(coords).all()
    s.world=b.data.worlds.new('Fill');s.world.color=(.24,.23,.24)
    for p,energy,color in [((-3,-4,5),700,(1,.9,.74)),((4,-1,3),420,(.69,.82,1)),((1,4,4),850,(1,.72,.45))]:
        b.ops.object.light_add(type='AREA',location=p)
        light=b.context.object;light.data.energy=energy;light.data.size=3;light.data.color=color;point(light,center)
    b.ops.object.camera_add();cam=b.context.object;s.camera=cam;cam.data.type='ORTHO'
    s.render.engine='CYCLES';s.cycles.device='CPU';s.cycles.samples=8;s.cycles.use_denoising=True
    s.render.resolution_x=s.render.resolution_y=448;s.render.resolution_percentage=100
    s.render.film_transparent=True;s.render.image_settings.color_mode='RGBA'
    def view(v):
        cam.location=center+Vector(v);point(cam,center)
    view((3,-8,3.3))
    cam.data.ortho_scale=max(np.ptp(coords,axis=0))*1.86
    history=[]
    def shot(name):
        s.render.filepath=str(d/(name+'.png'));b.ops.render.render(write_still=True)
        im=b.data.images.load(s.render.filepath,check_existing=False)
        px=np.array(im.pixels[:]).reshape(448,448,4);b.data.images.remove(im)
        y,x=np.where(px[:,:,3]>.5)
        assert len(x)>4000 and px[y,x,:3].std()>.03
        return dict(extent=float(max(np.ptp(x),np.ptp(y))/448),margin=int(min(x.min(),y.min(),447-x.max(),447-y.max())),pixels=len(x))
    for i in range(3):
        stats=shot('pass'+str(i))
        history.append(dict(scale=cam.data.ortho_scale,**stats))
        if .74<=stats['extent']<=.84 and stats['margin']>10:break
        cam.data.ortho_scale*=stats['extent']/.79
    else:raise RuntimeError('Framing failed')
    (d/('pass%d.png'%i)).rename(d/'hero.png')
    view((-6,7,3));cam.data.ortho_scale*=1.14
    rear=shot('rear');assert rear['margin']>3
    view((3,-8,3.3));cam.data.ortho_scale=history[-1]['scale']
    scene_probe.run(dict(out=str(d/'probe'),render=False))
    s.render.filepath='//hero.png'
    b.ops.wm.save_as_mainfile(filepath=str(d/'model.blend'))
    b.ops.export_scene.gltf(filepath=str(d/'model.glb'),export_format='GLB',export_cameras=False,export_lights=False)
    b.ops.wm.obj_export(filepath=str(d/'model.obj'))
    b.ops.wm.stl_export(filepath=str(d/'model.stl'))
    def count():
        return sum(len(o.data.loop_triangles) for o in b.context.scene.objects if o.type=='MESH')
    expected=count();assert expected>0
    report=dict(name=key,blender=b.app.version_string,objects=len(objs),triangles=expected,nonmanifold_edges=invalid,history=history,rear=rear,formats={})
    for ext,loader in [('obj',b.ops.wm.obj_import),('stl',b.ops.wm.stl_import),('glb',b.ops.import_scene.gltf),('blend',None)]:
        f=d/('model.'+ext)
        b.ops.wm.read_factory_settings(use_empty=True)
        if loader:loader(filepath=str(f))
        else:b.ops.wm.open_mainfile(filepath=str(f),use_scripts=False)
        n=count()
        assert n==expected,(key,ext,n,expected)
        report['formats'][ext]=dict(bytes=f.stat().st_size,triangles=n,sha256=hashlib.sha256(f.read_bytes()).hexdigest())
    (d/'check.json').write_text(json.dumps(report,indent=2))
    print('PASSED',key,expected,flush=True)

for key in ('gem','vase','orrery'):run(key)
