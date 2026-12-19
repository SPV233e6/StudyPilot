from pathlib import Path
import subprocess,sys
root=Path(__file__).resolve().parent
subprocess.run([sys.executable,'-m','PyInstaller','--noconfirm','--clean','--onefile','--windowed','--name','StudyPilot','--add-data','seed-bank.json;.','--add-data','ADBKeyboard.apk;.','--collect-data','docx','app.py'],check=True,cwd=root)
