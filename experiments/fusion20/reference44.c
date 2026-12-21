/* Independent C reference; no model or external dependencies. */
#include <stdint.h>
#include <stdio.h>
#include <inttypes.h>

int main(void) {
    unsigned op;
    uint32_t x,y,r;
    while(scanf("%u %" SCNu32 " %" SCNu32,&op,&x,&y)==3) {
        uint32_t a=x%256u,b=y%256u;
        switch(op) {
        case 0: r=x-a+b; break;
        case 1: r=(a+b)/256u; break;
        case 2: r=(a+256u-b)/256u==0; break;
        case 3: r=a/128u; break;
        case 4: r=a>=128u ? 65536u+a-256u : a; break;
        case 5: r=x/65536u; break;
        case 6: r=x%2u; break;
        case 7: r=x/16777216u; break;
        case 8: r=(a*2u)%256u+a/128u; break;
        case 9: r=(uint16_t)x & (uint16_t)y; break;
        default: return 1;
        }
        printf("%" PRIu32 "\n",r);
    }
    return 0;
}
