"""Install user-only Linux desktop entries for the checked-out Studio apps."""
from pathlib import Path
import os, platform, shutil, sys
def main():
    if platform.system()!="Linux":raise SystemExit("Linux only")
    if shutil.disk_usage(Path.home()).free <25*1024**3: raise SystemExit("25 GiB reserve required")
    import tkinter
    root=Path(__file__).resolve().parent
    destination=Path.home()/".local/share/applications"
    destination.mkdir(parents=True,exist_ok=True)
    icon=root/"assets/oracle-icon.png"
    def quote(path):
        value=str(path)
        if any(c in value for c in '\n\r%'):raise ValueError("Unsupported launcher path")
        return '"'+value.replace('\\','\\\\').replace('"','\\"').replace('$','\\$').replace('`','\\`')+'"'
    entries=[("oracle-studio-community","ORACLE Studio Chat","oracle_chat.py"),("matrix-grid-studio-community","MATRIX GRID Studio","linux_grid_studio.py")]
    planned=[]
    for slug,name,script in entries:
        dest=destination/(slug+".desktop")
        content="[Desktop Entry]\nType=Application\nName="+name+"\nExec="+quote(sys.executable)+" -B "+quote(root/script)+"\nIcon="+str(icon)+"\nTerminal=false\nCategories=Development;\n"
        if dest.is_symlink() or (dest.exists() and (not dest.is_file() or dest.read_text()!=content)):
            raise SystemExit(f"Preserved existing launcher: {dest}")
        planned.append((dest,content))
    for dest,content in planned:
        if not dest.exists():
            with dest.open("x") as f:f.write(content)
            dest.chmod(0o644)
        print(dest)
if __name__=="__main__":main()
