/* Independent word results in v45 OPS order, no flags. */
#include <stdint.h>
#include <stdio.h>
#include <inttypes.h>

int main(void) {
    uint32_t x, y;
    while (scanf("%" SCNu32 " %" SCNu32, &x, &y) == 2) {
        uint32_t results[] = {
            x + y, x - y, x & y, x | y, x ^ y,
            (x >> 16) | (x << 16),
            (x & 0xffffff00u) | (y & 255u),
            (x & 0xffff0000u) | (y & 65535u),
            ((x & 65535u) ^ 32768u) - 32768u,
            ~x
        };
        for (size_t i = 0; i < 10; ++i)
            printf("%" PRIu32 "%c", results[i], i == 9 ? '\n' : ' ');
    }
    return ferror(stdin) || ferror(stdout) || !feof(stdin);
}
