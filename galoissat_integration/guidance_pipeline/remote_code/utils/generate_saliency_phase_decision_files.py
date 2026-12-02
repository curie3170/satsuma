import torch
import numpy as np
import argparse
import os

def generate_kissat_hints(instance_path, input_pt, mode='best'):
    """
    Generate SAT solver hints (Phase & Decision) from GPU analysis results.
    
    Args:
        instance_path (str): Directory or file path of the problem instance.
        input_pt (str): Path to the 'gpu_analysis_results.pt' file.
        mode (str): Data selection mode ('best' for SAT-focused, 'worst' for UNSAT-focused).
    """
    
    # 1. Path Analysis: Extract instance name and directory from instance_path
    # Example: /path/to/dataset/instance_A/problem.cnf -> name: instance_A, dir: /path/to/dataset/instance_A
    instance_path = os.path.abspath(instance_path)
    if os.path.isfile(instance_path):
        # If a file path is provided, use the parent directory as the instance directory
        instance_dir = os.path.dirname(instance_path)
        instance_name = os.path.basename(instance_dir)
    else:
        # If a directory path is provided
        instance_dir = instance_path
        instance_name = os.path.basename(instance_path.rstrip(os.sep))

    # 2. Load .pt File
    try:
        if not os.path.exists(input_pt):
            raise FileNotFoundError(f"Input .pt file not found: {input_pt}")

        # Load tensor data to CPU (for compatibility with non-GPU environments)
        data = torch.load(input_pt, map_location=torch.device('cpu'))
        
        if mode == 'mean':
            if 'aggregate' not in data:
                raise KeyError(f"'aggregate' key not found in .pt file. Rerun GPU with updated n_sat.py.")
            v_scores = data['aggregate']['v_score'].numpy()
            p_vars = data['aggregate']['p_vars'].numpy()
        else:
            if mode not in data:
                raise KeyError(f"Mode '{mode}' not found in .pt file. Available keys: {list(data.keys())}")
            target_data = data[mode]
            v_scores = target_data['v_score'].numpy() # Saliency scores for variables
            p_vars = target_data['p_vars'].numpy()     # Probability of variable being True
        
    except Exception as e:
        print(f"Error while loading .pt file: {e}")
        return

    #num_vars = len(v_scores)
    num_3sat_vars = int(data["num_vars_converted"])
    num_original = int(data["num_vars_original"])
    
    # 3. Set Thresholds: Top 20% for Saliency, 0.8 for Confidence
    sal_threshold = np.percentile(v_scores, 80)
    conf_threshold = 0.8
    
    # --- [Create Phase List] ---
    # Phase hints must be ordered by variable index (1, 2, 3...)
    phase_hints = []
    assigned_vals = (p_vars >= 0.5).astype(int) # Binary assignment from probabilities
    
    for i in range(num_3sat_vars):
        score = v_scores[i]
        p = p_vars[i]
        assign = assigned_vals[i]
        conf = p if assign == 1 else (1.0 - p) # Calculate model confidence
        
        # Policy for Phase Initialization:
        # Type 1: High Saliency / High Confidence -> Strategy: Flip (1 - assign)
        if score >= sal_threshold and conf >= conf_threshold:
            phase_hints.append(str(1 - assign))
        # Type 3: Low Saliency / High Confidence -> Strategy: Follow (assign)
        elif score < sal_threshold and conf >= conf_threshold:
            phase_hints.append(str(assign))
        # Type 2 & 4: Ambiguous or Low Confidence -> Strategy: Don't Care (d)
        else:
            phase_hints.append('d')
    
    # --- [Create Decision List] ---
    # Rank variable indices based on Saliency scores in descending order
    # Note: Variable index is (i + 1) for SAT solver compatibility
    # Decision: original variables only, ranked by saliency (ignoring converted variables)
    vars_sorted_by_sal = np.argsort(-v_scores) #-v_scores[:num_original]
    decision_hints = [str(idx + 1) for idx in vars_sorted_by_sal]
    # vars_sorted_by_sal = np.argsort(-v_scores) 
    # decision_hints = [str(idx + 1) for idx in vars_sorted_by_sal]
    
    # 4. Save Output Files
    # Save phase and decision text files within the instance directory
    phase_file = os.path.join(instance_dir, f"{instance_name}_saliency_phase_{mode}.txt")
    decision_file = os.path.join(instance_dir, f"{instance_name}_saliency_decision_{mode}.txt")
    
    try:
        with open(phase_file, 'w') as f:
            f.write(" ".join(phase_hints))
            
        with open(decision_file, 'w') as f:
            f.write(" ".join(decision_hints))
            
        print(f"[*] Successfully generated hints for: {instance_name} ({mode} mode)")
        print(f"    - Target Dir   : {instance_dir}")
        print(f"    - Phase File   : {os.path.basename(phase_file)}")
        print(f"    - Decision File: {os.path.basename(decision_file)}")
        print(f"    - Statistics   : Sal(Top 20%) Threshold >= {sal_threshold:.6f}")
    except Exception as e:
        print(f"Error while saving files: {e}")

def main():
    parser = argparse.ArgumentParser(description="Generate Kissat Phase/Decision hints from neural analysis results.")
    
    # Mandatory Argument: Path to the specific instance
    parser.add_argument("instance_path", help="Path to the instance directory or CNF file")
    
    # Optional Arguments: Input data path and operation mode
    parser.add_argument("--input", "-i", required=True, help="Path to gpu_analysis_results.pt")
    parser.add_argument("--mode", "-m", choices=['best', 'worst', '0th', 'median', 'mean'], default='best',
                        help="Select 'best' (Accuracy-based) or 'worst' (Loss-based) data (default: best)")

    args = parser.parse_args()

    generate_kissat_hints(args.instance_path, args.input, args.mode)

if __name__ == "__main__":
    main()