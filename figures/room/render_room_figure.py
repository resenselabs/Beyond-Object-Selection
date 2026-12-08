"""An authored room illustration with a replay of retained E02 experiment logs.

The room is visual context only. No geometry enters the symbolic simulator.
Reproduce offline after installing requirements: python render_room_figure.py
"""
from pathlib import Path
import os, json
HERE = Path(__file__).resolve().parent
os.environ.setdefault('MPLCONFIGDIR', str(HERE/'.matplotlib_cache'))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon
import matplotlib.colors as colors
import numpy as np
from trace_data import verified_inputs

INK='#293334'; MUTED='#586264'; TEAL='#286E70'; TERRA='#B56245'
SCENE=json.loads((HERE/'scene_geometry.json').read_text())
assert SCENE['visual_only'] and not SCENE['coordinates_used_by_simulator']
assert not SCENE['coordinates_are_measured']
FACES=[]
VISUAL_LAYER=0
CURRENT_GROUP='room'

def group(name):
    global CURRENT_GROUP
    CURRENT_GROUP=name

def project(vertices):
    p=np.asarray(vertices,float)
    return np.c_[.866*(p[:,0]-p[:,1]), .23*(p[:,0]+p[:,1])+.94*p[:,2]]

def shade(color,factor):
    return np.clip(np.array(colors.to_rgb(color))*factor,0,1)

def face(vertices,color,edge=None,lw=.5,layer=None):
    p=np.asarray(vertices,float)
    # Orthographic camera is at negative x, negative y, positive z.
    depth=np.mean(p[:,0]+p[:,1]-.49*p[:,2])
    FACES.append((VISUAL_LAYER if layer is None else layer,-depth,p,color,edge,lw,CURRENT_GROUP))

def cuboid(x,y,z,w,d,h,color,edge=None,layer=None):
    # Only the three camera-facing faces are needed for opaque boxes.
    face([(x,y,z),(x+w,y,z),(x+w,y,z+h),(x,y,z+h)],shade(color,.82),edge,layer=layer)
    face([(x,y,z),(x,y+d,z),(x,y+d,z+h),(x,y,z+h)],shade(color,.92),edge,layer=layer)
    face([(x,y,z+h),(x+w,y,z+h),(x+w,y+d,z+h),(x,y+d,z+h)],shade(color,1.05),edge,layer=layer)

def cylinder(x,y,z,rx,ry,h,color,n=36,layer=None):
    a=np.linspace(0,2*np.pi,n,endpoint=False)
    lower=[(x+rx*np.cos(t),y+ry*np.sin(t),z) for t in a]
    upper=[(a,b,z+h) for a,b,_ in lower]
    for k in range(n):
        j=(k+1)%n
        face([lower[k],lower[j],upper[j],upper[k]],shade(color,.82+.12*np.cos(a[k])),layer=layer)
    face(upper,shade(color,1.05),layer=layer)

def flatellipse(x,y,z,rx,ry,color,n=48,layer=None):
    a=np.linspace(0,2*np.pi,n,endpoint=False)
    face([(x+rx*np.cos(t),y+ry*np.sin(t),z) for t in a],color,layer=layer)

def tabletop(p,color):
    x,y,z=p['origin']; w,d,h=p['size']
    for a,b in [(x+.09,y+.09),(x+w-.17,y+.09),(x+.09,y+d-.17),(x+w-.17,y+d-.17)]:
        cuboid(a,b,.025,.08,.08,h-.07,'#63584D')
    cuboid(x,y,h-.07,w,d,.07,color)

def panel_on_y(x,y,z,w,h,color):
    face([(x+.75,y,z),(x+.75+w,y,z),(x+.75+w,y,z+h),(x+.75,y,z+h)],color,layer=-1)

