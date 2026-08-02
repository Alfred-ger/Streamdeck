import sys
import subprocess
import os

def start_app():
    script_path = os.path.join(os.path.dirname(__file__), "main.py")
    subprocess.Popen([sys.executable, script_path], creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0)

if __name__ == "__main__":
    start_app()
