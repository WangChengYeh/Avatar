"""MakeHuman template (run_all.py --template makehuman): the MakeHuman body (clean quad topology, Mixamo rig with fingers, MakeHuman skin weights; CC0 assets).
    python mh33.py WORK_DIR BLENDER [PHOTO_DIR]
The model is already posed (model33.py, from cams33.py: mh_prep.npz / .blend): mh_fit.py -> headfuse.py (with PHOTO_DIR) ->
mh_build.py (Blender). Needs the MPFB extension installed in Blender."""
import os, subprocess, sys
D, BLENDER = sys.argv[1], sys.argv[2]
HERE = os.path.dirname(os.path.abspath(__file__))
bl = [BLENDER, '-b', '--python-exit-code', '1', '--python']
subprocess.run([sys.executable, os.path.join(HERE, 'mh_fit.py'), D], check=True)
if len(sys.argv) > 3:          # the photos: the model's own head and hair fitted to this face (headfuse.py)
    subprocess.run([sys.executable, os.path.join(HERE, 'headfuse.py'), D, sys.argv[3]], check=True)
subprocess.run(bl + [os.path.join(HERE, 'mh_build.py'), '--', D], check=True)
# the fitted model for the pre-bake check of the face (check_turnaround.report_face_reconstruction)
import trimesh
for name in ('body33s.ply', 'body33s_noface.ply'):
    trimesh.load(os.path.join(D, 'body_mh.ply'), process=False).export(os.path.join(D, name))
