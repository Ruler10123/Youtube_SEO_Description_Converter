import subprocess
import os
RED = '\033[31m'
GREEN = '\033[32m'
BLUE = '\033[34m'
YELLOW = '\033[33m'
RESET = '\033[0m'

folder_path = "C:/Projects/Coding/We_Can_Do_It/Youtube_SEO_Description_Converter/videos"
output_folder = "C:/Projects/Coding/We_Can_Do_It/Youtube_SEO_Description_Converter/audio"

print(f"{GREEN}\nStarting audio extraction...\n{RESET}")
for filename in os.listdir(folder_path):
    file_path = os.path.join(folder_path, filename)
    if os.path.isfile(file_path):
        if filename in open("skip.txt").read():
            print(f"{YELLOW}Skipping {filename} as it is listed in skip.txt{RESET}")
            continue
        output_file_path = os.path.join(output_folder, f'{filename}.mp3')
        subprocess.run(['ffmpeg', '-i', file_path, output_file_path])
        print(f"{GREEN}Conversion complete! {output_file_path} has been created.{RESET}")
        with open("skip.txt", "a") as file:
            file.write(f"{filename}\n")
print(f"{BLUE}\nAudio extraction complete!\n{RESET}")