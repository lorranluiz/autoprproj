# -*- mode: python ; coding: utf-8 -*-
from pathlib import Path

project_root = Path(SPECPATH)

a = Analysis(
    [str(project_root / 'app' / 'content_factory_gui.pyw')],
    pathex=[str(project_root)],
    binaries=[],
    datas=[
        (str(project_root / 'assets' / 'icons' / 'icone_autoprproj.png'),  'assets/icons'),
        (str(project_root / 'assets' / 'icons' / 'autoprproj_icon.ico'),   'assets/icons'),
        (str(project_root / 'scripts' / 'setup_content_factory.py'),       'scripts'),
        (str(project_root / 'scripts' / 'create_project.py'),              'scripts'),
        (str(project_root / 'scripts' / 'set_project_model.py'),           'scripts'),
        (str(project_root / 'scripts' / 'Autoprproj_Bins_Import.jsx'),     'scripts'),
        (str(project_root / 'plugin' / 'Autoprproj'),                      'plugin/Autoprproj'),
    ],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='Autoprproj',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,          # sem janela de terminal
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=str(project_root / 'assets' / 'icons' / 'autoprproj_icon.ico'),
    version_file=None,
)
