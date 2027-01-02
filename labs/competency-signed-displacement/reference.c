#include <stdint.h>
#include <stdio.h>
#include <inttypes.h>
int main(void){
 uint32_t pc,e;
 while(scanf("%" SCNu32 " %" SCNu32,&pc,&e)==2){
  int64_t d=(int64_t)(e%256u);
  if(d>=128)d-=256;
  int64_t sum=(int64_t)pc+d;
  int64_t out=sum%16777216;
  if(out<0)out+=16777216;
  printf("%" PRId64 "\n",out);
 }
 return 0;
}
