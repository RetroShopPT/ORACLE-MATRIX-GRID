"""Read-only, fail-closed wheel structure witness for an isolated Windows profile.

No fetching, installation, extraction, import, binary execution, license approval,
or promotion. The caller must separately authorize acquisition, own an immutable
local input and resource lease, and provide exact external pins. This deliberately
narrow policy may reject otherwise valid wheels (signed legacy wheels, Unicode
paths, ZIP64, non-STORED/DEFLATED members). It is not a general installer.
"""
from __future__ import annotations

import base64
import csv
import hashlib
import io
import re
import stat
import struct
import zipfile
from dataclasses import dataclass
from email.parser import BytesParser

CHUNK=1024*1024
HEX=re.compile(r"[0-9a-f]{64}")
DEVICES={"CON","PRN","AUX","NUL","CONIN$","CONOUT$"}|{f"{p}{i}" for p in ("COM","LPT") for i in range(1,10)}
HASHES={"sha256":hashlib.sha256,"sha384":hashlib.sha384,"sha512":hashlib.sha512}

class Rejected(ValueError):
    """Stable reason, never includes untrusted path or metadata contents."""

@dataclass(frozen=True)
class Limits:
    archive: int=2*1024**3
    unpacked: int=4*1024**3
    member: int=1024**3
    entries: int=50_000
    central_directory: int=16*1024**2
    metadata: int=4*1024**2
    record: int=64*1024**2

def require(test,code):
    if not test: raise Rejected(code)

def allowed_now(allowed):
    require(allowed() is True,"deferred")

def digest_stream(stream,allowed,cap,algorithm=hashlib.sha256):
    h=algorithm();count=0
    while True:
        allowed_now(allowed)
        b=stream.read(CHUNK)
        if not b: break
        count+=len(b)
        require(count<=cap,"byte_budget")
        h.update(b)
    return h.digest(),count

def archive_check(stream,pin,limits,allowed):
    require(type(pin.size) is int and 0<pin.size<=limits.archive,"archive_budget")
    require(isinstance(pin.sha256,str) and HEX.fullmatch(pin.sha256),"archive_pin")
    require(isinstance(pin.metadata_sha256,str) and HEX.fullmatch(pin.metadata_sha256),"metadata_pin")
    stream.seek(0)
    digest,n=digest_stream(stream,allowed,pin.size)
    require(n==pin.size and digest.hex()==pin.sha256,"archive_digest")
    stream.seek(0)

def norm_name(s):
    return re.sub(r"[-_.]+","-",s).lower()

def central_budget(stream,pin,limits,allowed):
    """Bound allocation before ZipFile parses its central directory.

    Only ordinary single-disk ZIP (no ZIP64, concatenation or trailing bytes).
    Do not infer this bound from an already allocated infolist.
    """
    allowed_now(allowed)
    tail_size=min(pin.size,65557)
    stream.seek(pin.size-tail_size)
    tail=stream.read(tail_size)
    marker=tail.rfind(b"PK\x05\x06")
    require(marker>=0 and marker+22<=len(tail),"eocd")
    signature,disk,central_disk,n_disk,n_total,size,offset,comment=struct.unpack_from("<4s4H2LH",tail,marker)
    require(signature==b"PK\x05\x06" and marker+22+comment==len(tail),"eocd")
    require(disk==central_disk==0 and n_disk==n_total and
            0<n_total<65535 and n_total<=limits.entries and
            size<0xffffffff and offset<0xffffffff,"zip64_or_multidisk_or_entry_budget")
    require(size<=limits.central_directory and offset+size==pin.size-tail_size+marker,
            "central_directory_budget_or_layout")
    stream.seek(0)
    return n_total

def pin_layout(pin):
    require(isinstance(pin.filename,str) and pin.filename.endswith(".whl"),"filename")
    pieces=pin.filename[:-4].split("-")
    require(len(pieces) in (5,6),"filename")
    dist,version=pieces[:2]
    require(re.fullmatch(r"[A-Za-z0-9_]+",dist) and re.fullmatch(r"[A-Za-z0-9._+!]+",version),"filename")
    require(norm_name(dist)==pin.name and version==pin.version,"pin_identity")
    if len(pieces)==6:
        require(re.fullmatch(r"[0-9][A-Za-z0-9_]*",pieces[2]),"build_tag")
    parts=[p.split(".") for p in pieces[-3:]]
    require(all(re.fullmatch(r"[A-Za-z0-9_]+",v) for group in parts for v in group),"filename_tag")
    require(all(len(group)==len(set(group)) for group in parts),"filename_tag")
    require(len(parts[0])*len(parts[1])*len(parts[2])<=256,"tag_budget")
    return f"{dist}-{version}.dist-info",{f"{a}-{b}-{c}" for a in parts[0] for b in parts[1] for c in parts[2]}

