/* Synthetic EXT.L destination reference. Standard C11, no signed shifts. */
#include <stdint.h>
#include <stdio.h>
#include <inttypes.h>

int main(void) {
    for (uint32_t word = 0; word < 65536u; ++word) {
        int32_t signed_word = word < 32768u ? (int32_t)word : (int32_t)word - 65536;
        uint32_t result = (uint32_t)signed_word;
        if (printf("%" PRIu32 "\n", result) < 0) return 1;
    }
    return fflush(stdout) == EOF;
}
