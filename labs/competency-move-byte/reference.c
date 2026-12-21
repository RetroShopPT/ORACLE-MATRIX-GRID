/* Independent arithmetic reference for MOVE.B D1,D0 (68000 register direct). */
#include <stdint.h>
#include <inttypes.h>
#include <stdio.h>
int main(void) {
    uint32_t d,s,cc;
    while (scanf("%" SCNu32 " %" SCNu32 " %" SCNu32,&d,&s,&cc)==3) {
        if (cc>=32) return 2;
        uint32_t b=s%256u;
        uint32_t result=(d/256u)*256u+b;
        uint32_t flags=(cc/16u)*16u+(b>=128u?8u:0u)+(b==0u?4u:0u);
        printf("%" PRIu32 " %" PRIu32 "\n",result,flags);
    }
    return feof(stdin)?0:3;
}
