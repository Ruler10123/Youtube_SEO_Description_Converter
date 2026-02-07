from faster_whisper import BatchedInferencePipeline, WhisperModel
import os
# import time
RED = '\033[31m'
GREEN = '\033[32m'
BLUE = '\033[34m'
YELLOW = '\033[33m'
RESET = '\033[0m'


folder_path = "C:/Projects/Coding/We_Can_Do_It/Youtube_SEO_Description_Converter/audio"
output_folder = "C:/Projects/Coding/We_Can_Do_It/Youtube_SEO_Description_Converter/transcriptions"

# start_time = time.perf_counter()

model = WhisperModel("medium.en", device="cpu", compute_type="int8")
batched_model = BatchedInferencePipeline(model=model)
print(f"{GREEN}\nModel loaded successfully: {model}{RESET}")

print(f"{GREEN}\nStarting transcription...\n{RESET}")
for filename in os.listdir(folder_path):
    file_path = os.path.join(folder_path, filename)
    if os.path.isfile(file_path):
        if filename in open("skip.txt").read():
            print(f"{YELLOW}Skipping {filename} as it is listed in skip.txt{RESET}")
            continue
        print(f"{GREEN}Transcribing {filename}...{RESET}")
        output_file_path = os.path.join(output_folder, f'{filename}.txt')
        segments, info = batched_model.transcribe(file_path, batch_size=16, vad_filter=True, no_speech_threshold=0.6)
        with open(output_file_path, "w") as file:
            for segment in segments:
                file.write("[%.2fs -> %.2fs] %s\n" % (segment.start, segment.end, segment.text))
        print(f"{GREEN}Conversion complete! {output_file_path} has been created.{RESET}")
        with open("skip.txt", "a") as file:
            file.write(f"{filename}\n")
print(f"{BLUE}\nTranscription complete!\n{RESET}")

# end_time = time.perf_counter()
# elapsed_time = end_time - start_time
# print(f"Function executed in {elapsed_time:.4f} seconds")
