@echo off
cd /d e:\dev\Project\vibeCoding\WinQtDeployTool\qt_packer
echo Building WinQtDeployTool.exe ...
..\.venv\Scripts\python.exe -m PyInstaller --onefile --windowed --name WinQtDeployTool --distpath dist --workpath build --specpath ..\dist_new tk_main.py
echo.
if exist "dist\WinQtDeployTool.exe" (
    echo Build SUCCESS! Output: dist\WinQtDeployTool.exe
) else (
    echo Build FAILED! Check errors above.
)
pause
