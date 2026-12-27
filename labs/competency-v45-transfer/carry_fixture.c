/* Original public synthetic fixture: unsigned carry in low 16-bit ADD.W.
 * Not a model holdout, training corpus, emulator or full CCR oracle. */
#include <stdint.h>
#include <inttypes.h>
#include <stdio.h>
int main(void) {
    const uint32_t lows[] = {0, 1, 0x7fff, 0x8000, 0xfffe, 0xffff};
    const uint32_t high[] = {0, UINT32_C(0x12340000), UINT32_C(0xffff0000)};
    for (unsigned i=0;i<6;i++) for(unsigned j=0;j<6;j++)
        for(unsigned k=0;k<3;k++) for(unsigned l=0;l<3;l++) {
            uint32_t a=high[k]|lows[i], b=high[l]|lows[j];
            unsigned carry=((uint32_t)(uint16_t)a+(uint32_t)(uint16_t)b)>UINT16_MAX;
            printf("%" PRIu32 " %" PRIu32 " %u\n",a,b,carry);
        }
    return 0;
}