def model_room():
    global VISUAL_LAYER
    VISUAL_LAYER=0
    W,D,H=[SCENE['room'][k] for k in ['width','depth','wall_height']]
    group('floor')
    # Warm plaster walls and floorboards. All coordinates are illustrative.
    cuboid(-.08,-.08,-.12,W+.16,D+.16,.12,'#C3B6A4',layer=-4)
    for j,y in enumerate(np.arange(0,D,.22)):
        c=['#DFD2BD','#DACBB4','#E4D7C3','#D5C5AC'][j%4]
        face([(0,y,.005),(W,y,.005),(W,min(y+.217,D),.005),(0,min(y+.217,D),.005)],c,layer=-3)
        for x in np.arange(.5+(j%3)*.47,W,1.48):
            face([(x,y,.006),(x+.012,y,.006),(x+.012,min(y+.217,D),.006),(x,min(y+.217,D),.006)],'#C4B59F',layer=-3)
    group('walls')
    face([(0,D,0),(W,D,0),(W,D,H),(0,D,H)],'#ECE9E1',layer=-2)
    face([(W,0,0),(W,D,0),(W,D,H),(W,0,H)],'#DDDCD5',layer=-2)
    cuboid(0,D-.025,0,W,.025,.10,'#FAF9F4',layer=-2)
    cuboid(W-.025,0,0,.025,D,.10,'#F3F2EC',layer=-2)
    # Recessed window, frame and sill on the far wall; no sensing equipment.
    group('window')
    panel_on_y(3.65,D-.012,1.75,2.05,1.02,'#B5B4AD')
    panel_on_y(3.75,D-.023,1.84,1.85,.83,'#C7D9DB')
    panel_on_y(3.82,D-.025,1.90,.82,.70,'#DCE6E3')
    panel_on_y(4.71,D-.025,1.90,.82,.70,'#CEDFD9')
    panel_on_y(4.63,D-.030,1.83,.065,.86,'#F9FAF5')
    cuboid(4.34,D-.24,1.70,2.17,.25,.07,'#F7F5ED',layer=-1)
    # Floor rug and soft, static furniture shadows.
    group('rug_and_static_shadows')
    face([(1.65,.80,.02),(5.15,.80,.02),(5.15,3.65,.02),(1.65,3.65,.02)],'#C7C3B8',layer=-1)
    face([(1.72,.87,.025),(5.08,.87,.025),(5.08,3.58,.025),(1.72,3.58,.025)],'#D5D1C5',layer=-1)
    for i in range(9):
        y=.93+i*.31
        face([(1.78,y,.027),(5.02,y,.027),(5.02,y+.012,.027),(1.78,y+.012,.027)],'#C3BEB1',layer=-1)
    flatellipse(2.7,4.15,.03,1.8,.67,'#BEB09A',layer=-1)
    flatellipse(3.5,2.3,.035,1.23,.79,'#B5B1A5',layer=-1)
    # Clearly modeled two-seat sofa with separate arms, seat and back cushions.
    group('sofa')
    s=SCENE['sofa']; x,y,z=s['origin']; w,d,h=s['size']
    for a,b in [(x+.14,y+.12),(x+w-.22,y+.12),(x+.14,y+d-.20),(x+w-.22,y+d-.20)]:
        cuboid(a,b,.04,.08,.08,.19,'#655D53')
    cuboid(x,y,z,w,d,.36,'#ADA99B')
    cuboid(x,y+d-.25,z+.26,w,.25,.83,'#B4B0A1')
    for a in [x,x+w-.22]: cuboid(a,y,z+.16,.22,d,.62,'#BCB8AA')
    for a in [x+.24,x+1.46]:
        cuboid(a,y+.05,z+.36,1.18,.77,.16,'#D4D0C2')
        cuboid(a,y+.81,z+.53,1.18,.15,.49,'#CCC7B8')
    # Accent pillow laid against the far sofa cushion.
    cuboid(x+.43,y+.70,z+.57,.46,.18,.41,'#A7B4AA')
    group('side_table'); tabletop(SCENE['side_table'],'#B99A76')
    group('coffee_table'); tabletop(SCENE['coffee_table'],'#B39877')
    # Low cabinet with visible doors and feet, along the right wall.
    group('cabinet')
    p=SCENE['cabinet']; x,y,z=p['origin']; w,d,h=p['size']
    cuboid(x+.05,y+.08,.04,w-.10,d-.16,.12,'#797263')
    cuboid(x,y,.16,w,d,h-.16,'#C4B39A')
    cuboid(x-.015,y-.015,h,w+.03,d+.03,.055,'#DBC9AD')
    for yy in [y+.04,y+.88,y+1.72]:
        face([(x-.006,yy,.22),(x-.006,yy+.77,.22),(x-.006,yy+.77,.95),(x-.006,yy,.95)],'#CDBDA4')
        cuboid(x-.035,yy+.57,.66,.035,.12,.025,'#736B5C')
    # Objects are overlaid after their support surfaces to avoid coarse-polygon
    # painter-order artifacts. The geometry and locations remain unchanged.
    VISUAL_LAYER=1
    # Tablet: dark bezel, an inclined screen and a small support stand.
    group('tablet_o2')
    tx,ty,tz=SCENE['inventory_positions']['o2']
    cuboid(tx-.21,ty-.17,tz-.075,.42,.32,.035,'#5D6663')
    screen=[(tx-.23,ty-.16,tz),(tx+.23,ty-.16,tz),(tx+.23,ty+.05,tz+.42),(tx-.23,ty+.05,tz+.42)]
    face(screen,'#303E3E',edge='#243434',lw=.8)
    face([(tx-.19,ty-.142,tz+.038),(tx+.19,ty-.142,tz+.038),(tx+.19,ty+.03,tz+.38),(tx-.19,ty+.03,tz+.38)],TEAL,layer=2)
    # Four pale screen tiles signify a video-call interface, not observed people.
    for a in [tx-.165,tx+.025]:
        for level in [.07,.235]:
            yy=ty-.16+level*.5
            face([(a,yy,tz+level),(a+.14,yy,tz+level),(a+.14,yy+.057,tz+level+.114),(a,yy+.057,tz+level+.114)],'#AFCAC3',layer=3)
    # Closed photo album, its page block and coloured cloth cover.
    group('photo_album_o4')
    ax,ay,az=SCENE['inventory_positions']['o4']
    cuboid(ax-.34,ay-.26,az-.045,.68,.52,.055,TERRA)
    cuboid(ax-.31,ay-.23,az+.010,.62,.46,.035,'#EEE7D9')
    cuboid(ax-.34,ay-.26,az+.045,.68,.52,.018,TERRA)
    cuboid(ax-.10,ay-.08,az+.064,.20,.16,.003,'#C98A6D')
    # Hand mirror (reflective circular face plus handle).
    group('hand_mirror_o6')
    mx,my,mz=SCENE['inventory_positions']['o6']
    cuboid(mx-.035,my-.30,mz,.07,.27,.026,'#B9A383')
    cylinder(mx,my,mz,.15,.15,.025,'#B9A383')
    flatellipse(mx,my,mz+.028,.125,.125,'#C9DCDD',layer=2)
    # Glasses: two lens rims, bridge and temples drawn from thin 3D strips.
    group('reading_glasses_o3')
    gx,gy,gz=SCENE['inventory_positions']['o3']
    for a in [gx-.11,gx+.11]:
        cylinder(a,gy,gz,.092,.075,.010,'#6B6356',n=24)
        flatellipse(a,gy,gz+.012,.072,.056,'#C8CEC7',n=24,layer=2)
    cuboid(gx-.025,gy-.01,gz,.05,.02,.013,'#6B6356')
    for a in [gx-.19,gx+.18]: cuboid(a,gy,gz,.012,.21,.015,'#6B6356')
    # Phone on the cabinet and framed family photograph beside it.
    group('phone_o5')
    px,py,pz=SCENE['inventory_positions']['o5']
    cuboid(px-.10,py-.20,pz,.20,.40,.028,'#434C4B')
    cuboid(px-.079,py-.165,pz+.029,.158,.32,.003,'#8CA6A3')
    group('picture_frame_o1')
    fx,fy,fz=SCENE['inventory_positions']['o1']
    cuboid(fx-.07,fy-.24,fz,.09,.48,.49,'#836D54')
    face([(fx-.076,fy-.19,fz+.05),(fx-.076,fy+.19,fz+.05),(fx-.076,fy+.19,fz+.44),(fx-.076,fy-.19,fz+.44)],'#E2DDD0')
    face([(fx-.079,fy-.15,fz+.09),(fx-.079,fy+.15,fz+.09),(fx-.079,fy+.15,fz+.40),(fx-.079,fy-.15,fz+.40)],'#A6B2A7')
    # Decorative floor lamp, solely part of the illustration.
    group('floor_lamp')
    VISUAL_LAYER=0
    cylinder(4.80,4.65,.02,.21,.21,.045,'#8A877E')
    cylinder(4.80,4.65,.065,.025,.025,1.49,'#777B72',n=16)
    cylinder(4.80,4.65,1.46,.26,.26,.35,'#E3D8BD')

