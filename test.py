import os
import shutil

def main():
    # Base directory containing all repositories
    base_dir = r"c:\Users\a8159\OneDrive\Desktop\Ai codebaseplatform"
    dataset_dir = os.path.join(base_dir, "dataset")

    # Define mapping of subfolder names in dataset to their source repository paths
    sources = {
        "ai vision assiant": os.path.join(base_dir, "-AI-Vision-Assistant-Wearable-AI-Project"),
        "EEG signal": os.path.join(base_dir, "EEG-Signals"),
        "pakistan law bot": os.path.join(base_dir, "Pakistan_Law_Bot")
    }

    print("Starting copy process...")
    # Ensure main dataset directory exists
    os.makedirs(dataset_dir, exist_ok=True)

    for subfolder, src_path in sources.items():
        if os.path.exists(src_path):
            dest_path = os.path.join(dataset_dir, subfolder)
            print(f"Copying '{src_path}' to '{dest_path}'...")
            try:
                # shutil.copytree copies the directory recursively.
                # dirs_exist_ok=True ensures it doesn't fail if the directory already exists
                shutil.copytree(src_path, dest_path, dirs_exist_ok=True)
                print(f"Successfully copied all files for '{subfolder}'")
            except Exception as e:
                print(f"Error copying '{subfolder}': {e}")
        else:
            print(f"Source directory not found: {src_path}")

    print("All folders have been copied completely!")

if __name__ == "__main__":
    main()
