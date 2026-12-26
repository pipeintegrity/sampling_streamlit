# Builds the standalone Windows app: python -m PyInstaller desktop_app.spec
import sys

NAME, VERSION = "Sampling Statistics Explorer", (1, 0, 0, 0)

version = None
if sys.platform == "win32":  # shown under Properties > Details
    from PyInstaller.utils.win32.versioninfo import (
        FixedFileInfo, StringFileInfo, StringStruct, StringTable, VarFileInfo, VarStruct, VSVersionInfo)
    text = ".".join(map(str, VERSION[:3]))
    version = VSVersionInfo(
        ffi=FixedFileInfo(filevers=VERSION, prodvers=VERSION),
        kids=[StringFileInfo([StringTable("040904B0", [
                  StringStruct("FileDescription", NAME), StringStruct("ProductName", NAME),
                  StringStruct("FileVersion", text), StringStruct("ProductVersion", text)])]),
              VarFileInfo([VarStruct("Translation", [1033, 1200])])])

a = Analysis(["desktop_app.py"], datas=[("icon/icon.ico", "icon"), ("icon/icon.png", "icon")],
             excludes=["streamlit", "plotly", "pandas", "matplotlib", "PIL", "pytest"])
exe = EXE(PYZ(a.pure), a.scripts, a.binaries, a.datas, name=NAME, icon="icon/icon.ico", version=version, console=False, upx=False)
