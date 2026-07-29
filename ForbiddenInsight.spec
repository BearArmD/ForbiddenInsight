# -*- mode: python ; coding: utf-8 -*-
# ============================================================================
#  ForbiddenInsight.spec  -  Forbidden Cheese Development
#
#  ONE build command, every ingredient baked in correctly:
#
#      (activate the venv first, then:)
#      python -m PyInstaller --clean --noconfirm ForbiddenInsight.spec
#
#  WHY A SPEC INSTEAD OF A ONE-LINER:
#  edgartools ships data files (secforms.csv + siblings) INSIDE the edgar
#  package. The default PyInstaller collector silently SKIPS secforms.csv -
#  that missing file is exactly the "Resolve failed ... secforms.csv" crash.
#  The includes=['**/*'] form below grabs every edgar data file (verified: 90
#  files, secforms.csv included, no stray .py). Pinning it in the spec means
#  no future build can quietly drop it again.
#
#  ASSETS ARE NOT BUNDLED HERE ON PURPOSE:
#  SplashVideo.mp4 / SplashSound.wav / BGM.wav / ForbidLogo2.png / the .ico are
#  loaded by the app from NEXT TO THE EXE (see APP_DIR in ForbiddenInsight.py).
#  The Inno installer ships them into the install folder. That is why a bare
#  exe in dist\ has no splash and no music - by design. Build, confirm a live
#  Walmart dossier pulls filings, THEN let Inno add the rest at install time.
# ============================================================================

from PyInstaller.utils.hooks import collect_data_files, copy_metadata

datas  = collect_data_files('edgar', includes=['**/*'])   # secforms.csv + all reference data
datas += copy_metadata('edgartools')                      # edgar reads its own version metadata

a = Analysis(
    ['ForbiddenInsight.py'],
    pathex=[],
    binaries=[],
    datas=datas,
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
    a.binaries,
    a.datas,
    [],
    name='ForbiddenInsight',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=['ForbiddenInsight.ico'],
)
