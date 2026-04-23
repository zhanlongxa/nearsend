# -*- mode: python ; coding: utf-8 -*-
# Build Version: 1.1.0 (Forced Update)


a = Analysis(
    ['launcher.py'],
    pathex=[],
    binaries=[],
    datas=[
        ('frontend/dist/index.html', '.'),
        ('frontend/dist/assets', 'assets'),
        ('frontend/dist/favicon.svg', '.'),
    ],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='局域网互传',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='局域网互传',
)
app = BUNDLE(
    coll,
    name='局域网互传.app',
    icon='icon.icns',
    bundle_identifier=None,
)
