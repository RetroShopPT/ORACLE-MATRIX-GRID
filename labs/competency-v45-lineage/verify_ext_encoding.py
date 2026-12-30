"""Optional Linux cross-assembly check with LLVM C API. Never execute the object."""
import ctypes as c
from pathlib import Path
import subprocess
import tempfile

from bench_ext_alias import controls
from ext_alias import mentions


def assemble(instructions, version):
    lib = c.CDLL(f"libLLVM-{version}.so")
    ptr, string, integer = c.c_void_p, c.c_char_p, c.c_int

    def api(name, result, *args):
        f = getattr(lib, "LLVM" + name)
        f.argtypes = args
        f.restype = result
        return f

    for suffix in ("TargetInfo", "Target", "TargetMC", "AsmPrinter", "AsmParser"):
        api("InitializeAArch64" + suffix, None)()
    triple = b"aarch64-unknown-linux-gnu"
    target, err = ptr(), string()
    if api("GetTargetFromTriple", integer, string, c.POINTER(ptr),
           c.POINTER(string))(triple, c.byref(target), c.byref(err)):
        raise RuntimeError(err.value)
    machine = api("CreateTargetMachine", ptr, ptr, string, string, string,
                  integer, integer, integer)(target, triple, b"generic", b"", 0, 0, 0)
    if not machine:
        raise RuntimeError("no target")
    module = api("ModuleCreateWithName", ptr, string)(b"check")
    try:
        body = (".text\n" + "\n".join(instructions) + "\n").encode("ascii")
        api("SetTarget", None, ptr, string)(module, triple)
        api("SetModuleInlineAsm2", None, ptr, string, c.c_size_t)(module, body, len(body))
        with tempfile.TemporaryDirectory() as folder:
            obj = Path(folder) / "check.o"
            if api("TargetMachineEmitToFile", integer, ptr, ptr, string, integer,
                   c.POINTER(string))(machine, module, bytes(obj), 1, c.byref(err)):
                raise RuntimeError(err.value)
            lines = subprocess.check_output(["readelf", "-x", ".text", str(obj)],
                                            text=True, timeout=10).splitlines()
            words = [field for line in lines if line.strip().startswith("0x")
                     for field in line[13:49].split() if len(field) == 8]
            if len(words) != len(instructions):
                raise ValueError("unexpected section length")
            return words
    finally:
        api("DisposeModule", None, ptr)(module)
        api("DisposeTargetMachine", None, ptr)(machine)


if __name__ == "__main__":
    prompts = [q for q, _ in controls()]
    for major in (17, 19):
        encoded = assemble(prompts, major)
        for i, prompt in enumerate(prompts):
            dst, src = divmod(i // 6, 31)
            word = int.from_bytes(bytes.fromhex(encoded[i]), "little")
            if i % 6 == 0 and word != (0x13003c00 | src << 5 | dst):
                raise AssertionError("unexpected SXTH encoding")
            if mentions(prompt) != (encoded[i] == encoded[i - i % 6]):
                raise AssertionError(prompt)
        print("LLVM", major, len(encoded), "verified")
