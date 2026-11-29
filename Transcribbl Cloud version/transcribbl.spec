from pathlib import Path

from PyInstaller.utils.hooks import collect_all


source = Path(SPECPATH)
icon = str(source / "app_icon.ico")
datas = [(icon, ".")]
binaries = []
hiddenimports = []

for package in ("google.genai", "pymupdf", "certifi"):
    package_data, package_binaries, package_imports = collect_all(package)
    datas.extend(package_data)
    binaries.extend(package_binaries)
    hiddenimports.extend(package_imports)

analysis = Analysis(
    [str(source / "gui.py")],
    pathex=[str(source)],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    excludes=["cv2", "numpy", "tkinter", "matplotlib", "scipy", "torch", "transformers", "dotenv"],
)
archive = PYZ(analysis.pure)
exe = EXE(
    archive,
    analysis.scripts,
    exclude_binaries=True,
    name="Transcribbl",
    console=False,
    icon=icon,
    upx=False,
)
bundle = COLLECT(exe, analysis.binaries, analysis.datas, name="Transcribbl", upx=False)
