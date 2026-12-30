"""Bake the warped nebula in Blender (mockup 41): the cloud marched by Cycles from every direction round it.

The camera stands at each point of an N x N octahedral grid of directions, looks at the middle through a parallel
(orthographic) lens 2 x HALF units wide, and takes two frames of linear EXR:
  color_<row>_<col>.exr  the cloud's light, premultiplied, with alpha (one minus what shines through)
  depth_<row>_<col>.exr  the light-weighted mean and mean square of the height toward the camera (0..1), times alpha
A parallel lens makes a view one ray direction, so the page can choose views by each pixel's own ray and make the
perspective itself. The cloud is lit already (tools/space/nebula_warp_field.py), so Cycles only marches emission and
absorption: no scattering noise, no denoiser, and neighbouring views agree with each other.

It also renders the check frames (CHECKS): perspective cameras between the baked views, which the warp is measured on.

    /opt/blender/blender -b --factory-startup -P tools/space/nebula_warp_bake.py -- <field.npz> <out dir> [views per side 13] [pixels 314]
"""
import os
import sys

import bpy
import numpy as np
import openvdb
from mathutils import Matrix, Vector

argv = sys.argv[sys.argv.index('--') + 1:]
FIELD, OUT = argv[0], argv[1]
N = int(argv[2]) if len(argv) > 2 else 13
PX = int(argv[3]) if len(argv) > 3 else 314
ONLY = argv[4] if len(argv) > 4 else ''     # "test": one view and one check frame
SPP = 4
HALF = 0.92      # half the width of a view, in cloud radii: the gas ends at 0.91 (the page's HALF)
# Check frames: eye and target in cloud radii, vertical field of view in degrees. None sits on a baked direction.
CHECKS = [((1.55, 0.55, 1.75), (0, 0, 0), 45), ((-2.05, 0.75, 0.95), (0, 0, 0), 45),
          ((0.35, -0.65, -1.60), (0, 0, 0), 50), ((0.95, 0.75, 1.10), (0.05, 0.0, 0.0), 60)]


def oct_dir(col, row, n):
    """The direction of a grid cell, y the pole. The page's shader has the same function (octDir)."""
    u, v = col / (n - 1) * 2 - 1, row / (n - 1) * 2 - 1
    y = 1 - abs(u) - abs(v)
    if y < 0:
        u, v = (1 - abs(v)) * (1 if u >= 0 else -1), (1 - abs(u)) * (1 if v >= 0 else -1)
    return Vector((u, y, v)).normalized()


def basis(v):
    ref = Vector((0, 0, 1)) if abs(v.y) > 0.999 else Vector((0, 1, 0))
    right = ref.cross(v).normalized()
    return right, v.cross(right)


def place(cam, at, right, up, back):
    m = Matrix.Identity(4)
    for i, a in enumerate((right, up, back, at)):
        for k in range(3):
            m[k][i] = a[k]
    cam.matrix_world = m


bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
os.makedirs(OUT, exist_ok=True)

# The cloud as an OpenVDB volume.
f = np.load(FIELD)
rho, lit, ext = f['density'].astype(np.float32), f['light'].astype(np.float32), float(f['extinction'])
n = rho.shape[0]
rho = np.where(rho < 0.0015, 0, rho)
xf = openvdb.createLinearTransform(voxelSize=2 / n)
xf.postTranslate((-1 + 1 / n,) * 3)
dens, col = openvdb.FloatGrid(), openvdb.Vec3SGrid()
dens.copyFromArray(np.ascontiguousarray(rho.transpose(2, 1, 0)))   # openvdb ignores strides: contiguous only
near = rho > 0
for ax in range(3):                          # keep the light one cell past the gas, for the filtering
    near = near | np.roll(near, 1, ax) | np.roll(near, -1, ax)
col.copyFromArray(np.ascontiguousarray((lit * near).transpose(3, 2, 1, 0)))
dens.name, col.name = 'density', 'light'
for g in (dens, col):
    g.transform = xf
dens.gridClass = openvdb.GridClass.FOG_VOLUME
vdb = os.path.join(OUT, 'cloud.vdb')
openvdb.write(vdb, grids=[dens, col])
bpy.ops.object.volume_import(filepath=vdb)
cloud = bpy.context.object
cloud.matrix_world = Matrix.Identity(4)

# Its material: absorption, and emission of either the light or the height toward the camera.
mat = bpy.data.materials.new('gas')
mat.use_nodes = True
mat.cycles.volume_interpolation = 'LINEAR'
nt = mat.node_tree
nt.nodes.clear()


def node(kind, **k):
    x = nt.nodes.new(kind)
    for a, b in k.items():
        setattr(x, a, b)
    return x


