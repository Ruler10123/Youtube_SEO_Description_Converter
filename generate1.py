from __future__ import annotations

from openai import OpenAI
import os
from datetime import datetime

# =============== COLORS ===============
RED = "\033[31m"
GREEN = "\033[32m"
BLUE = "\033[34m"
YELLOW = "\033[33m"
RESET = "\033[0m"

# =============== Paths & Client ===============

folder_path = "C:/Projects/Coding/We_Can_Do_It/Youtube_SEO_Description_Converter/transcriptions"
output_folder = "C:/Projects/Coding/We_Can_Do_It/Youtube_SEO_Description_Converter/outputs"
skip_file_path = "skip.txt"

os.makedirs(output_folder, exist_ok=True)
client = OpenAI(api_key=os.getenv("OPEN_AI_KEY"))


def read_skip_list(skip_path: str) -> set:
    if not os.path.exists(skip_path):
        return set()
    with open(skip_path, "r", encoding="utf-8", errors="ignore") as f:
        return set(line.strip() for line in f if line.strip())


# =============== Main Loop ===============

print(f"{GREEN}\nStarting SEO generation...\n{RESET}")

skip_list = read_skip_list(skip_file_path)

for filename in os.listdir(folder_path):
    file_path = os.path.join(folder_path, filename)
    if not os.path.isfile(file_path):
        continue

    if filename in skip_list:
        print(f"{YELLOW}Skipping {filename} as it is listed in skip.txt{RESET}")
        continue

    print(f"{GREEN}Processing {filename}...{RESET}")
    output_file_path = os.path.join(output_folder, f"{filename}.txt")

    with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
        transcript = f.read()

    # System message: make output JSON-safe and structured but still human-readable
    system_prompt = (
        "You generate SEO-optimized text for YouTube videos based on a transcript.\n"
        "Write in PLAIN TEXT only.\n"
        "- Do NOT use markdown (no # headings, no **bold**, no lists starting with '-' or '1.').\n"
        "- Do NOT output JSON, XML, or any structure using '{', '}', '[' or ']'.\n"
        "- Do NOT use code fences like ```.\n\n"
        "Structure your response in this exact order with these labels on their own line:\n"
        "Title:\n"
        "<one single-line SEO-optimized title, <= 100 characters>\n\n"
        "Description:\n"
        "<one or more paragraphs of description; you may use normal line breaks, but no bullets>\n\n"
        "Hashtags:\n"
        "<space-separated hashtags, each starting with #, 5–20 total>\n\n"
        "Tags:\n"
        "<comma-separated list of keyword tags (no #, no emojis), 5–25 tags>\n\n"
        "Do not add any extra sections, labels, or commentary before or after these."
    )

    # User message: keep your original intent
    user_prompt = (
        "please write everything necessary for a youtube video to maximize SEO: "
        "title, description, hashtags, etc.:\n\n"
        + transcript
    )

    try:
        response = client.responses.create(
            model="gpt-5.1",
            input=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            store=True,
        )

        seo_text = response.output_text.strip()

        with open(output_file_path, "w", encoding="utf-8") as out:
            out.write(seo_text)

        print(f"{BLUE}SEO file written:{RESET} {output_file_path}")

        with open(skip_file_path, "a", encoding="utf-8") as sf:
            sf.write(f"{filename}\n")

    except Exception as e:
        print(f"{RED}Error processing {filename}: {e}{RESET}")

print(f"{GREEN}\nAll files processed successfully!\n{RESET}")
print(f"{BLUE}SEO generation complete!{RESET}")
print(f"{GREEN}You can now review the generated SEO files in {output_folder}.{RESET}")
