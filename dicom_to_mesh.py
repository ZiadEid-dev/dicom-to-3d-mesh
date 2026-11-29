"""
Turn a folder of CT / CBCT DICOM slices into a 3D bone/tooth mesh (.ply).

Usage (from this folder):
    .venv/bin/python dicom_to_mesh.py                      # asks for the folder
    .venv/bin/python dicom_to_mesh.py "/path/to/dicom"     # folder given directly
    .venv/bin/python dicom_to_mesh.py "/path/to/dicom" 600 # custom bone threshold (HU)

The mesh is saved to your Desktop.
"""
import os
import sys
import time

import numpy as np
import pydicom
from pydicom.misc import is_dicom
from skimage import measure

DEFAULT_THRESHOLD = 400  # bone is typically 400+ HU; raise it if the mesh is noisy


# ----------------------------------
# 1. Find the DICOM folder
# ----------------------------------
def clean_path(raw):
    """Accept paths typed or drag-and-dropped into Terminal (quotes, '\\ ' escapes, ~)."""
    p = raw.strip().strip("'\"")
    p = p.replace("\\ ", " ")
    return os.path.abspath(os.path.expanduser(p))


if len(sys.argv) > 1:
    DATA_DIR = clean_path(sys.argv[1])
else:
    DATA_DIR = clean_path(input("Drag the DICOM folder into this window, then press Enter: "))

bone_threshold = float(sys.argv[2]) if len(sys.argv) > 2 else DEFAULT_THRESHOLD

if not os.path.isdir(DATA_DIR):
    sys.exit(f"Folder not found: {DATA_DIR}")

# ----------------------------------
# 2. Load all DICOM slices (subfolders included, with or without .dcm extension)
# ----------------------------------
print(f"Searching for DICOM files in {DATA_DIR} ...")
slices = []
for root, _, names in os.walk(DATA_DIR):
    for name in names:
        path = os.path.join(root, name)
        if name.startswith(".") or not is_dicom(path):
            continue
        ds = pydicom.dcmread(path)
        if "PixelData" in ds:  # skip DICOMDIR and other non-image files
            slices.append(ds)

if not slices:
    sys.exit("No DICOM image files found! Check the folder.")

# A CBCT export is sometimes one multi-frame file instead of many slices
if len(slices) == 1 and int(getattr(slices[0], "NumberOfFrames", 1)) > 1:
    ds = slices[0]
    volume = ds.pixel_array
    ps = ds.get("PixelSpacing") or ds.SharedFunctionalGroupsSequence[0].PixelMeasuresSequence[0].PixelSpacing
    try:
        z = float(ds.SharedFunctionalGroupsSequence[0].PixelMeasuresSequence[0].SliceThickness)
    except (AttributeError, IndexError):
        z = float(ds.get("SliceThickness", ps[0]))
    ref = ds
else:
    # Sort along the scan axis by physical position (most reliable), else by InstanceNumber
    if all("ImagePositionPatient" in s for s in slices):
        slices.sort(key=lambda s: float(s.ImagePositionPatient[2]))
    else:
        slices.sort(key=lambda s: int(s.get("InstanceNumber", 0)))

    # Keep only slices matching the most common image size (drops scout/localizer images)
    shapes = [s.pixel_array.shape for s in slices]
    main_shape = max(set(shapes), key=shapes.count)
    slices = [s for s, sh in zip(slices, shapes) if sh == main_shape]

    volume = np.stack([s.pixel_array for s in slices])
    ps = slices[0].PixelSpacing
    if len(slices) > 1 and "ImagePositionPatient" in slices[0]:
        z = abs(float(slices[1].ImagePositionPatient[2]) - float(slices[0].ImagePositionPatient[2]))
    else:
        z = 0
    if z == 0:
        z = float(slices[0].get("SliceThickness", ps[0]))
    ref = slices[0]

print(f"Loaded volume of {volume.shape[0]} slices, {volume.shape[1]}x{volume.shape[2]} pixels.")

# ----------------------------------
# 3. Physical spacing & Hounsfield Units
# ----------------------------------
voxel_spacing = (float(z), float(ps[0]), float(ps[1]))
slope = float(ref.get("RescaleSlope", 1))
intercept = float(ref.get("RescaleIntercept", 0))
volume = volume.astype(np.float32) * slope + intercept

lo, hi = float(volume.min()), float(volume.max())
print(f"Voxel spacing (mm): {voxel_spacing}   value range: {lo:.0f} to {hi:.0f}")
if not lo < bone_threshold < hi:
    sys.exit(f"Threshold {bone_threshold} is outside the scan's value range ({lo:.0f} to {hi:.0f}). "
             f"Run again with a threshold in that range, e.g. {(lo + hi) / 2:.0f}.")

# ----------------------------------
# 4. 3D surface extraction (Marching Cubes)
# ----------------------------------
print(f"Building the 3D surface at {bone_threshold} HU (this can take a minute)...")
verts, faces, normals, values = measure.marching_cubes(volume, level=bone_threshold, spacing=voxel_spacing)
print(f"Mesh: {len(verts):,} points, {len(faces):,} triangles.")

# ----------------------------------
# 5. Save PLY to the Mac Desktop
# ----------------------------------
desktop_path = os.path.expanduser("~/Desktop")
filename = os.path.join(desktop_path, f"tooth_ct_mesh_{int(time.time())}.ply")

with open(filename, "w") as f:
    f.write("ply\nformat ascii 1.0\n")
    f.write(f"element vertex {len(verts)}\n")
    f.write("property float x\nproperty float y\nproperty float z\n")
    f.write(f"element face {len(faces)}\n")
    f.write("property list uchar int vertex_indices\n")
    f.write("end_header\n")
    np.savetxt(f, verts, fmt="%.4f")
    np.savetxt(f, np.hstack([np.full((len(faces), 1), 3), faces]), fmt="%d")

print(f"Success! The 3D tooth mesh is on your Desktop: {filename}")