def ellipsoid(center,radii,color,n=24,m=12):
    c=np.array(center); r=np.array(radii)
    def point(a,b):return c+r*np.array([np.sin(b)*np.cos(a),np.sin(b)*np.sin(a),np.cos(b)])
    aa=np.linspace(0,2*np.pi,n+1);bb=np.linspace(0,np.pi,m+1)
    for i in range(n):
        for j in range(m):
            factor=.80+.16*(.5+.5*np.cos(aa[i]))+.06*np.cos(bb[j])
            face([point(aa[i],bb[j]),point(aa[i+1],bb[j]),point(aa[i+1],bb[j+1]),point(aa[i],bb[j+1])],shade(color,factor),lw=.15)

def tube(a,b,r,color,n=16):
    a=np.array(a);b=np.array(b);v=b-a;v=v/np.linalg.norm(v)
    u=np.cross(v,[1,0,0])
    if np.linalg.norm(u)<.01:u=np.cross(v,[0,1,0])
    u=u/np.linalg.norm(u);w=np.cross(v,u)
    aa=np.linspace(0,2*np.pi,n+1)
    for k in range(n):
        s=r*(u*np.cos(aa[k])+w*np.sin(aa[k]));t=r*(u*np.cos(aa[k+1])+w*np.sin(aa[k+1]))
        face([a+s,a+t,b+t,b+s],shade(color,.82+.15*np.cos(aa[k])),lw=.2)

