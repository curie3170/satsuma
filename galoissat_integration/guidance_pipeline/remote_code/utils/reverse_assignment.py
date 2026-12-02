import sys
import os

def main():
    # 1. Check for required arguments
    # Expected: python3 invert_phase.py <instance_name> <base_path>
    if len(sys.argv) < 3:
        print("Usage: python3 invert_phase.py <instance_name> <base_path>")
        print("Example: python3 invert_phase.py my_instance /home/user/dataset/sat_cnf_2024_unsatisfiable")
        sys.exit(1)

    instance_name = sys.argv[1]
    base_path = sys.argv[2]
    
    # 2. Construct dynamic directory and file paths
    # The path is built using the provided base_path and instance_name
    target_dir = os.path.join(base_path, instance_name, "init_phase_files")
    
    input_file_name = f"{instance_name}_0.txt"
    input_path = os.path.join(target_dir, input_file_name)
    output_path = os.path.join(target_dir, f"{instance_name}_0_inverted.txt")

    # 3. Define inversion logic (Flip bits: 0 -> 1, 1 -> 0)
    def invert_assignment(char):
        if char == '0': return '1'
        if char == '1': return '0'
        return char # Keep 'd', spaces, or newlines as is

    try:
        # Validate if the source file exists
        if not os.path.exists(input_path):
            raise FileNotFoundError(f"Target file not found: {input_path}")

        # Read the original assignment content
        with open(input_path, 'r') as f:
            content = f.read()

        # Execute the bit-flipping inversion
        inverted_content = "".join([invert_assignment(c) for c in content])

        # Write the inverted content to a new file
        with open(output_path, 'w') as f:
            f.write(inverted_content)

        # Print success status and file details
        print(f"[*] Success!")
        print(f"    - Base Path: {base_path}")
        print(f"    - Input:     {input_path}")
        print(f"    - Output:    {output_path}")

    except FileNotFoundError as e:
        print(f"[!] Error: {e}")
    except Exception as e:
        print(f"[!] An unexpected error occurred: {e}")

if __name__ == "__main__":
    main()