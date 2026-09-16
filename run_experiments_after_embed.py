import time
import subprocess
import os

print("Waiting for embed_all.py to finish...")
while True:
    try:
        output = subprocess.check_output('wmic process where "name=\'python.exe\'" get commandline', shell=True).decode()
        if "embed_all.py" not in output:
            break
    except Exception:
        pass
    time.sleep(10)

print("embed_all.py has finished. Running experiments...")
os.environ["PYTHONPATH"] = "C:\\Users\\gvnag\\Documents\\ChatGPT\\Swa.Neeti\\apps\\api"
subprocess.run(["python", "apps/api/app/legal/d2_experiments.py"], check=True)
print("Experiments finished.")
