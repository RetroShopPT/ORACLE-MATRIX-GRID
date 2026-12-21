/* AArch64 implementation for comparison, not a production translator. */
#include <stdint.h>
#include <inttypes.h>
#include <stdio.h>
#if !defined(__aarch64__) && !defined(__arm64__)
#error ARM64 execution required
#endif
static void move_byte(uint32_t d,uint32_t s,uint32_t cc,uint32_t *r,uint32_t *f) {
    uint32_t b,n,z;
    __asm__ volatile ("bfi %w[d], %w[s], #0, #8\n\t"
                      "and %w[b], %w[s], #255\n\t"
                      "lsr %w[n], %w[b], #7\n\t"
                      "cmp %w[b], #0\n\t"
                      "cset %w[z], eq"
        : [d] "+&r"(d), [b] "=&r"(b), [n] "=&r"(n), [z] "=&r"(z)
        : [s] "r"(s) : "cc");
    *r=d;
    *f=(cc&16u)|(n<<3u)|(z<<2u);
}
int main(void) {
    uint32_t d,s,cc,r,f;
    while (scanf("%" SCNu32 " %" SCNu32 " %" SCNu32,&d,&s,&cc)==3) {
        if(cc>=32) return 2;
        move_byte(d,s,cc,&r,&f);
        printf("%" PRIu32 " %" PRIu32 "\n",r,f);
    }
    return feof(stdin)?0:3;
}