gas = node('ShaderNodeAttribute', attribute_name='density')
light = node('ShaderNodeAttribute', attribute_name='light')
sigma = node('ShaderNodeMath', operation='MULTIPLY')
sigma.inputs[1].default_value = ext
nt.links.new(gas.outputs['Fac'], sigma.inputs[0])
ab, em, add, out = node('ShaderNodeVolumeAbsorption'), node('ShaderNodeEmission'), node('ShaderNodeAddShader'), node('ShaderNodeOutputMaterial')
ab.inputs['Color'].default_value = (0, 0, 0, 1)
nt.links.new(sigma.outputs[0], ab.inputs['Density'])
nt.links.new(sigma.outputs[0], em.inputs['Strength'])
nt.links.new(ab.outputs[0], add.inputs[0])
nt.links.new(em.outputs[0], add.inputs[1])
nt.links.new(add.outputs[0], out.inputs['Volume'])
geo, dot, half, sq, vec = node('ShaderNodeNewGeometry'), node('ShaderNodeVectorMath', operation='DOT_PRODUCT'), \
    node('ShaderNodeMath', operation='MULTIPLY_ADD'), node('ShaderNodeMath', operation='POWER'), node('ShaderNodeCombineXYZ')
half.inputs[1].default_value = half.inputs[2].default_value = 0.5
sq.inputs[1].default_value = 2
nt.links.new(geo.outputs['Position'], dot.inputs[0])
nt.links.new(dot.outputs['Value'], half.inputs[0])
nt.links.new(half.outputs[0], sq.inputs[0])
nt.links.new(half.outputs[0], vec.inputs[0])
nt.links.new(sq.outputs[0], vec.inputs[1])
vec.inputs[2].default_value = 1
# The height keeps a trace of the light grid: without it Cycles rebuilt the volume from the density alone and lost gas.
keep = node('ShaderNodeVectorMath', operation='MULTIPLY_ADD')
keep.inputs[1].default_value = (1e-5,) * 3
nt.links.new(light.outputs['Color'], keep.inputs[0])
nt.links.new(vec.outputs[0], keep.inputs[2])
cloud.data.materials.append(mat)

scene.render.engine = 'CYCLES'
c = scene.cycles
c.device, c.samples, c.use_denoising, c.use_adaptive_sampling = 'CPU', SPP, False, False
c.max_bounces = c.volume_bounces = 0
c.transparent_max_bounces = 1024
c.volume_step_rate, c.volume_max_steps = 1.0, 1024
c.pixel_filter_type = 'BOX'
scene.render.film_transparent = True
scene.render.use_persistent_data = True
scene.render.threads_mode = 'AUTO'
scene.view_settings.view_transform = 'Raw'
s = scene.render.image_settings
s.file_format, s.color_mode, s.color_depth, s.exr_codec = 'OPEN_EXR', 'RGBA', '16', 'ZIP'
cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam'))
scene.collection.objects.link(cam)
scene.camera = cam
cam.data.clip_start, cam.data.clip_end = 0.001, 50


def shoot(name, w, h):
    scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage = w, h, 100
    scene.render.filepath = os.path.join(OUT, name + '.exr')
    bpy.ops.render.render(write_still=True)


def emit(socket):
    nt.links.new(socket, em.inputs['Color'])


for kind, socket in (('color', light.outputs['Color']), ('depth', keep.outputs[0])):
    emit(socket)
    cam.data.type, cam.data.ortho_scale = 'ORTHO', 2 * HALF
    size = PX if kind == 'color' else PX // 2          # the height is smooth: half size is enough
    done = {}
    for row in range(N):
        for column in range(N):
            if ONLY and (row, column) != (N // 2 + 2, N // 2 + 2):
                continue
            v = oct_dir(column, row, N)
            key = tuple(round(k, 5) for k in v)
            if key in done:                  # the grid's rim folds onto itself: the same direction twice
                with open(os.path.join(OUT, f'{kind}_{row:02d}_{column:02d}.same'), 'w') as fh:
                    fh.write(done[key])
                continue
            done[key] = f'{kind}_{row:02d}_{column:02d}'
            right, up = basis(v)
            place(cam, v * 3, right, up, v)
            dot.inputs[1].default_value = v
            c.seed = row * N + column
            shoot(done[key], size, size)
emit(light.outputs['Color'])
cam.data.type = 'PERSP'
cam.data.sensor_fit = 'VERTICAL'
c.samples = SPP * 3
for i, (eye, at, fov) in enumerate(CHECKS[:1] if ONLY else CHECKS):
    eye, at = Vector(eye), Vector(at)
    cam.data.angle = np.radians(fov)
    back = (eye - at).normalized()
    right, up = basis(back)
    place(cam, eye, right, up, back)
    c.seed = 1000 + i
    shoot(f'check_{i}', 640, 360)
print('BAKED', N, PX)
