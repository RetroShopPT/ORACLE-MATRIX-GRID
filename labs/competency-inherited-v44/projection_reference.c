/* Independent bit-by-bit C witness, synthetic test inputs only. */
#include <stdint.h>
#include <inttypes.h>
#include <stdio.h>
int main(void) {
    unsigned op,n; uint32_t x,b;
    while (scanf("%u %u %" SCNu32 " %" SCNu32,&op,&n,&x,&b)==4) {
        if (n>28 || op>1) return 2;
        uint32_t v=0;
        if(op==0) {
            for(unsigned i=0;i<4;i++) v|=((x>>(n+i))&1u)<<i;
        } else {
            for(unsigned i=0;i<32;i++) {
                uint32_t bit=(i>=n && i<n+4)?(b>>(i-n))&1u:(x>>i)&1u;
                v|=bit<<i;
            }
        }
        printf("%" PRIu32 "\n",v);
    }
    return 0;
}