def path_parts(path):
    require(isinstance(path,str) and 0<len(path)<=1024 and all(32<=ord(c)<=126 for c in path),"path_chars")
    require(not any(c in path for c in '\\<>:"|?*'),"path_chars")
    components=path.split("/")
    require(len(components)<=64,"path_depth")
    for p in components:
        require(p not in ("",".","..") and len(p)<=240 and not p.endswith((" ",".")),"path_component")
        require(p.split(".",1)[0].rstrip(" ").upper() not in DEVICES,"windows_device")
    return tuple(components)

def inventory(z,dist,limits,allowed):
    infos=z.infolist()
    require(0<len(infos)<=limits.entries,"entry_budget")
    names={}; nodes={}; explicit=set(); total=0
    for i in infos:
        allowed_now(allowed)
        # zipfile truncates filenames on NUL; reject before canonicalization.
        require(i.filename==i.orig_filename,"path_truncated")
        directory=i.is_dir();name=i.filename[:-1] if directory else i.filename
        parts=path_parts(name)
        require(name not in explicit,"duplicate_member")
        explicit.add(name)
        require(not i.flag_bits & 1,"encrypted_member")
        require(i.compress_type in (zipfile.ZIP_STORED,zipfile.ZIP_DEFLATED),"compression")
        mode=(i.external_attr>>16)&0xffff
        kind=stat.S_IFMT(mode)
        require(kind in (0,stat.S_IFDIR if directory else stat.S_IFREG) and not i.external_attr & 0x400,"special_member")
        require(0<=i.file_size<=limits.member,"member_budget")
        total+=i.file_size
        require(total<=limits.unpacked,"unpacked_budget")
        # No aliases at *any* path component, no file/directory conflicts.
        for n in range(1,len(parts)+1):
            original="/".join(parts[:n]);key=original.casefold()
            is_dir=n<len(parts) or directory
            previous=nodes.setdefault(key,(original,is_dir))
            require(previous==(original,is_dir),"path_collision")
        if parts[0].lower().endswith(".dist-info"):
            require(parts[0]==dist,"foreign_dist_info")
        if directory:
            require(i.file_size==0,"directory_payload")
        else:
            require(not (name in (dist+"/RECORD.jws",dist+"/RECORD.p7s")),"legacy_signature_unsupported")
            names[name]=i
    return names,total

def bounded_read(z,info,limit,allowed):
    require(info.file_size<=limit,"control_file_budget")
    with z.open(info) as f:
        chunks=[];size=0
        while True:
            allowed_now(allowed)
            b=f.read(CHUNK)
            if not b: break
            size+=len(b)
            require(size<=limit,"control_file_budget")
            chunks.append(b)
        require(size==info.file_size,"control_file_size")
    return b"".join(chunks)

def headers(raw):
    require(b"\x00" not in raw,"metadata_nul")
    try: raw.decode("utf-8",errors="strict")
    except UnicodeError as exc: raise Rejected("metadata_encoding") from exc
    m=BytesParser().parsebytes(raw,headersonly=True)
    require(not m.defects,"metadata_parse")
    return m

def one(m,name):
    values=m.get_all(name,[])
    require(len(values)==1 and isinstance(values[0],str),"header_cardinality")
    return values[0]

def metadata_contract(raw,wheel,pin,dist,tags,names):
    require(hashlib.sha256(raw).hexdigest()==pin.metadata_sha256,"metadata_digest")
    m=headers(raw);w=headers(wheel)
    require(norm_name(one(m,"Name"))==pin.name and one(m,"Version")==pin.version,"metadata_identity")
    version=one(m,"Metadata-Version")
    require(re.fullmatch(r"[0-9]+\.[0-9]+",version),"metadata_version")
    mv=tuple(map(int,version.split(".")))
    require((1,0)<=mv<=(2,5),"metadata_version_unsupported")
    require(one(w,"Wheel-Version")=="1.0","wheel_version")
    require(one(w,"Root-Is-Purelib") in ("true","false"),"wheel_purelib")
    actual=w.get_all("Tag",[])
    require(len(actual)==len(set(actual)) and set(actual)==tags,"wheel_tags")
    licenses=m.get_all("License-File",[])
    require(len(licenses)==len(set(licenses)),"duplicate_license_file")
    # PEP 639 applies to Metadata >=2.4. Legacy declarations are not clearances.
    if mv>=(2,4):
        for p in licenses:
            path_parts(p)
            require(dist+"/licenses/"+p in names,"license_file_missing")
        require(len(m.get_all("License-Expression",[]))<=1,"license_expression_cardinality")
        status="declared_paths_present" if licenses else "no_declared_license_files"
    else:
        status="legacy_review_required"
    return status,len(licenses)

