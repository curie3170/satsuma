# Satsuma iterative preprocessing + Kissat 4.0.3

This controlled configuration is not the unmodified official winning executable: it uses the official iterative `fix` options, followed by Kissat 4.0.3 rather than the official backend 4.0.4. Both baseline and Ours use the identical residual k-CNF. Guidance is recomputed on that residual via the original Python 3-CNF conversion and DDP pipeline. The solver receives residual k-CNF, not the GPU 3-CNF.

`satsuma_s` is downstream Kissat wall time only. Ours times include hint loading/injection and exclude Satsuma preprocessing and GPU guidance generation. `guided=false` denotes terminal residuals resolved during Satsuma preprocessing, so no GPU guidance was applied. `hf333_primary` denotes membership in the primary HF333 set.

This release preserves the last collected 103 completed pairs, not 340 completed instances. The 100-instance diagnostic selection used official scores (50 better, 50 weaker or both-unsolved), and is not identical to the order in which results completed. Phase-only experiments are intentionally excluded. Historical runners retain cluster-specific paths as provenance; use the portable runner for new executions.

This integration is prepared on the markusa4/satsuma upstream repository. The source checkout used to package the integration is recorded in upstream_revision.txt; historical experiment binaries are identified separately by their configuration SHA256 records. A current upstream checkout is not asserted to be byte-identical to the historical preprocessor.

## Portable execution

Build Satsuma with its upstream build instructions (including Cliquer), build plain Kissat4.0.3 and the mapped fork, and install the Python/PyTorch dependencies used by GaloisSAT. Expose four GPUs and allocate four preparation CPU cores. Each downstream solver is pinned to one available CPU core. For the main GaloisSAT repository, the pipeline directory is `additional_experiments/diagnostics/gpu_ddp`; in this integration folder it is `guidance_pipeline`.

```bash
CUDA_VISIBLE_DEVICES=0,1,2,3 python3 run_one.py \
  --satsuma /path/to/satsuma \
  --plain /path/to/plain-kissat403 \
  --guided-solver /path/to/mapped-kissat403 \
  --pipeline /path/to/guidance_pipeline \
  --cnf /path/to/original.cnf \
  --out /path/to/fresh-result --seed 42
```

The runner writes separate preprocessing, conversion, GPU, export and solver timing records. Baseline and Ours solve identical residual bytes. It generates guidance locally on the residual; do not inject HF hints generated for the pre-Satsuma formula. A tiny terminal residual bypasses GPU guidance. Large datasets, GPU tensors and binaries are not part of this Git repository. This tool does not submit cluster jobs.

<!-- generated-par2-start -->
## Performance (PAR-2 seconds)

103 completed paired instances (60 SAT, 43 UNSAT), not the full planned 340. Solver-only time excludes Satsuma preprocessing and GPU preparation; cutoff 5000 seconds. The current frozen CSV does not have a complete unmapped result column, so that variant is not scored on these 103 pairs. Source: `results/satsuma_mapping340_progress_latest.csv` in the integration package.

| Cohort | N | Method | Solved | Timeouts | PAR-2 (s) |
|---|---:|---|---:|---:|---:|
| SAT | 60 | Satsuma + plain Kissat | 40 | 20 | 4342.40 |
| SAT | 60 | Satsuma + Ours mapped | 34 | 26 | 5066.69 |
| UNSAT | 43 | Satsuma + plain Kissat | 38 | 5 | 1974.83 |
| UNSAT | 43 | Satsuma + Ours mapped | 40 | 3 | 1601.09 |
| ALL | 103 | Satsuma + plain Kissat | 78 | 25 | 3353.99 |
| ALL | 103 | Satsuma + Ours mapped | 74 | 29 | 3619.89 |
<!-- generated-par2-end -->
