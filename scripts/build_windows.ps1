$python = ".\.venv\Scripts\python.exe"
& $python -m pip install --upgrade pip
& $python -m pip install -r requirements.txt
& $python -m pip install pyinstaller
& $python -m PyInstaller packaging\resume_engine.spec --noconfirm
