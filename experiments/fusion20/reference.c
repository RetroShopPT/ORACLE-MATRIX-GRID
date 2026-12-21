#include <stdint.h>
#include <stdio.h>
#include <inttypes.h>
int main(void){
    uint32_t x,y,r;
    unsigned op;
    while(scanf("%u %" SCNu32 " %" SCNu32,&op,&x,&y)==3){
        switch(op){
          case 0:r=x+y;break;
          case 1:r=x-y;break;
          case 2:r=x&y;break;
          case 3:r=x|y;break;
          case 4:r=x^y;break;
          case 5:r=x/65536+x*65536;break;
          case 6:r=x-x%256+y%256;break;
          case 7:r=x-x%65536+y%65536;break;
          case 8:r=x%65536;if(r>=32768)r-=65536;break;
          case 9:r=UINT32_MAX-x;break;
          default:return 1;
        }
        printf("%" PRIu32 "\n",r);
    }
    return 0;
}
