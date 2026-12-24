#include <stdint.h>
#include <stdio.h>
#include <inttypes.h>
int main(void){
 unsigned f,n; uint32_t x,b,r; uint64_t z;
 while(scanf("%u %" SCNu32 " %" SCNu32 " %u",&f,&x,&b,&n)==4){
  if(n<1||n>12||b>65535)return 2;
  switch(f){
  case 1:r=((x&255)<<8)|((x>>8)&255);break;
  case 2:r=((x&65535)+b+1)>>16;break;
  case 3:z=(uint64_t)(x&65535)<<n;r=(uint32_t)((z|(z>>16))&65535);break;
  case 4:r=(x&~(15u<<n))|((b&15)<<n);break;
  case 5:r=(x+(b&127)-(b&128))&0xffffff;break;
  case 6:z=(uint64_t)x*(4u>>(n%3))+4u*b;if(z>UINT32_MAX)return 3;r=(uint32_t)z;break;
  case 7:r=x;for(unsigned i=0;i<n;i++)r=((r/2)^b)&65535;break;
  case 8:z=((uint64_t)x+((1u<<n)-1))/(1u<<n)*(1u<<n);if(z>UINT32_MAX)return 3;r=(uint32_t)z;break;
  case 9:r=(x-b-1)&((1u<<n)-1);break;
  case 10:r=(x&~255u)|(b&255u);break;
  default:return 1;
  }
  printf("%" PRIu32 "\n",r);
 }return 0;
}
