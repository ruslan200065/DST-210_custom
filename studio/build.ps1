# Python 3.11 x64
python -m pip install -r requirements.txt
if ($LASTEXITCODE) {exit 1}
g++ -std=c++17 -O2 -Wall -static-libgcc -static-libstdc++ -shared decode19.cpp -o rx19.dll
if ($LASTEXITCODE) {exit 1}
python test_refactor.py
if ($LASTEXITCODE) {exit 1}
python test19.py
if ($LASTEXITCODE) {exit 1}
python test_studio.py
if ($LASTEXITCODE) {exit 1}
python test11.py
if ($LASTEXITCODE) {exit 1}
python test12.py
if ($LASTEXITCODE) {exit 1}
python test_ctl.py
if ($LASTEXITCODE) {exit 1}
python test_designer.py
if ($LASTEXITCODE) {exit 1}
python test_keys22.py
if ($LASTEXITCODE) {exit 1}
python test_panel22.py
if ($LASTEXITCODE) {exit 1}
python test_scale171.py
if ($LASTEXITCODE) {exit 1}
python test_lcd3.py
if ($LASTEXITCODE) {exit 1}
python test_workspace3.py
if ($LASTEXITCODE) {exit 1}
python test_board.py
if ($LASTEXITCODE) {exit 1}
python test_mcp.py
if ($LASTEXITCODE) {exit 1}
python -m PyInstaller --noconfirm --windowed --onefile --name RusXrayStudio30 --add-binary "rx19.dll;." --exclude-module scipy --exclude-module matplotlib --exclude-module pandas --exclude-module IPython --exclude-module PyQt5 --exclude-module OpenGL --exclude-module numba studio.py
if ($LASTEXITCODE) {exit 1}
python -m PyInstaller --noconfirm --onefile --console --name RusXrayMCP --collect-data mcp --copy-metadata mcp rusxray_mcp.py
if ($LASTEXITCODE) {exit 1}
python test_mcp.py dist/RusXrayMCP.exe
if ($LASTEXITCODE) {exit 1}
