/* Bit-serial independent reference for synthetic unsigned carry16 with C-in=1. */
#include <stdint.h>
#include <stdio.h>
#include <inttypes.h>
int main(void) {
    uint32_t a,b;
    int n;
    while ((n=scanf("%" SCNu32 " %" SCNu32,&a,&b)) != EOF) {
        if (n != 2 || a>65535 || b>65535) return 2;
        unsigned c=1;
        for (unsigned i=0;i<16;++i) {
            unsigned ones=(a&1u)+(b&1u)+c;
            c=ones>=2;
            a >>= 1; b >>= 1;
        }
        printf("%u\n",c);
    }
    return 0;
}
