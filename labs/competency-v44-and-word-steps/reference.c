/* Independent bit-by-bit reference, unsigned uint32_t, no model. */
#include <stdint.h>
#include <stdio.h>
#include <inttypes.h>
int main(void) {
 uint32_t x,y;
 while(scanf("%" SCNu32 " %" SCNu32,&x,&y)==2) {
  uint32_t r=0;
  for(unsigned i=0;i<16;++i)
    if (((x>>i)%2)==1 && ((y>>i)%2)==1) r+=UINT32_C(1)<<i;
  printf("%" PRIu32 "\n",r);
 }
 return 0;
}
