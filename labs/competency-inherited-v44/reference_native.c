/* Independent reference for the public C unsigned XOR-shift low-byte fixture. */
#include <stdint.h>
#include <inttypes.h>
#include <stdio.h>
int main(void) {
    uint32_t x; unsigned n;
    while (scanf("%" SCNu32 " %u",&x,&n)==2) {
        if (n<1 || n>12) return 2;
        uint32_t y=x^(x>>n);
        printf("%" PRIu32 "\n",y&UINT32_C(255));
    }
    return ferror(stdin)?1:0;
}
