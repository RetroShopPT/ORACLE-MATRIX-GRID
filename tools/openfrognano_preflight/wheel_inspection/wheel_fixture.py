"""Original, non-executable synthetic wheel archive fixtures; no upstream code."""
import base64, csv, hashlib, io, warnings, zipfile
from dataclasses import dataclass

DIST = "demo_pkg-1.0.dist-info"
FILENAME = "demo_pkg-1.0-py3-none-any.whl"
METADATA = b"Metadata-Version: 2.4\nName: demo-pkg\nVersion: 1.0\nLicense-Expression: MIT\nLicense-File: COPYING\n\n"
WHEEL = b"Wheel-Version: 1.0\nRoot-Is-Purelib: true\nTag: py3-none-any\n\n"
RECORD = DIST + "/RECORD"
META = DIST + "/METADATA"
LICENSE = DIST + "/licenses/COPYING"
DATA = "demo_pkg/sample.txt"

@dataclass(frozen=True)
class Pin:
    name: str
    version: str
    filename: str
    size: int
    sha256: str
    metadata_sha256: str

def sha(b): return hashlib.sha256(b).hexdigest()

def record_row(path, data):
    return [path, "sha256="+base64.urlsafe_b64encode(hashlib.sha256(data).digest()).decode().rstrip("="),str(len(data))]

