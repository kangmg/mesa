# Optional AdsorbDiff runtime

The adsorption placement owner routes explicit AdsorbDiff requests to the
vendored engine at `SKILL/modeling/place-adsorbates-with-adsorbdiff/assets/AdsorbDiff`.
Geometric placement does not require this runtime.

Use a compatible environment with ASE, NumPy, PyYAML, LMDB, PyTorch and the
engine's PyG dependencies, plus the diffusion checkpoint supplied for the task.
Choose CUDA/wheel versions for the actual machine; bootstrap does not install
this stack or download large datasets/checkpoints automatically.

```bash
python -c "import ase, lmdb, torch, yaml"
```

`CUDA_VISIBLE_DEVICES` can restrict visible GPUs. Missing diffusion weights are
a dependency failure, not permission to relabel geometric placement as diffusion.
The former controller, submission and GemNet relaxation routes are retired.
Use the UMA relaxation and endpoint analysis tools when candidate relaxation is needed.
