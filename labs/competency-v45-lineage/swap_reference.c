/* C11 bit permutation for a stream of unsigned decimal operands. */
#include <inttypes.h>
#include <stdio.h>
int main(void) {
    uint32_t x;
    while (scanf("%" SCNu32, &x) == 1) {
        uint32_t y = 0;
        for (unsigned i = 0; i < 32; ++i)
            y |= ((x >> i) & UINT32_C(1)) << (i ^ 16u);
        printf("%" PRIu32 "\n", y);
    }
    return feof(stdin) ? 0 : 1;
}
