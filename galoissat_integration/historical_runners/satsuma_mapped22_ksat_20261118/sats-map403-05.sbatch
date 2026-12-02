#!/usr/bin/env bash
#SBATCH --job-name=sats-map403-05
#SBATCH --account=nvr_asicvlsi_misc
#SBATCH --partition=batch_long
#SBATCH --qos=normal
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=1
#SBATCH --hint=nomultithread
#SBATCH --gpus-per-node=4
#SBATCH --exclusive
#SBATCH --mem=0
#SBATCH --time=06:00:00
#SBATCH --nice=0
#SBATCH --output=/lustre/fsw/portfolios/nvr/users/curiek/GaloisSAT_phase/results_sc2026_50sat50unsat_20261109/gpu4_fast_20261111/satsuma_mapped22_ksat_20261118/logs/sats-map403-05-%j.out
#SBATCH --error=/lustre/fsw/portfolios/nvr/users/curiek/GaloisSAT_phase/results_sc2026_50sat50unsat_20261109/gpu4_fast_20261111/satsuma_mapped22_ksat_20261118/logs/sats-map403-05-%j.err
set -euo pipefail
D=/lustre/fsw/portfolios/nvr/users/curiek/GaloisSAT_phase/results_sc2026_50sat50unsat_20261109/gpu4_fast_20261111/satsuma_mapped22_ksat_20261118
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1
if [[ "${1:-}" != --run ]]; then
 export PHASE_ONLY_START=$(date +%s)
 exec srun --ntasks=1 --cpus-per-task=1 --cpu-bind=cores --mem-bind=local bash "$D/sats-map403-05.sbatch" --run
fi
OUT="$D/group_runs/sats-map403-05-${SLURM_JOB_ID}"
mkdir -p "$OUT"
lscpu > "$OUT/hardware.txt"
taskset -pc $$ > "$OUT/cpu_affinity.txt"
mapfile -t CASES < "$D/sats-map403-05.indices.txt"
printf '%s\n' "${CASES[@]}" > "$OUT/remaining_indices.txt"
printf 'case_index\texit_code\n' > "$OUT/exit_codes.tsv"
mapfile -t REQUIRED < "$D/sats-map403-05.requirements.txt"
completed=0
errors=0
for i in "${CASES[@]}"; do
 if (( PHASE_ONLY_START+21540-$(date +%s) < REQUIRED[completed] )); then
  echo WALLTIME_CHECKPOINT > "$OUT/completion_state.txt"
  exit 0
 fi
 set +e
 python3 "$D/run.py" "$i"
 rc=$?
 set -e
 printf '%s\t%s\n' "$i" "$rc" >> "$OUT/exit_codes.tsv"
 completed=$((completed+1))
 printf '%s\n' "${CASES[@]:completed}" | sed '/^$/d' > "$OUT/remaining_indices.txt"
 if (( rc != 0 )); then errors=$((errors+1)); fi
done
echo ALL_ATTEMPTED > "$OUT/completion_state.txt"
[[ "$errors" -eq 0 ]]
