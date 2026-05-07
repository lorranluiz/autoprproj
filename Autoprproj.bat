@echo off
setlocal

REM Inicia sempre na pasta onde este arquivo esta.
cd /d "%~dp0"

REM 1) Tenta executar via pyw (Python Launcher).
where pyw >nul 2>nul
if %errorlevel%==0 (
    pyw "%~dp0app\content_factory_gui.pyw"
    exit /b 0
)

REM 2) Tenta executar via pythonw.
where pythonw >nul 2>nul
if %errorlevel%==0 (
    pythonw "%~dp0app\content_factory_gui.pyw"
    exit /b 0
)

REM 3) Python nao encontrado: tenta instalar automaticamente via winget.
echo Python nao encontrado. Instalando automaticamente...

where winget >nul 2>nul
if not %errorlevel%==0 (
    echo Erro: winget nao esta disponivel nesta maquina.
    echo Instale o App Installer da Microsoft Store e tente novamente.
    pause
    exit /b 1
)

winget install -e --id Python.Python.3.13 --accept-package-agreements --accept-source-agreements --disable-interactivity
if not %errorlevel%==0 (
    echo Erro: nao foi possivel instalar o Python automaticamente.
    pause
    exit /b 1
)

REM 4) Tenta executar novamente apos a instalacao.
where pyw >nul 2>nul
if %errorlevel%==0 (
    pyw "%~dp0app\content_factory_gui.pyw"
    exit /b 0
)

where pythonw >nul 2>nul
if %errorlevel%==0 (
    pythonw "%~dp0app\content_factory_gui.pyw"
    exit /b 0
)

REM 5) Fallback por caminho padrao da instalacao por usuario.
set "PYW_FALLBACK=%LocalAppData%\Programs\Python\Python313\pythonw.exe"
if exist "%PYW_FALLBACK%" (
    "%PYW_FALLBACK%" "%~dp0app\content_factory_gui.pyw"
    exit /b 0
)

echo Python foi instalado, mas nao foi possivel localizar pythonw nesta sessao.
echo Feche este terminal e execute novamente o arquivo start_content_factory.bat.
pause
exit /b 1
