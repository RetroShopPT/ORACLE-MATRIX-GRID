/* Reference via reconstruction of the discarded bit. No external input. */
#include <stdint.h>
#include <stdio.h>
int main(void) {
    for (uint32_t word = 0; word <= UINT16_MAX; ++word) {
        uint32_t shifted = word >> 1;
        if (putchar((int)(word - 2u * shifted) + '0') == EOF) return 1;
    }
    return fflush(stdout) == EOF;
}
