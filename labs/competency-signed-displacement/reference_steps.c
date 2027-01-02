/* Independent integer reference. No use of native signed-byte casts. */
#include <stdint.h>
#include <stdio.h>
#include <inttypes.h>
#ifdef _MSC_VER
#define READ_NUMBERS scanf_s
#else
#define READ_NUMBERS scanf
#endif
int main(void) {
    uint32_t pc,e;
    while (READ_NUMBERS("%" SCNu32 " %" SCNu32, &pc, &e) == 2) {
        uint32_t b = e & UINT32_C(255);
        int64_t d = (b & 128u) ? -(int64_t)(256u-b) : (int64_t)b;
        int64_t sum = (int64_t)pc + d;
        uint64_t wrapped = (uint64_t)sum & UINT64_C(0xffffff);
        printf("%" PRIu32 ",%" PRId64 ",%" PRId64 ",%" PRIu64 "\n", b,d,sum,wrapped);
    }
    return 0;
}
