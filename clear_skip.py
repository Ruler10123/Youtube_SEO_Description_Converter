import os

skip_file_path = "skip.txt"

if os.path.exists(skip_file_path):
    with open(skip_file_path, "w") as f:
        f.write("")
    print(f"Cleared {skip_file_path}")
else:
    print(f"No skip file found at {skip_file_path}")