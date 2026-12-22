/* Independent unsigned C reference; AArch64 instruction witness where native. */
#include <stdint.h>
#include <inttypes.h>
#include <stdio.h>
int main(void) {
    uint32_t x,y;
    while (scanf("%" SCNu32 " %" SCNu32,&x,&y)==2) {
        uint32_t a=(uint32_t)((uint64_t)x+(uint64_t)y);
        uint32_t b=a^y;
#if defined(__aarch64__)
        uint32_t aa,bb;
        __asm__ volatile("add %w0, %w1, %w2" : "=r"(aa) : "r"(x),"r"(y));
        __asm__ volatile("eor %w0, %w1, %w2" : "=r"(bb) : "r"(aa),"r"(y));
        if (aa!=a || bb!=b) return 2;
#endif
        printf("%" PRIu32 " %" PRIu32 "\n",a,b);
    }
    return ferror(stdin)?3:0;
}
