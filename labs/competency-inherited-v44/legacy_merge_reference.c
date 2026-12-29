/* Bit-serial witness for unsigned 32-bit replacement of a four-bit field. */
#include <stdint.h>
#include <stdio.h>
#include <inttypes.h>

int main(void) {
    uint32_t x,b;
    unsigned lo;
    int n;
    while ((n=scanf("%" SCNu32 " %" SCNu32 " %u",&x,&b,&lo)) != EOF) {
        if (n != 3 || lo>28) return 2;
        uint32_t result=0;
        for (unsigned i=0;i<32;++i) {
            uint32_t bit;
            if (i>=lo && i<lo+4) bit=(b>>(i-lo))&UINT32_C(1);
            else bit=(x>>i)&UINT32_C(1);
            result |= bit<<i;
        }
        printf("%" PRIu32 "\n",result);
    }
    return 0;
}
