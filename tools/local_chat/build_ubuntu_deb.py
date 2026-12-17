"""Portable Debian package builder, no root or dpkg required."""
import argparse,io,pathlib,tarfile
P=pathlib.Path
def tar(entries):
    buf=io.BytesIO()
    with tarfile.open(fileobj=buf,mode="w:gz",format=tarfile.GNU_FORMAT) as t:
        for path,data,mode in entries:
            i=tarfile.TarInfo(path);i.size=len(data);i.mode=mode;i.uid=i.gid=0;i.uname=i.gname="root";i.mtime=0;t.addfile(i,io.BytesIO(data))
    return buf.getvalue()
def ar(entries):
    out=bytearray(b"!<arch>\n")
    for n,d in entries:
        header=f"{n+'/':<16}{0:<12}{0:<6}{0:<6}{'100644':<8}{len(d):<10}`\n".encode()
        assert len(header)==60
        out+=header+d+(b"\n" if len(d)%2 else b"")
    return bytes(out)
def build(payload,output,version):
    here=P(__file__).resolve().parent
    if output.exists():raise FileExistsError(output)
    root="usr/share/oracle-ubuntu-installer"
    data=[]
    for n in ("ORACLE-MATRIX-GRID.bundle","install-ubuntu.sh","LEIA-ME-PRIMEIRO.md","SHA256SUMS"):
        data.append((root+"/payload/"+n,(payload/n).read_bytes(),0o755 if n.endswith(".sh") else 0o644))
    data += [(root+"/ubuntu_installer_gui.py",(here/"ubuntu_installer_gui.py").read_bytes(),0o644),
             (root+"/oracle-icon-128.png",(here/"assets/oracle-icon-128.png").read_bytes(),0o644),
             ("usr/bin/oracle-ubuntu-installer",b"#!/bin/sh\nexec /usr/bin/python3 -B /usr/share/oracle-ubuntu-installer/ubuntu_installer_gui.py \"$@\"\n",0o755),
             ("usr/share/applications/oracle-ubuntu-installer.desktop",b"[Desktop Entry]\nType=Application\nName=ORACLE Setup Studio\nExec=oracle-ubuntu-installer\nIcon=/usr/share/oracle-ubuntu-installer/oracle-icon-128.png\nTerminal=false\nCategories=Development;System;\n",0o644)]
    control=f"Package: oracle-ubuntu-installer\nVersion: {version}\nArchitecture: all\nMaintainer: ORACLE Community\nDepends: python3, python3-tk, git, bash, curl, ca-certificates, sudo\nRecommends: x-terminal-emulator\nSection: utils\nPriority: optional\nDescription: ORACLE Setup Studio for Ubuntu\n Graphical frontend for the portable ORACLE MATRIX GRID installer.\n"
    output.write_bytes(ar([("debian-binary",b"2.0\n"),("control.tar.gz",tar([("control",control.encode(),0o644)])),("data.tar.gz",tar(data))]))
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("payload",type=P);p.add_argument("output",type=P);p.add_argument("--version",required=True);a=p.parse_args();build(a.payload,a.output,a.version)
