#include <stdio.h>
#include "m68k.h"
unsigned m68k_read_disassembler_16(unsigned a){return 0;}
unsigned m68k_read_disassembler_32(unsigned a){return 0;}
int main(void){
 unsigned char data[64]={0}; char buf[1024];
 for(unsigned i=0;i<65536;i++){
 data[0]=i>>8;data[1]=i;
 m68k_disassemble_raw(buf,0,data,data,M68K_CPU_TYPE_68000);
 puts(buf);
 }
}