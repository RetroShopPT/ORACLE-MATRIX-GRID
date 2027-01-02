/* Independent bit-serial witness for inclusive unsigned uint32 field extraction. */
#include <stdint.h>
#include <stdio.h>
#include <inttypes.h>
int main(void) {
    uint32_t x;
    unsigned hi, lo;
    int n;
    while ((n=scanf("%" SCNu32 " %u %u",&x,&hi,&lo)) != EOF) {
        if (n != 3 || hi>31 || lo>hi) return 2;
        uint32_t out=0;
        /* Shift in one source bit at a time (never shift by 32). */
        for (unsigned i=hi;;--i) {
            out=out*UINT32_C(2)+((x>>i)&UINT32_C(1));
            if (i==lo) break;
        }
        printf("%" PRIu32 "\n",out);
    }
    return 0;
}
