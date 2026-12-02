#!/usr/bin/env bash
#SBATCH --job-name=sats-map340-067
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
#SBATCH --requeue
#SBATCH --open-mode=append
#SBATCH --output=/lustre/fsw/portfolios/nvr/users/curiek/GaloisSAT_phase/results_sc2026_50sat50unsat_20261109/gpu4_fast_20261111/satsuma_mapped340_hf333plus7_20261118/logs/sats-map340-067-%j.out
#SBATCH --error=/lustre/fsw/portfolios/nvr/users/curiek/GaloisSAT_phase/results_sc2026_50sat50unsat_20261109/gpu4_fast_20261111/satsuma_mapped340_hf333plus7_20261118/logs/sats-map340-067-%j.err
set -euo pipefail
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1
RUN_DIR=/lustre/fsw/portfolios/nvr/users/curiek/GaloisSAT_phase/results_sc2026_50sat50unsat_20261109/gpu4_fast_20261111/satsuma_mapped340_hf333plus7_20261118
if [[ "${1:-}" != --run ]]; then
 export SATS_BATCH_END_EPOCH=$(( $(date +%s) + 21540 ))
 set +e
 srun --ntasks=1 --cpus-per-task=4 --cpu-bind=cores --mem-bind=local \
 --container-image=/lustre/fsw/portfolios/nvr/users/curiek/containers/nvidia_pytorch_25.05_py3.sqsh \
 --container-mounts=/lustre/fsw/portfolios/nvr/users/curiek:/lustre/fsw/portfolios/nvr/users/curiek,/lustre/fs1/portfolios/nvr/projects/nvr_asicvlsi_misc/users/curiek:/lustre/fs1/portfolios/nvr/projects/nvr_asicvlsi_misc/users/curiek \
 --container-workdir="$RUN_DIR" --container-env=OMP_NUM_THREADS,MKL_NUM_THREADS,OPENBLAS_NUM_THREADS,NUMEXPR_NUM_THREADS,SATS_BATCH_END_EPOCH bash "$RUN_DIR/sats-map340-067.sbatch" --run
 rc=$?
 set -e
 if [[ "$rc" == 75 ]]; then
  echo "REQUEUE_FOR_REMAINING_STAGES $(date -Is)"
  scontrol requeue "$SLURM_JOB_ID"
  exit 0
 fi
 exit "$rc"
fi
OUT="$RUN_DIR/group_runs/sats-map340-067-${SLURM_JOB_ID}"
mkdir -p "$OUT"
lscpu > "$OUT/hardware.txt"
taskset -pc $$ > "$OUT/initial_cpu_affinity.txt"
mapfile -t CASES < "$RUN_DIR/sats-map340-067.indices.txt"
for case_index in "${CASES[@]}"; do
 case_id=$(python3 -c 'import json,sys;print(json.load(open(sys.argv[1]))[int(sys.argv[2])]["case_id"])' "$RUN_DIR/cases.json" "$case_index")
 if [[ -f "$RUN_DIR/results/$case_id/summary.json" ]] && python3 -c 'import json,sys;d=json.load(open(sys.argv[1]));sys.exit(0 if "ours" in d and "baseline" in d else 1)' "$RUN_DIR/results/$case_id/summary.json"; then
  continue
 fi
 echo "START $(date -Is) case=$case_index $case_id"
 set +e
 python3 "$RUN_DIR/run.py" "$case_index" --mode both
 rc=$?
 set -e
 if [[ "$rc" == 75 ]]; then exit 75; fi
 printf '%s\t%s\n' "$case_index" "$rc" >> "$OUT/exit_codes.tsv"
 if [[ "$rc" != 0 ]]; then exit "$rc"; fi
 echo "END $(date -Is) case=$case_index"
done
printf 'ALL_ATTEMPTED\n' > "$OUT/completion_state.txt"
