"""Side-by-side kinematic replays (no physics) for the report: panels of (library, clip id, mode), one MP4.

mode "clip"  = the clip as stored (base pose + joints), its keypoint targets as blue spheres and its foot-contact
               labels as discs under the feet (green = labelled in contact, grey = labelled in the air)
mode "alias" = what an aliased copy's labels ask for (clips_v10a): the clean joints with the copy's recorded hip
               turn applied, so the body matches the copy's keypoints (red spheres), with its (swapped) contact labels
--targets-of P F also draws panel F's targets on panel P, so one robot carries both sets.
Each panel prints its title and the live knee angle.

  cd Open_Duck_Playground && MUJOCO_GL=egl .venv/bin/python ../open-duck-curation/curation/clips/render_compare.py \
      --out walk.mp4 --panel ../open-duck-curation/data/clips_v9x walk_fwd__dx0.04_dy0_dth0__normal clip "old (v9x)" \
      --panel ../open-duck-curation/data/clips_v10x walk_fwd__dx0.04_dy0_dth0__normal clip "new (v10x)"
"""

import argparse
import json
import os
import sys

import mediapy
import mujoco
import numpy as np
from etils import epath
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, os.getcwd())
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from playground.open_duck_mini_v2 import base  # noqa: E402

SCENE = "playground/open_duck_mini_v2/xmls/scene_flat_terrain_backlash.xml"
KNEES = (3, 12)


def quat_mat(q):
    w, x, y, z = q
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)],
                     [2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)],
                     [2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)]])


def add_sphere(scn, pos, size, rgba):
    if scn.ngeom >= scn.maxgeom:
        return
    g = scn.geoms[scn.ngeom]
    mujoco.mjv_initGeom(g, mujoco.mjtGeom.mjGEOM_SPHERE, np.array([size, 0, 0]), np.asarray(pos, float),
                        np.eye(3).flatten(), np.asarray(rgba, np.float32))
    scn.ngeom += 1


