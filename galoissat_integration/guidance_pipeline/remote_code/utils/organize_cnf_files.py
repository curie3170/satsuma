import os
import shutil
import argparse
# Before running this script, 'args.source_dir' contains multiple `.cnf` files directly in the directory.

def main(source_dir: str):
    for filename in os.listdir(source_dir):
        if filename.endswith('.cnf'):
            base_name = os.path.splitext(filename)[0]
            target_dir = os.path.join(source_dir, base_name)

            os.makedirs(target_dir, exist_ok=True)
            old_path = os.path.join(source_dir, filename)
            new_path = os.path.join(target_dir, filename)
            shutil.move(old_path, new_path)

    print("All .cnf files have been moved into their own corresponding folders.")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Move .cnf files into their own folders.")
    parser.add_argument("--source_dir", type=str, help="Path to the directory containing .cnf files")
    args = parser.parse_args()
    main(args.source_dir)
