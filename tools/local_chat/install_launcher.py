"""Create a separate Finder launcher; never replace the stable Studio."""
import pathlib, plistlib, shlex, shutil, subprocess, sys, tempfile
p=pathlib.Path
target=p.home()/"Applications"/"ORACLE Studio Chat Community.app"
script=p(__file__).resolve().with_name("oracle_chat.py")
if target.exists() or target.is_symlink():raise SystemExit("Existing launcher preserved")
if not script.is_file():raise SystemExit("Chat source missing")
if shutil.disk_usage(target.parent).free<25*1024**3:raise SystemExit("25 GiB minimum")
with tempfile.TemporaryDirectory(prefix="oracle-chat-",dir=target.parent) as temp:
    app=p(temp)/target.name
    exe=app/"Contents"/"MacOS"/"ORACLELocalChat";exe.parent.mkdir(parents=True)
    exe.write_text("#!/bin/sh\nexec "+shlex.quote(sys.executable)+" -B "+shlex.quote(str(script))+' "$@"\n')
    exe.chmod(0o755)
    resources=app/"Contents"/"Resources"; resources.mkdir()
    shutil.copyfile(script.parent/"assets"/"OracleStudio.icns",resources/"OracleStudio.icns")
    with (app/"Contents"/"Info.plist").open("wb") as f:
        plistlib.dump({"CFBundleExecutable":exe.name,"CFBundleIdentifier":"org.oraclegrid.community.studiochat","CFBundleName":"ORACLE Studio Chat","CFBundleDisplayName":"ORACLE Studio Chat","CFBundleVersion":"2","CFBundleShortVersionString":"0.1.2","CFBundleIconFile":"OracleStudio.icns","CFBundlePackageType":"APPL","NSHighResolutionCapable":True},f)
    subprocess.run(["/usr/bin/codesign","--force","--sign","-",str(app)],check=True)
    subprocess.run(["/usr/bin/codesign","--verify","--strict",str(app)],check=True)
    subprocess.run([str(exe),"--self-check"],check=True,timeout=25)
    app.rename(target)
print("Created:",target)