def add_disc(scn, pos, rgba):
    if scn.ngeom >= scn.maxgeom:
        return
    g = scn.geoms[scn.ngeom]
    mujoco.mjv_initGeom(g, mujoco.mjtGeom.mjGEOM_CYLINDER, np.array([0.025, 0.0015, 0]), np.asarray(pos, float),
                        np.eye(3).flatten(), np.asarray(rgba, np.float32))
    scn.ngeom += 1


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--panel", nargs=4, action="append", required=True, metavar=("LIB", "ID", "MODE", "TITLE"))
    p.add_argument("--out", required=True)
    p.add_argument("--tile", type=int, nargs=2, default=(480, 400))
    p.add_argument("--cam-azim", type=float, default=90.0)
    p.add_argument("--cam-dist", type=float, default=0.7)
    p.add_argument("--slow", type=int, default=2, help="slow-motion factor (each frame shown this many times)")
    p.add_argument("--alpha", type=float, default=1.0, help="robot opacity (below 1 shows the keypoint spheres)")
    p.add_argument("--frames", type=int, default=0, help="render only this many frames (0 = all)")
    p.add_argument("--targets-of", type=int, nargs=2, action="append", default=[], metavar=("PANEL", "FROM"),
                   help="also draw panel FROM's keypoint targets (in red) on panel PANEL (0-based)")
    a = p.parse_args()
    import make_library as ml
    import make_v9 as mv
    m = mujoco.MjModel.from_xml_string(epath.Path(SCENE).read_text(), assets=base.get_assets())
    d = mujoco.MjData(m)
    qadr = np.array([m.jnt_qposadr[m.actuator_trnid[i, 0]] for i in range(m.nu)])
    feet = [m.site("left_foot").id, m.site("right_foot").id]
    if a.alpha < 1:
        m.geom_rgba[:, 3] = np.where(m.geom_bodyid > 0, a.alpha, m.geom_rgba[:, 3])
    extra = {pp: f for pp, f in a.targets_of}
    W, H = a.tile
    r = mujoco.Renderer(m, H, W)
    cam = mujoco.MjvCamera()
    cam.type = mujoco.mjtCamera.mjCAMERA_FREE
    cam.distance, cam.elevation, cam.azimuth = a.cam_dist, -10.0, a.cam_azim
    font, small = ImageFont.truetype("DejaVuSans-Bold.ttf", 17), ImageFont.truetype("DejaVuSans.ttf", 14)
    panels = []
    for lib_dir, cid, mode, title in a.panel:
        lib = np.load(os.path.join(lib_dir, "library.npz"))
        c = {x["id"]: x for x in json.load(open(os.path.join(lib_dir, "manifest.json")))["clips"]}[cid]
        i, n = c["index"], c["length"]
        q = lib["q"][i, :n].astype(np.float64)
        if mode == "alias":
            e = c["alias_error"]
            q = q.copy()
            for j, s in zip(mv.HIP_PITCH, e["hip_pitch_sign"]):
                q[:, ml.names_index(j)] += s * e["hip_pitch_turn_rad"]
        panels.append(dict(title=title, q=q, pos=lib["base_pos"][i, :n], quat=lib["base_quat"][i, :n],
                           kp=lib["keypts"][i, :n], con=lib["contacts"][i, :n], n=n,
                           rgba=(1.0, 0.15, 0.15, 1.0) if mode == "alias" else (0.15, 0.45, 1.0, 1.0),
                           sub=("labels of the aliased copy" if mode == "alias" else c["split"])))
    T = min(x["n"] for x in panels)
    T = min(T, a.frames) if a.frames else T
    video = []
    for k in range(T):
        sheet = Image.new("RGB", (W * len(panels), H), (0, 0, 0))
        for n_, P in enumerate(panels):
            d.qpos[:] = m.keyframe("home").qpos
            d.qpos[0:3], d.qpos[3:7], d.qpos[qadr] = P["pos"][k], P["quat"][k], P["q"][k]
            mujoco.mj_kinematics(m, d)
            cam.lookat[:] = [d.qpos[0], d.qpos[1], 0.12]
            r.update_scene(d, cam)
            R = quat_mat(P["quat"][k])
            for kp in P["kp"][k]:  # keypoint targets (body frame -> world): clean clips blue, aliased copies red
                add_sphere(r.scene, P["pos"][k] + R @ kp, 0.011, P["rgba"])
            if n_ in extra:  # another panel's targets, in its colour
                for kp in panels[extra[n_]]["kp"][k]:
                    add_sphere(r.scene, P["pos"][k] + R @ kp, 0.011, panels[extra[n_]]["rgba"])
            for f in range(2):
                x = d.site_xpos[feet[f]]
                add_disc(r.scene, [x[0], x[1], 0.001],
                         (0.2, 0.85, 0.3, 0.9) if P["con"][k, f] > 0.5 else (0.55, 0.55, 0.55, 0.6))
            img = Image.fromarray(r.render())
            dr = ImageDraw.Draw(img)
            dr.rectangle([0, 0, W, 50], fill=(0, 0, 0))
            dr.text((8, 4), P["title"], fill=(255, 255, 255), font=font)
            kn = np.degrees([P["q"][k, j] for j in KNEES])
            hp = np.degrees([P["q"][k, 2], -P["q"][k, 11]])
            dr.text((8, 27), f"{P['sub']}  |  knees {kn[0]:.0f}°/{kn[1]:.0f}°  hips {hp[0]:.0f}°/{hp[1]:.0f}°  |  t {k / 50:.2f} s",
                    fill=(200, 200, 200), font=small)
            sheet.paste(img, (n_ * W, 0))
        for _ in range(a.slow):
            video.append(np.asarray(sheet))
    mediapy.write_video(a.out, video, fps=50)
    print("wrote", a.out, T, "frames")


if __name__ == "__main__":
    main()
