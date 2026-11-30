# UMA runtime

`relax-uma-trajectory/scripts/uma.py` runs relaxation and vibrations directly.
Both default to the oc20 task. POSCAR is an input format, not a VASP backend.

Use an existing Python environment with ASE, PyTorch and compatible FAIRChem:

```bash
mamba run -n fairchem python -c "from fairchem.core import FAIRChemCalculator, pretrained_mlip; import ase"
```

`ENVIRONMENT/fairchem/environment.yml` records the environment specification.
Recreating/updating it is an explicit setup operation; generic bootstrap does
not install CUDA packages or download model weights. Verify the model/checkpoint
and the selected device before calculation. Pass settings to the calculation
entry point; see its `--help` and owner skill for the current contract.

A GPU-capable PyTorch build is needed for CUDA; CPU may be used when appropriate.
`CUDA_VISIBLE_DEVICES` can restrict visible devices. Checkpoint authentication
may require HF_TOKEN or an existing local cache; never write token values into
artifacts. There is no qsub wrapper or required scheduler in this checkout.
