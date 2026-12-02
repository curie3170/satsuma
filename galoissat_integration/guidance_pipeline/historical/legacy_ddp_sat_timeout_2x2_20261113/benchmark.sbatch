#!/usr/bin/env bash
#SBATCH --account=nvr_asicvlsi_misc
#SBATCH --partition=batch,batch_long
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --hint=nomultithread
#SBATCH --gpus-per-node=4
#SBATCH --mem=0
#SBATCH --time=03:59:00
set -euo pipefail
root=/lustre/fsw/portfolios/nvr/users/curiek/GaloisSAT_phase/results_sc2026_50sat50unsat_20261109
container_root=/curiek/GaloisSAT_phase/results_sc2026_50sat50unsat_20261109
task_id=${SLURM_ARRAY_TASK_ID:-build}
lscpu > "$root/gpu4_fast_20261111/legacy_ddp_sat_timeout_2x2_20261113/logs/hardware-${SLURM_JOB_ID}-${task_id}.txt"
export BENCH_HARDWARE_FILE="$container_root/gpu4_fast_20261111/legacy_ddp_sat_timeout_2x2_20261113/logs/hardware-${SLURM_JOB_ID}-${task_id}.txt"
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1
program=gpu4_fast_20261111/legacy_ddp_sat_timeout_2x2_20261113/run.py
memory_file="$root/gpu4_fast_20261111/legacy_ddp_sat_timeout_2x2_20261113/memory/${SLURM_JOB_ID}-${task_id}.json"
memory_stop="$root/gpu4_fast_20261111/legacy_ddp_sat_timeout_2x2_20261113/memory/${SLURM_JOB_ID}-${task_id}.stop"
mkdir -p "$(dirname "$memory_file")"
rm -f "$memory_stop"
python3 "$root/gpu4_fast_20261111/legacy_ddp_sat_timeout_2x2_20261113/monitor_memory.py" --output "$memory_file" --stop-file "$memory_stop" &
memory_monitor_pid=$!
finish_memory_monitor() {
  touch "$memory_stop"
  wait "$memory_monitor_pid" || true
}
trap finish_memory_monitor EXIT
srun --cpus-per-task=4 --cpu-bind=cores --distribution=block:block --mem-bind=local \
  --container-image=/lustre/fsw/portfolios/nvr/users/curiek/containers/nvidia_pytorch_25.05_py3.sqsh \
  --container-mounts=/lustre/fsw/portfolios/nvr/users/curiek:/curiek \
  --container-workdir="$container_root" \
  --container-env=BENCH_HARDWARE_FILE,OMP_NUM_THREADS,MKL_NUM_THREADS,OPENBLAS_NUM_THREADS,NUMEXPR_NUM_THREADS \
  python3 "$container_root/$program" "${1:?role}" "$task_id"
