"""
Degree-normalized version of generate_saliency_phase_decision_files.py.

v_score[i] is the raw sum of saliency contributions from all clauses containing
variable i, so high-degree variables are inflated. This script normalizes by
the number of clause appearances (degree) before ranking.

Output files are named saliency_decision_{mode}_normed.txt and
saliency_phase_{mode}_normed.txt to avoid overwriting the originals.
"""

import torch
import numpy as np
import argparse
import os


def compute_degrees(cnf_path, num_vars):
    """Return degree array (length num_vars): number of clauses each variable appears in."""
    degree = np.zeros(num_vars, dtype=np.float32)
    with open(cnf_path) as f:
        for line in f:
            line = line.strip()
            if not line or line[0] in ('c', 'p'):
                continue
            lits = list(map(int, line.split()))
            seen = set()
            for l in lits:
                if l == 0:
                    continue
                v = abs(l) - 1  # 0-indexed
                if v < num_vars and v not in seen:
                    degree[v] += 1
                    seen.add(v)
    return degree


def generate_kissat_hints_normed(instance_path, input_pt, mode='best'):
    instance_path = os.path.abspath(instance_path)
    if os.path.isfile(instance_path):
        cnf_path = instance_path
        instance_dir = os.path.dirname(instance_path)
    else:
        instance_dir = instance_path
        # find the CNF file in the directory
        cnf_files = [f for f in os.listdir(instance_dir) if f.endswith('.cnf') and '3SAT' not in f]
        if not cnf_files:
            raise FileNotFoundError(f"No CNF file found in {instance_dir}")
        cnf_path = os.path.join(instance_dir, cnf_files[0])

    instance_name = os.path.basename(instance_dir)

    data = torch.load(input_pt, map_location='cpu')

    if mode == 'mean':
        v_scores = data['aggregate']['v_score'].numpy()
        p_vars = data['aggregate']['p_vars'].numpy()
    else:
        v_scores = data[mode]['v_score'].numpy()
        p_vars = data[mode]['p_vars'].numpy()

    num_3sat_vars = int(data["num_vars_converted"])

    # Degree normalization
    degree = compute_degrees(cnf_path, num_3sat_vars)
    v_scores_normed = v_scores / (degree + 1e-8)

    # --- Phase list (same logic as original, but using normed scores) ---
    sal_threshold = np.percentile(v_scores_normed, 80)
    conf_threshold = 0.8
    assigned_vals = (p_vars >= 0.5).astype(int)

    phase_hints = []
    for i in range(num_3sat_vars):
        score = v_scores_normed[i]
        p = p_vars[i]
        assign = assigned_vals[i]
        conf = p if assign == 1 else (1.0 - p)

        if score >= sal_threshold and conf >= conf_threshold:
            phase_hints.append(str(1 - assign))
        elif score < sal_threshold and conf >= conf_threshold:
            phase_hints.append(str(assign))
        else:
            phase_hints.append('d')

    # --- Decision list (ranked by normed score) ---
    vars_sorted = np.argsort(-v_scores_normed)
    decision_hints = [str(idx + 1) for idx in vars_sorted]

    # --- Save ---
    phase_file = os.path.join(instance_dir, f"saliency_phase_{mode}_normed.txt")
    decision_file = os.path.join(instance_dir, f"saliency_decision_{mode}_normed.txt")

    with open(phase_file, 'w') as f:
        f.write(" ".join(phase_hints))
    with open(decision_file, 'w') as f:
        f.write(" ".join(decision_hints))

    print(f"[*] Normed hints generated: {instance_name} ({mode} mode)")
    print(f"    - Phase File   : {os.path.basename(phase_file)}")
    print(f"    - Decision File: {os.path.basename(decision_file)}")
    print(f"    - Sal threshold (normed, top 20%): {sal_threshold:.6f}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("instance_path", help="Path to instance directory or CNF file")
    parser.add_argument("--input", "-i", required=True, help="Path to gpu_result.pt")
    parser.add_argument("--mode", "-m",
                        choices=['best', 'worst', '0th', 'median', 'mean'],
                        default='mean')
    args = parser.parse_args()
    generate_kissat_hints_normed(args.instance_path, args.input, args.mode)


if __name__ == "__main__":
    main()
