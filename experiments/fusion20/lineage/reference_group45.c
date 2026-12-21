/* Independent C11 reference for ten result-only M68K/ARM64 mappings;
 * finite input checks, not an instruction emulator or proof of all inputs. */
#include <stdint.h>
#include <inttypes.h>
#include <stdio.h>
static uint32_t m68k(unsigned i,uint32_t x,uint32_t y){
    switch(i){
      case 0:return x+y;
      case 1:return x-y;
      case 2:return x&y;
      case 3:return x|y;
      case 4:return x^y;
      case 5:return (x%UINT32_C(65536))*UINT32_C(65536)+x/UINT32_C(65536);
      case 6:return x-x%256+y%256;
      case 7:return x-x%65536+y%65536;
      case 8:return (x%65536>=32768)?(UINT32_C(0xffff0000)+x%65536):x%65536;
      case 9:return UINT32_MAX-x;
      default:return 0;
    }
}
static uint32_t arm64(unsigned i,uint32_t w0,uint32_t w1){
    switch(i){
      case 0:return w0+w1;
      case 1:return w0+(~w1)+1U;
      case 2:return w0&w1;
      case 3:return ~(~w0&~w1);
      case 4:return (w0&~w1)|(~w0&w1);
      case 5:return (w0>>16)|(w0<<16);
      case 6:return (w0&UINT32_C(0xffffff00))|(w1&255U);
      case 7:return (w0&UINT32_C(0xffff0000))|(w1&65535U);
      case 8:return (w0&32768U)?(w0|UINT32_C(0xffff0000)):(w0&65535U);
      case 9:return ~w0;
      default:return 0;
    }
}
int main(void){
    uint32_t x,y;
    while(scanf("%" SCNu32 " %" SCNu32,&x,&y)==2){
        for(unsigned i=0;i<10;i++)printf("%" PRIu32 " ",m68k(i,x,y));
        for(unsigned i=0;i<10;i++)printf("%" PRIu32 "%c",arm64(i,x,y),i==9?'\n':' ');
    }
    return 0;
}
