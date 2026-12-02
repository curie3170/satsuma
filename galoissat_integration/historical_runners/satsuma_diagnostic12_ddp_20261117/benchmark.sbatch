#!/usr/bin/env bash
#SBATCH --job-name=sats-ddp-diag12
#SBATCH --account=nvr_asicvlsi_misc
#SBATCH --partition=batch_long
#SBATCH --qos=normal
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --hint=nomultithread
#SBATCH --gpus-per-node=4
#SBATCH --exclusive
#SBATCH --mem=0
#SBATCH --time=06:00:00
#SBATCH --nice=0
#SBATCH --array=0-11%12
#SBATCH --output=/lustre/fsw/portfolios/nvr/users/curiek/GaloisSAT_phase/results_sc2026_50sat50unsat_20261109/gpu4_fast_20261111/satsuma_diagnostic12_ddp_20261117/logs/%A_%a.out
#SBATCH --error=/lustre/fsw/portfolios/nvr/users/curiek/GaloisSAT_phase/results_sc2026_50sat50unsat_20261109/gpu4_fast_20261111/satsuma_diagnostic12_ddp_20261117/logs/%A_%a.err
set -euo pipefail
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1
srun --ntasks=1 --cpus-per-task=4 --cpu-bind=cores --mem-bind=local \
 --container-image=/lustre/fsw/portfolios/nvr/users/curiek/containers/nvidia_pytorch_25.05_py3.sqsh \
 --container-mounts=/lustre/fsw/portfolios/nvr/users/curiek:/lustre/fsw/portfolios/nvr/users/curiek,/lustre/fs1/portfolios/nvr/projects/nvr_asicvlsi_misc/users/curiek:/lustre/fs1/portfolios/nvr/projects/nvr_asicvlsi_misc/users/curiek \
 --container-workdir=/lustre/fsw/portfolios/nvr/users/curiek/GaloisSAT_phase/results_sc2026_50sat50unsat_20261109/gpu4_fast_20261111/satsuma_diagnostic12_ddp_20261117 \
 --container-env=OMP_NUM_THREADS,MKL_NUM_THREADS,OPENBLAS_NUM_THREADS,NUMEXPR_NUM_THREADS \
 python3 /lustre/fsw/portfolios/nvr/users/curiek/GaloisSAT_phase/results_sc2026_50sat50unsat_20261109/gpu4_fast_20261111/satsuma_diagnostic12_ddp_20261117/run.py "$SLURM_ARRAY_TASK_ID" --mode both