def make(case):
    files={META:METADATA,DIST+"/WHEEL":WHEEL,LICENSE:b"original synthetic notice\n",
           DATA:b"test payload\n"}
    if case=="valid_native": files["demo_pkg/placeholder.dll"]=b"not an executable; opaque fixture"
    if case=="valid_legacy_metadata":
        files[META]=b"Metadata-Version: 2.1\nName: demo-pkg\nVersion: 1.0\nLicense: MIT\n\n"
        del files[LICENSE]
    if case=="wrong_identity": files[META]=METADATA.replace(b"demo-pkg",b"other-pkg")
    if case=="duplicate_name_header": files[META]=METADATA.replace(b"Name: demo-pkg\n",b"Name: demo-pkg\nName: other\n")
    if case=="missing_license": del files[LICENSE]
    if case=="unsafe_license": files[META]=METADATA.replace(b"COPYING",b"../COPYING")
    if case=="duplicate_license": files[META]=METADATA.replace(b"License-File: COPYING\n",b"License-File: COPYING\nLicense-File: COPYING\n")
    if case=="wrong_tag": files[DIST+"/WHEEL"]=WHEEL.replace(b"py3-none-any",b"cp312-cp312-win_amd64")
    if case=="wrong_wheel_version": files[DIST+"/WHEEL"]=WHEEL.replace(b"1.0",b"2.0")
    if case=="duplicate_wheel_version": files[DIST+"/WHEEL"]=WHEEL.replace(b"Wheel-Version: 1.0",b"Wheel-Version: 1.0\nWheel-Version: 2.0")
    if case=="foreign_dist_info": files["other-1.0.dist-info/METADATA"]=METADATA
    if case=="missing_wheel": del files[DIST+"/WHEEL"]
    extra={"traversal":"../outside","absolute":"/outside","drive":"C:/outside","backslash":"demo_pkg\\alias",
           "ads":"demo_pkg/a:stream","device":"demo_pkg/CON.txt","device_space":"demo_pkg/CON .txt","trailing_dot":"demo_pkg/a.",
           "trailing_space":"demo_pkg/a ","case_collision":"DEMO_PKG/sample.txt",
           "dir_case_collision":"DEMO_PKG/other.txt","file_dir_collision":"demo_pkg/sample.txt/child",
           "dot_component":"demo_pkg/./other","double_slash":"demo_pkg//other","control":"demo_pkg/\tname",
           "signature":DIST+"/RECORD.jws","non_ascii":"demo_pkg/é.txt",
           "unsupported_compression":"demo_pkg/bzip2.txt","symlink":"demo_pkg/link",
           "oversize_entry":"demo_pkg/big","late_unlisted":"demo_pkg/unlisted"}
    if case in extra: files[extra[case]]=b"x"*4096 if case=="oversize_entry" else b"fixture"
    rows=[record_row(k,v) for k,v in files.items()]+[[RECORD,"",""]]
    if case in ("valid_sha384","valid_sha512"):
        algo=case[6:]
        rows=[[path,algo+"="+base64.urlsafe_b64encode(hashlib.new(algo,data).digest()).decode().rstrip("="),str(len(data))] for path,data in files.items()]+[[RECORD,"",""]]
    if case=="missing_record_row": rows=[row for row in rows if row[0]!=DATA]
    if case=="extra_record_row": rows.append(record_row("absent",b"x"))
    if case=="duplicate_record_row": rows.append(rows[0][:])
    if case=="weak_hash": rows[3][1]="md5="+base64.urlsafe_b64encode(hashlib.md5(files[DATA]).digest()).decode().rstrip("=")
    if case=="bad_digest": rows[3][1]="sha256="+"A"*43
    if case=="bad_size": rows[3][2]="0"
    if case=="self_hash": rows[-1][1]="sha256="+"A"*43
    if case=="blank_hash": rows[3][1]=""
    if case=="noncanonical_size": rows[3][2]="000"+rows[3][2]
    if case=="malformed_record": rows.append(["only-two","fields"])
    if case=="late_unlisted": rows=[row for row in rows if row[0]!=extra[case]]
    if case=="record_path_collision": rows.append(record_row("DEMO_PKG/sample.txt",files[DATA]))
    record=io.StringIO(newline="")
    csv.writer(record,lineterminator="\n").writerows(rows)
    files[RECORD]=record.getvalue().encode()
    if case=="missing_record": del files[RECORD]
    if case=="changed_after_record": files[DATA]=b"altered payload\n"
    buf=io.BytesIO()
    with zipfile.ZipFile(buf,"w",compression=zipfile.ZIP_DEFLATED) as z:
        for path,data in files.items():
            zi=zipfile.ZipInfo(path)
            zi.compress_type=zipfile.ZIP_DEFLATED
            zi.create_system=3
            zi.external_attr=(0o120777 if case=="symlink" and path==extra[case] else 0o100644)<<16
            if case=="unsupported_compression" and path==extra[case]: zi.compress_type=zipfile.ZIP_BZIP2
            z.writestr(zi,data)
        if case=="duplicate_member":
            with warnings.catch_warnings():
                warnings.simplefilter("ignore",UserWarning)
                z.writestr(DATA,files[DATA])
    data=buf.getvalue()
    pin=Pin("demo-pkg","1.0",FILENAME,len(data),sha(data),sha(files[META]))
    if case=="wrong_archive_pin": pin=Pin(pin.name,pin.version,pin.filename,pin.size,"0"*64,pin.metadata_sha256)
    if case=="wrong_metadata_pin": pin=Pin(pin.name,pin.version,pin.filename,pin.size,pin.sha256,"0"*64)
    return data,pin

VALID=("valid","valid_native","valid_legacy_metadata","valid_sha384","valid_sha512")
INVALID=("wrong_identity","duplicate_name_header","missing_license","unsafe_license","duplicate_license",
         "wrong_tag","wrong_wheel_version","duplicate_wheel_version","foreign_dist_info","missing_wheel",
         "traversal","absolute","drive","backslash","ads","device","device_space","trailing_dot","trailing_space",
         "case_collision","dir_case_collision","file_dir_collision","dot_component","double_slash","control",
         "signature","non_ascii","unsupported_compression","symlink","oversize_entry","late_unlisted",
         "missing_record_row","extra_record_row","duplicate_record_row","weak_hash","bad_digest","bad_size",
         "self_hash","blank_hash","noncanonical_size","malformed_record","record_path_collision","missing_record",
         "changed_after_record","duplicate_member","wrong_archive_pin","wrong_metadata_pin")
