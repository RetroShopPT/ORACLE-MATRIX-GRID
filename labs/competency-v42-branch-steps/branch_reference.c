/* Independent reference for supplied-PC arithmetic, NOT an instruction execution oracle. */
#include <inttypes.h>
#include <stdio.h>
#include <stdint.h>
int main(void) {
    uint32_t pc, raw;
    while (scanf("%" SCNu32 " %" SCNu32, &pc, &raw) == 2) {
        if(pc >= UINT32_C(16777216)) return 2;
        uint32_t low = raw % 256;
        int64_t result = (int64_t)pc + (low >= 128 ? (int64_t)low - 256 : low);
        if(result < 0) result += 16777216;
        if(result >= 16777216) result -= 16777216;
        printf("%" PRIu32 "\n", (uint32_t)result);
    }
    return feof(stdin) ? 0 : 3;
}
