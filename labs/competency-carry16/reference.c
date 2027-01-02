/* Bit-serial carry witness, independently computing each full-adder stage. */
#include <stdint.h>
#include <inttypes.h>
#include <stdio.h>
int main(void){
    uint32_t x,y,cin;
    while(scanf("%"SCNu32" %"SCNu32" %"SCNu32,&x,&y,&cin)==3){
        if(cin>1)return 2;
        uint32_t a=0,b=0,lo=0,c=cin;
        for(unsigned i=0;i<16;++i){
            uint32_t xi=(x>>i)&1u,yi=(y>>i)&1u;
            a|=xi<<i;b|=yi<<i;
            uint32_t prop=xi^yi;
            lo|=(prop^c)<<i;
            c=(xi&yi)|(prop&c);
        }
        uint32_t wide=lo|(c<<16);
        printf("%"PRIu32",%"PRIu32",%"PRIu32",%"PRIu32"\n",a,b,wide,c);
    }
    return feof(stdin)?0:3;
}