def model_seated_figure():
    global VISUAL_LAYER
    VISUAL_LAYER=1;group('illustrative_seated_person')
    # This neutral mannequin is visual context, not a participant or body scan.
    c=SCENE['seated_figure']['hip_position'];x,y,z=c
    cloth='#87928D'; trousers='#686E6A'
    ellipsoid((x,y,z),(.25,.21,.15),trousers)
    ellipsoid((x,y+.06,z+.33),(.23,.16,.33),cloth)
    tube((x,y+.07,z+.59),(x,y+.07,z+.69),.075,'#C4C0B1')
    ellipsoid((x,y+.07,z+.80),(.145,.14,.19),'#C4C0B1')
    for dx in [-.15,.15]:
        tube((x+dx,y,z),(x+dx,y-.47,z-.04),.105,trousers)
        tube((x+dx,y-.47,z-.04),(x+dx,y-.55,.22),.075,trousers)
        cuboid(x+dx-.075,y-.72,.12,.15,.28,.10,'#515651')
    for dx in [-.24,.24]:
        tube((x+dx,y+.07,z+.49),(x+dx*1.13,y-.18,z+.20),.064,cloth)
        tube((x+dx*1.13,y-.18,z+.20),(x+dx*1.12,y-.40,z+.18),.055,cloth)
        ellipsoid((x+dx*1.12,y-.43,z+.18),(.064,.085,.045),'#C4C0B1',n=16,m=8)

def export_mesh():
    materials={};rows=['# Code-authored illustrative cutaway, arbitrary drawing units.','# No measured geometry and no simulator geometry.','mtllib room_scene.mtl']
    cursor=1;previous=None
    for layer,depth,p,c,edge,lw,g in FACES:
        rgb=tuple(round(v,5) for v in colors.to_rgb(c))
        if rgb not in materials:materials[rgb]=f'material_{len(materials):03d}'
        if g!=previous:rows.append('g '+g);previous=g
        rows.append('usemtl '+materials[rgb])
        rows.extend('v '+' '.join(f'{v:.6f}' for v in q) for q in p)
        rows.append('f '+' '.join(str(cursor+i) for i in range(len(p))))
        cursor+=len(p)
    (HERE/'room_scene.obj').write_text('\n'.join(rows)+'\n')
    m=[]
    for rgb,name in materials.items():
        m.extend(['newmtl '+name,'Kd '+' '.join(map(str,rgb)),'Ka 0.2 0.2 0.2','d 1.0','illum 1',''])
    (HERE/'room_scene.mtl').write_text('\n'.join(m))


