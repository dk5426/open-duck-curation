"""Animation only (kinematic replay of the references, no physics, CPU): possible | too fast | too big | both, one GIF per motion type; plus one GIF with the six other families (D)."""
import os
import json, os, sys
import mujoco, numpy as np
from etils import epath
from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0, os.getcwd())
from playground.open_duck_mini_v2 import base
LIB=(os.environ["OPENDUCK_ROOT"]+"/open-duck-curation/data/clips_x1b2/"); out=sys.argv[1]; os.makedirs(out,exist_ok=True)
z=np.load(LIB+"library.npz"); Q,BP,BQ=z["q"],z["base_pos"],z["base_quat"]; man={c["id"]:c for c in json.load(open(LIB+"manifest.json"))["clips"]}
m=mujoco.MjModel.from_xml_string(epath.Path("playground/open_duck_mini_v2/xmls/scene_flat_terrain_backlash.xml").read_text(),assets=base.get_assets()); d=mujoco.MjData(m); home=m.keyframe("home").qpos
qadr=np.array([m.jnt_qposadr[m.actuator_trnid[i,0]] for i in range(m.nu)]); W,H=300,260; r=mujoco.Renderer(m,H,W); cam=mujoco.MjvCamera(); cam.type=mujoco.mjtCamera.mjCAMERA_FREE; cam.distance,cam.elevation,cam.azimuth=.95,-18.,135.
F=ImageFont.truetype("DejaVuSans-Bold.ttf",12); S=ImageFont.truetype("DejaVuSans.ttf",11)
peak=lambda c: float(np.abs(np.diff(Q[c["index"],:c["length"]],axis=0)).max()*50)
def lines(c,title,col):
    if c["generator"] in ("versions","different"): return [(title,col,F),(f"U {c['u']:.2f} rad (range {c['u_range']:.2f}, speed {c['u_speed']:.2f})",(70,70,70),S),(f"asks for up to {peak(c):.1f} rad/s (limit 5.24)",(70,70,70),S)]
    return [(title,col,F),(c["id"].split("__",1)[-1][:40],(70,70,70),S),(f"asks for up to {peak(c):.1f} rad/s (limit 5.24)",(70,70,70),S)]
def gif(name,tiles,cols):
    n=len(tiles); rows=(n+cols-1)//cols; T=max(c["length"] for c,_,_ in tiles); fr=[]
    for k in range(0,T,2):
        sh=Image.new("RGB",(cols*W,rows*(H+58)),(255,255,255)); dr=ImageDraw.Draw(sh)
        for i,(c,title,col) in enumerate(tiles):
            kk=min(k,c["length"]-1); j=c["index"]; d.qpos[:]=home; d.qpos[:3]=BP[j,kk]; d.qpos[3:7]=BQ[j,kk]; d.qpos[qadr]=Q[j,kk]; mujoco.mj_kinematics(m,d); cam.lookat[:]=[d.qpos[0],d.qpos[1],.17]; r.update_scene(d,cam)
            x,y=(i%cols)*W,(i//cols)*(H+58); sh.paste(Image.fromarray(r.render()),(x,y+58))
            for q,(t,cc,ff) in enumerate(lines(c,title,col)): dr.text((x+6,y+3+q*18),t,fill=cc,font=ff)
        fr.append(sh.quantize(colors=160))
    assert all(c["u"]>0.10 for c,t,_ in tiles if t!="POSSIBLE") and all(c["u"]<=0.10 for c,t,_ in tiles if t=="POSSIBLE"); fr[0].save(f"{out}/{name}.gif",save_all=True,append_images=fr[1:],duration=40,loop=0,optimize=True); print(name,[(c["id"],c["u"]) for c,_,_ in tiles],flush=True)
V=[c for c in man.values() if c["generator"]=="versions"]; D=[c for c in man.values() if c["generator"]=="different"]
G,R_=(20,90,20),(170,20,20); lab={"fast":"IMPOSSIBLE: too fast","big":"IMPOSSIBLE: too big","both":"IMPOSSIBLE: too fast and too big"}
for t in sorted({c["category"] for c in V}):
    pool=[c for c in V if c["category"]==t and c["u"]>0.10]      # measured U, not the nominal level
    opt=lambda src,k: max([c for c in pool if c["derived_from"]==src and c["kind"]==k],key=lambda c:c["u"],default=None)
    src=max(sorted({c["derived_from"] for c in pool}),key=lambda q:(sum(opt(q,k) is not None for k in lab),sum(min(opt(q,k)["u"],.3) for k in lab if opt(q,k))))
    got={k:opt(src,k) for k in lab if opt(src,k)}
    gif(f"V_{t}",[(man[src],"POSSIBLE",G)]+[(got[k],f"{lab[k]}",R_) for k in ("fast","big","both") if k in got],4)
tiles=[]
for t in sorted({c["category"] for c in D}): tiles.append((max([c for c in D if c["category"]==t],key=lambda c:(c["kind"]=="both",c["level"])),f"IMPOSSIBLE: {t}",R_))
gif("D_other_motions",tiles,3)
