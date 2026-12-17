.text
.globl _sat_arm64
.p2align 2
_sat_arm64:
    add w2,w0,w1
    cmp w2,#255
    mov w3,#255
    csel w0,w2,w3,ls
    ret
