/* Optional real AArch64 backend for the same lowering. On other hosts a
 * portable uint64 model is exercised, NOT native ARM execution. No I/O. */
#include <stdint.h>
#include <limits.h>

#if !defined(__aarch64__) || !(defined(__GNUC__) || defined(__clang__))
static int64_t signed32(uint32_t v) {
    return (v & UINT32_C(0x80000000)) ? (int64_t)v - INT64_C(4294967296) : (int64_t)v;
}
#endif

int arm64_native_available(void) {
#if defined(__aarch64__) && (defined(__GNUC__) || defined(__clang__))
    return 1;
#else
    return 0;
#endif
}

/* Test ABI: UINT64_MAX denotes invalid inputs (not an encoded result). */
uint64_t arm64_lowered(unsigned sub, unsigned width, uint32_t src, uint32_t dst,
                       unsigned x, unsigned z) {
    if ((width!=8 && width!=16 && width!=32) || sub>1 || x>1 || z>1) return UINT64_MAX;
    if (width<32 && (src >= (UINT32_C(1)<<width) || dst >= (UINT32_C(1)<<width))) return UINT64_MAX;
    unsigned shift=32-width, cin=sub ? 1-x : x;
    uint32_t a=src<<shift, b=dst<<shift, raw;
    if (!sub) b |= (UINT32_C(1)<<shift)-1;
    unsigned n,c,v;
#if defined(__aarch64__) && (defined(__GNUC__) || defined(__clang__))
    uint64_t nzcv;
    /* CMP cin,1 sets C to cin (cin is binary). SETF not required.
       Early-clobber protects the result against overlapping inputs. */
    if (sub)
        __asm__ volatile("cmp %w[cin], #1\n\tsbcs %w[r], %w[b], %w[a]\n\tmrs %[f], nzcv"
            : [r] "=&r"(raw), [f] "=r"(nzcv)
            : [cin] "r"(cin), [b] "r"(b), [a] "r"(a) : "cc");
    else
        __asm__ volatile("cmp %w[cin], #1\n\tadcs %w[r], %w[b], %w[a]\n\tmrs %[f], nzcv"
            : [r] "=&r"(raw), [f] "=r"(nzcv)
            : [cin] "r"(cin), [b] "r"(b), [a] "r"(a) : "cc");
    n=(unsigned)((nzcv>>31)&1); c=(unsigned)((nzcv>>29)&1); v=(unsigned)((nzcv>>28)&1);
#else
    uint64_t sum;
    int64_t s;
    if (sub) {
        uint64_t rhs=(uint64_t)a + (1-cin);
        sum=(uint64_t)b-rhs; c=(uint64_t)b>=rhs;
        s=signed32(b)-signed32(a)-(1-cin);
    } else {
        sum=(uint64_t)b+a+cin; c=sum>UINT32_MAX;
        s=signed32(b)+signed32(a)+cin;
    }
    raw=(uint32_t)sum; n=raw>>31; v=(s<INT32_MIN || s>INT32_MAX);
#endif
    uint32_t r=raw>>shift;
    unsigned m68k_c=sub ? 1-c : c;
    unsigned flags=(m68k_c<<4)|(n<<3)|((z && r==0)<<2)|(v<<1)|m68k_c;
    return ((uint64_t)flags<<32)|r;
}
