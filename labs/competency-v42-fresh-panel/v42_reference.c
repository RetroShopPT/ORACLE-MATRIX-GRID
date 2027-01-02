/* Independent integer oracle for the ten shared v42 numerical families. */
#include <stdint.h>
#include <stdio.h>
#include <inttypes.h>
int main(void) {
    unsigned f,n; uint32_t x,b;
    while (scanf("%u %" SCNu32 " %" SCNu32 " %u",&f,&x,&b,&n)==4) {
        if(f>=10 || n<1 || n>12 || x>=1000000 || b>=65536) return 2;
        uint32_t y=0,d=UINT32_C(1)<<n,lo=x%65536;
        switch(f) {
        case 0: y=x/d%16; break;
        case 1: y=256*(lo%256)+lo/256; break;
        case 2: y=(lo+b+1)/65536; break;
        case 3: {uint32_t t=lo; for(unsigned i=0;i<n;++i)t=(t*2)%65536+t/32768;y=t;break;}
        case 4: y=x-x/d%16*d+b%16*d; break;
        case 5: y=(uint32_t)((int64_t)x+(b%256<128?(int64_t)(b%256):(int64_t)(b%256)-256)+16777216)%16777216; break;
        case 6: y=x*4/(1u<<(n%3))+4*b; break;
        case 7: y=x; for(unsigned i=0;i<n;++i)y=(y/2^b)%65536; break;
        case 8: y=x/d*d+(x%d?d:0); break;
        case 9: y=(x%d+d-b%d-1)%d; break;
        }
        printf("%" PRIu32 "\n",y);
    }
    return feof(stdin)?0:3;
}
