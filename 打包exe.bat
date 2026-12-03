@echo off
chcp 65001 >nul
setlocal

cd /d "%~dp0"
if errorlevel 1 (
    echo [错误] 无法切换到 bat 所在目录。
    pause
    exit /b 1
)

echo ============================================
echo   打包桌面宠物（绿色文件夹版）
echo ============================================
echo.

set "default_script=desktop-pet-main\桌面宠物_豆.py"
set /p "script=要打包哪个脚本（回车使用 %default_script%）："
if not defined script set "script=%default_script%"

if not exist "%script%" (
    echo [错误] 找不到脚本："%script%"
    pause
    exit /b 1
)

for %%F in ("%script%") do (
    set "script_abs=%%~fF"
    set "name=%%~nF"
    set "srcdir=%%~dpF"
)

if not exist "%srcdir%data\" (
    echo [错误] 脚本所在目录没有 data 文件夹：
    echo "%srcdir%data"
    pause
    exit /b 1
)

if not exist "%srcdir%shooter.py" (
    echo [错误] 脚本所在目录没有 shooter.py：
    echo "%srcdir%shooter.py"
    echo 当前主程序使用了 import shooter，请确认该文件与主脚本放在一起。
    pause
    exit /b 1
)

where python >nul 2>&1
if not errorlevel 1 (
    set "PY=python"
) else (
    where py >nul 2>&1
    if not errorlevel 1 (
        set "PY=py -3"
    ) else (
        echo [错误] 找不到 Python。请先安装 Python 并加入 PATH。
        pause
        exit /b 1
    )
)

echo 正在检查 PyInstaller...
%PY% -m PyInstaller --version >nul 2>&1
if errorlevel 1 (
    echo 正在安装 PyInstaller...
    %PY% -m pip install pyinstaller
    if errorlevel 1 (
        echo [错误] PyInstaller 安装失败。
        pause
        exit /b 1
    )
)

if not defined script_abs (
    echo [错误] 没有取得脚本绝对路径。
    pause
    exit /b 1
)


echo.
echo 正在打包脚本："%script_abs%"
%PY% -m PyInstaller --noconfirm --clean --onefile --windowed --paths "%srcdir:~0,-1%" --name "%name%" "%script_abs%"

if errorlevel 1 (
    echo.
    echo [错误] PyInstaller 打包失败。
    pause
    exit /b 1
)

if not exist "dist\%name%.exe" (
    echo [错误] 打包命令结束，但没有找到 dist\%name%.exe。
    pause
    exit /b 1
)

echo.
echo 正在复制 data 文件夹...
if exist "dist\data" rmdir /s /q "dist\data"
xcopy "%srcdir%data" "dist\data\" /E /I /Y >nul
if errorlevel 1 (
    echo [错误] data 文件夹复制失败。
    pause
    exit /b 1
)

if exist "%srcdir%model_cache\" (
    echo 正在复制已有的模型缓存...
    if not exist "dist\model_cache\" mkdir "dist\model_cache"
    xcopy "%srcdir%model_cache" "dist\model_cache\" /E /I /Y >nul
    if errorlevel 1 echo [警告] 模型缓存复制未完全成功；程序可能需要联网下载模型。
) else (
    echo 未找到已有模型缓存，首次使用本地模型时可能需要联网下载。
)

echo.
choice /C YN /M "是否将此程序加入当前用户的开机启动项？"
if errorlevel 2 goto skip_autostart

set "PET_EXE=%CD%\dist\%name%.exe"

powershell.exe -NoProfile -ExecutionPolicy Bypass -Command ^
 "$ErrorActionPreference='Stop'; $exe=$env:PET_EXE; $startup=[Environment]::GetFolderPath('Startup'); $ws=New-Object -ComObject WScript.Shell; $lnk=$ws.CreateShortcut((Join-Path $startup '桌面宠物.lnk')); $lnk.TargetPath=$exe; $lnk.WorkingDirectory=(Split-Path $exe); $lnk.Save()"

if errorlevel 1 (
    echo [警告] 创建开机启动快捷方式失败。
) else (
    echo 已加入当前用户的开机启动项。
)

:skip_autostart

echo.
echo ============================================
echo 打包完成！
echo 程序位置：dist\%name%.exe
echo 请将整个 dist 文件夹一起提供给使用者。
echo ============================================
pause
endlocal