def t(ax,x,y,s,size=16.5,color=INK,weight='normal',ha='left'):
    return ax.text(x,y,s,fontsize=size,color=color,fontweight=weight,ha=ha,va='center')



def scene_note(ax, title, lines, anchor, point=None, color=INK, leader_offset=(-.12,-.30)):
    x,y=anchor
    t(ax,x,y,title,size=17,color=color,weight='bold')
    for j,line in enumerate(lines):
        t(ax,x,y-.29*(j+1),line,size=16.5,color=INK)
    if point is not None:
        pp=project([point])[0]
        # Leaders connect explanatory labels to objects; no arrowheads or paths.
        elbow=(x+leader_offset[0],y+leader_offset[1])
        ax.plot([pp[0],elbow[0]],[pp[1],elbow[1]],color=color,lw=.85)
        ax.plot(pp[0],pp[1],'o',ms=2.8,color=color)


def main():
    case,runs,count=verified_inputs()
    plt.rcParams.update({'font.family':'DejaVu Sans','svg.fonttype':'none','pdf.fonttype':42})
    fig=plt.figure(figsize=(12.8,7.4),facecolor='white')
    room=fig.add_axes([.005,.055,.99,.935])
    room.set(xlim=(-4.95,6.65),ylim=(-.46,5.85),aspect='equal');room.axis('off')
    model_room();model_seated_figure();export_mesh()
    for layer,depth,vertices,c,edge,lw,g in sorted(FACES,key=lambda p:(p[0],p[1])):
        room.add_patch(Polygon(project(vertices),closed=True,facecolor=c,edgecolor=edge or c,lw=lw,joinstyle='round'))
    pos=SCENE['inventory_positions']
    scene_note(room,'Older-adult request',
        ['“My little window, please.', 'I want to see their faces.”'],
        (-3.85,4.15),point=(2.8,4.08,1.52),leader_offset=(2.80,-.84))
    scene_note(room,'Incorrect record only',
        ['Confirm photo album → NO','Authorization remains unset'],
        (1.35,4.66),point=(pos['o4'][0],pos['o4'][1],pos['o4'][2]+.07),color=TERRA)
    scene_note(room,'Tablet: YES',
        ['Both runs','Authorized','Video calls'],
        (-4.35,2.35),point=(pos['o2'][0],pos['o2'][1],pos['o2'][2]+.22),color=TEAL,leader_offset=(1.28,-.65))
    scene_note(room,'Helper accepted',
        ['Scripted delivery','Both completed'],
        (3.8,3.65),color=INK)
    dq=runs[1]['result']['adult_questions']-runs[0]['result']['adult_questions']
    da=runs[1]['result']['model_actions']-runs[0]['result']['model_actions']
    scene_note(room,'Incorrect record',
        [f'+{dq} question, +{da} action'],
        (-.65,.92),color=MUTED)
    # A small provenance note belongs to the whole illustration, not a workflow panel.
    fig.text(.025,.032,'Illustrative room layout; interaction events replayed from E02 logs.',fontsize=16.5,color=MUTED,va='center')
    fig.savefig(HERE/'simulation_room_e02.svg',metadata={'Title':'Illustrative room with recorded E02 interaction events','Description':'Authored illustrative geometry and mannequin; retained experiment logs; no new experiment.'})
    fig.savefig(HERE/'simulation_room_e02.png',dpi=260)
    plt.close(fig)
    report={'case':'E02','episodes':[r['name'] for r in runs],'source_files_verified':count,
        'question_counts':[r['result']['adult_questions'] for r in runs],
        'action_counts':[r['result']['model_actions'] for r in runs],
        'terminal_outcomes':[r['result']['terminal'] for r in runs],
        'invalid_proposals':[r['result']['invalid_proposals'] for r in runs],
        'room_geometry_visual_only':True,'room_geometry_used_in_experiment':False,
        'coordinates_measured':False,'scripted_responses':True,'new_experiments_run':False,
        'sequence_is_elapsed_time':False,'physical_trajectory_depicted':False,
        'seated_figure_is_study_participant':False,'mesh_face_count':len(FACES)}
    (HERE/'validation.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2))

if __name__=='__main__':main()
