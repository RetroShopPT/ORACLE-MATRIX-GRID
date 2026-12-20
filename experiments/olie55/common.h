#include <stdint.h>
#include <stdio.h>
#include <string.h>
static unsigned char ram[8192];
static unsigned op,a,b,s;
static void store(unsigned p,unsigned x){for(int i=0;i<4;i++)ram[p+i]=(unsigned char)(x>>(24-8*i));}
static int nextcase(void){
 if(scanf("%x%x%x%x",&op,&a,&b,&s)!=4)return 0;
 memset(ram,0,sizeof ram);store(0,0x1800);store(4,0x1000);store(0x1000,(op<<16)|0x4e71);store(0x1004,0x4e714e71);
 store(0x400,a);store(0x500,b);return 1;
}
static void emit(unsigned d,unsigned e,unsigned x,unsigned y,unsigned pc,unsigned sr){
 printf("%x %x %x %x %x %x\n",d,e,x,y,pc,sr&31);
}