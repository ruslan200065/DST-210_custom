# Python 3.11 x64
python -m pip install -r requirements.txt
if ($LASTEXITCODE) {exit 1}
python test_studio.py
if ($LASTEXITCODE) {exit 1}
python test11.py
if ($LASTEXITCODE) {exit 1}
python test12.py
if ($LASTEXITCODE) {exit 1}
python test_ctl.py
if ($LASTEXITCODE) {exit 1}
python -m PyInstaller --noconfirm --windowed --onefile --name RusXrayStudio12 --exclude-module scipy --exclude-module matplotlib --exclude-module pandas --exclude-module IPython --exclude-module PyQt5 --exclude-module OpenGL --exclude-module numba studio.py
