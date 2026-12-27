/* Original C11 reference for candidate fixtures, not a 68000 emulator.
 * Two unsigned 32-bit decimal operands per line; return carry of low words.
 */
#include <stdint.h>
#include <inttypes.h>
#include <stdio.h>
int main(void) {
    uint32_t a,b;
    while (scanf("%" SCNu32 " %" SCNu32,&a,&b)==2) {
        uint32_t aa=(uint16_t)a,bb=(uint16_t)b;
        printf("%u\n",(unsigned)(bb>UINT16_MAX-aa));
    }
    return feof(stdin)?0:1;
}
