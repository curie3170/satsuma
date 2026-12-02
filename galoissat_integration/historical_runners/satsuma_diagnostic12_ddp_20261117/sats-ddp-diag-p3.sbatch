#!/usr/bin/env bash
#SBATCH --job-name=sats-ddp-diag-p3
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
#SBATCH --output=/lustre/fsw/portfolios/nvr/users/curiek/GaloisSAT_phase/results_sc2026_50sat50unsat_20261109/gpu4_fast_20261111/satsuma_diagnostic12_ddp_20261117/logs/sats-ddp-diag-p3-%j.out
#SBATCH --error=/lustre/fsw/portfolios/nvr/users/curiek/GaloisSAT_phase/results_sc2026_50sat50unsat_20261109/gpu4_fast_20261111/satsuma_diagnostic12_ddp_20261117/logs/sats-ddp-diag-p3-%j.err
set -euo pipefail
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1
if [[ "${1:-}" != --run ]]; then
 export DIAG_GROUP_START=$(date +%s)
 exec srun --ntasks=1 --cpus-per-task=4 --cpu-bind=cores --mem-bind=local \
 --container-image=/lustre/fsw/portfolios/nvr/users/curiek/containers/nvidia_pytorch_25.05_py3.sqsh \
 --container-mounts=/lustre/fsw/portfolios/nvr/users/curiek:/lustre/fsw/portfolios/nvr/users/curiek,/lustre/fs1/portfolios/nvr/projects/nvr_asicvlsi_misc/users/curiek:/lustre/fs1/portfolios/nvr/projects/nvr_asicvlsi_misc/users/curiek --container-workdir=/lustre/fsw/portfolios/nvr/users/curiek/GaloisSAT_phase/results_sc2026_50sat50unsat_20261109/gpu4_fast_20261111/satsuma_diagnostic12_ddp_20261117 \
 --container-env=OMP_NUM_THREADS,MKL_NUM_THREADS,OPENBLAS_NUM_THREADS,NUMEXPR_NUM_THREADS,DIAG_GROUP_START \
 bash /lustre/fsw/portfolios/nvr/users/curiek/GaloisSAT_phase/results_sc2026_50sat50unsat_20261109/gpu4_fast_20261111/satsuma_diagnostic12_ddp_20261117/sats-ddp-diag-p3.sbatch --run
fi
RUN_DIR=/lustre/fsw/portfolios/nvr/users/curiek/GaloisSAT_phase/results_sc2026_50sat50unsat_20261109/gpu4_fast_20261111/satsuma_diagnostic12_ddp_20261117
OUT="$RUN_DIR/group_runs/sats-ddp-diag-p3-${SLURM_JOB_ID}"
mkdir -p "$OUT"
lscpu > "$OUT/hardware.txt"
taskset -pc $$ > "$OUT/initial_cpu_affinity.txt"
mapfile -t CASES < "$RUN_DIR/sats-ddp-diag-p3.indices.txt"
printf '%s\n' "${CASES[@]}" > "$OUT/remaining_indices.txt"
printf 'diagnostic_index\texit_code\n' > "$OUT/exit_codes.tsv"
completed=0
errors=0
for case_index in "${CASES[@]}"; do
 now=$(date +%s)
 if (( DIAG_GROUP_START+21540-now < 10300 )); then
  printf 'WALLTIME_CHECKPOINT\n' > "$OUT/completion_state.txt"
  echo 'Remaining cases saved; never counted as solver timeouts.'
  exit 0
 fi
 echo "START $(date -Is) diagnostic_index=$case_index"
 set +e
 python3 "$RUN_DIR/run.py" "$case_index" --mode both
 rc=$?
 set -e
 printf '%s\t%s\n' "$case_index" "$rc" >> "$OUT/exit_codes.tsv"
 echo "END $(date -Is) diagnostic_index=$case_index rc=$rc"
 completed=$((completed+1))
 printf '%s\n' "${CASES[@]:completed}" | sed '/^$/d' > "$OUT/remaining_indices.txt"
 if (( rc != 0 )); then errors=$((errors+1)); fi
done
printf 'ALL_ATTEMPTED\n' > "$OUT/completion_state.txt"
[[ "$errors" -eq 0 ]]