def decode_hash(s):
    pieces=s.split("=")
    require(len(pieces)==2 and pieces[0] in HASHES,"record_hash_algorithm")
    algo,encoded=pieces
    require(re.fullmatch(r"[A-Za-z0-9_-]+",encoded),"record_hash_encoding")
    try: raw=base64.b64decode(encoded+"="*((-len(encoded))%4),altchars=b"-_",validate=True)
    except ValueError as exc: raise Rejected("record_hash_encoding") from exc
    require(len(raw)==HASHES[algo]().digest_size and
            base64.urlsafe_b64encode(raw).decode().rstrip("=")==encoded,"record_hash_encoding")
    return algo,raw

def parse_record(raw,record_name,names,allowed):
    try: text=raw.decode("utf-8",errors="strict")
    except UnicodeError as exc: raise Rejected("record_encoding") from exc
    rows={}
    try:
        for row in csv.reader(io.StringIO(text,newline=""),strict=True):
            allowed_now(allowed)
            require(len(row)==3,"record_columns")
            path,digest,size=row
            path_parts(path)
            require(path in names and path not in rows,"record_duplicate_or_extra")
            if path==record_name:
                require(digest==size=="","record_self")
                rows[path]=None
            else:
                require(re.fullmatch(r"0|[1-9][0-9]{0,15}",size),"record_size")
                require(int(size)==names[path].file_size,"record_size")
                rows[path]=decode_hash(digest)
    except csv.Error as exc: raise Rejected("record_csv") from exc
    require(set(rows)==set(names),"record_coverage")
    return rows

def inspect(stream,pin,allowed,limits=Limits()):
    """Verify locked *bytes* only; never returns authorization to acquire/install."""
    archive_check(stream,pin,limits,allowed)
    dist,tags=pin_layout(pin)
    expected_entries=central_budget(stream,pin,limits,allowed)
    try:
        with zipfile.ZipFile(stream) as z:
            require(len(z.infolist())==expected_entries,"central_directory_count")
            names,total=inventory(z,dist,limits,allowed)
            meta,wheel,record=(dist+"/"+n for n in ("METADATA","WHEEL","RECORD"))
            require(all(n in names for n in (meta,wheel,record)),"control_file_missing")
            status,license_count=metadata_contract(bounded_read(z,names[meta],limits.metadata,allowed),
                 bounded_read(z,names[wheel],limits.metadata,allowed),pin,dist,tags,names)
            rows=parse_record(bounded_read(z,names[record],limits.record,allowed),record,names,allowed)
            physical_bytes=0
            for name in sorted(names):
                if name==record: continue
                algo,expected=rows[name]
                with z.open(names[name]) as f:
                    digest,size=digest_stream(f,allowed,names[name].file_size,HASHES[algo])
                require(size==names[name].file_size and digest==expected,"record_content")
                physical_bytes+=size
            natives=sorted(n for n in names if n.lower().endswith((".dll",".pyd",".exe",".so",".dylib")))
    except (zipfile.BadZipFile,RuntimeError,NotImplementedError,EOFError,OSError) as exc:
        raise Rejected("archive_read") from exc
    # Re-bind to the external pin on the same stream; caller's exclusive immutable
    # staging ownership is still required (not an OS locking implementation).
    archive_check(stream,pin,limits,allowed)
    return {"structure_verified":True,"archive_sha256":pin.sha256,"files":len(names),
            "record_verified_files":len(names)-1,"record_verified_bytes":physical_bytes,
            "unpacked_bytes":total,"native_named_members":natives,
            "license_declarations":license_count,"license_path_status":status,
            "license_approval":False,"build_provenance_verified":False,
            "wheel_download_authorized":False,"installation_authorized":False,"executed":False}
