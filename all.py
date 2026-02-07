import subprocess

process1 = subprocess.Popen(['python', 'extract_audio.py'])
process1.wait()
process2 = subprocess.Popen(['python', 'transcribe_new.py'])
process2.wait()
# process3 = subprocess.Popen(['python', 'generate1.py'])
# process3.wait()
# process4 = subprocess.Popen(['python', 'generate2.py'])
# process4.wait()