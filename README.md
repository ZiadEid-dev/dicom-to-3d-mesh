# DICOM to 3D Mesh

Convert a CT or dental CBCT scan (a folder of DICOM slices) into a 3D surface mesh of bone and teeth, saved as a `.ply` file you can open in MeshLab, Blender, Preview, or any 3D / CAD tool.

![3D mesh generated from a head CT scan](docs/preview.png)

<sub>Mesh generated from a public, anonymized head CT ([neurolabusc/dcm_qa_ct](https://github.com/neurolabusc/dcm_qa_ct), BSD-2-Clause).</sub>

## Features

- **Works with real scanner exports** — finds DICOM files with or without the `.dcm` extension, searches subfolders, and skips `DICOMDIR` and scout/localizer images.
- **Correct 3D proportions** — sorts slices by their physical position and measures the true slice spacing instead of trusting `SliceThickness`.
- **Single-file CBCT support** — handles multi-frame DICOM, as exported by many cone-beam CT scanners.
- **Compressed DICOM support** — reads JPEG, JPEG-LS and JPEG 2000 compressed images.
- **Hounsfield Unit conversion** — applies the scanner's rescale slope and intercept, so the threshold means the same thing across machines.
- **Fast** — a 512 × 512 × 140 CT becomes a 1.5-million-triangle mesh in about 3 seconds on an Apple Silicon Mac.

## Requirements

- Python **3.10 – 3.13** (`scikit-image` does not yet publish packages for newer versions)
- macOS, Linux or Windows

## Installation

```bash
git clone https://github.com/ZiadEid-dev/dicom-to-3d-mesh.git
cd dicom-to-3d-mesh
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

## Usage

```bash
# Asks for the scan folder (you can drag the folder into the terminal window)
python dicom_to_mesh.py

# Pass the folder directly
python dicom_to_mesh.py "/path/to/dicom folder"

# Use a custom bone threshold in Hounsfield Units (default: 400)
python dicom_to_mesh.py "/path/to/dicom folder" 800
```

The mesh is saved to your Desktop as `tooth_ct_mesh_<timestamp>.ply`.

### Choosing a threshold

The threshold decides which density counts as "surface". Everything denser than it becomes part of the mesh.

| Threshold (HU) | Typically captures |
|---|---|
| 300 – 400 | All bone, including thin and less dense bone (noisier) |
| 600 – 800 | Cortical bone and teeth, less noise |
| 1200+ | Mostly tooth enamel and dense cortical bone |

If the threshold falls outside the scan's values, the script prints the scan's range and suggests a value. Note that CBCT grey values are not always calibrated Hounsfield Units, so some tuning per scanner is normal.

## How it works

1. **Load** — every DICOM image in the folder is read with [pydicom](https://pydicom.github.io/).
2. **Order** — slices are sorted along the scan axis by `ImagePositionPatient` (or `InstanceNumber` as a fallback) and stacked into a 3D volume.
3. **Calibrate** — pixel values are converted to Hounsfield Units, and voxel spacing is taken from `PixelSpacing` and the measured distance between slices.
4. **Extract** — [Marching Cubes](https://scikit-image.org/docs/stable/api/skimage.measure.html#skimage.measure.marching_cubes) (scikit-image) builds a triangle surface at the threshold.
5. **Export** — vertices (in millimetres) and triangles are written to an ASCII PLY file.

## Privacy

Medical scans contain personal health information. Never commit DICOM files or generated meshes from real patients to a repository. The included `.gitignore` excludes `.dcm` and `.ply` files, but DICOM files without an extension are **not** caught by it, so keep scan folders outside this project.

## Disclaimer

This software is for research and educational purposes only. It is **not** a medical device and must not be used for diagnosis or treatment planning.

## License

[MIT](LICENSE) © 2026 Ziad Eid
