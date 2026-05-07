@echo off
setlocal
cd /d "%~dp0"

set "DIST_TMP=%TEMP%\autoprproj_build"
set "WORK_TMP=%TEMP%\autoprproj_work"

echo Compilando Autoprproj...
py -m PyInstaller Autoprproj.spec --noconfirm --distpath "%DIST_TMP%" --workpath "%WORK_TMP%"

if %errorlevel%==0 (
    echo.
    echo Copiando exe para pasta do programa...
    copy /y "%DIST_TMP%\Autoprproj.exe" "%~dp0Autoprproj.exe"
    echo.
    echo Build concluido! Autoprproj.exe atualizado em: %~dp0
) else (
    echo.
    echo ERRO: Falha na compilacao. Verifique as mensagens acima.
)

pause
