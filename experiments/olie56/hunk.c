#define main fixture_main
#include "neo68k_bus_cpu_test.c"
#undef main
#include <fcntl.h>
#include <io.h>
int main(void){
 _setmode(_fileno(stdin),_O_BINARY);
 Fixture f; NeoBusCpu c; Neo68kRuntime r=base(&f,&c,0,8192);
 if(fread(f.mem,1,8192,stdin)!=8192)return 2;
 r.cpu.pc=0x13d4;
 r.cpu.d[0]=0;
 if(!neo_bcpu_init(&c,&r,respond,&f,0))return 3;
 NeoGuestClock g={0,113};
 unsigned seen=0,q=0;
 for(unsigned i=0;i<256;i++){
  Neo68kCpu *u=&c.runtime.cpu;
  switch(u->pc){
  case 0x800-0x228: seen|=1;break;
  case 0x800-0x19e: seen|=2;break;
  case 0xc00-0x1e:seen|=4;break;
  case 0xc00-0x9c:if(u->d[0]!=10||u->d[1]!=2)return 6;seen|=8;break;
  case 0x1000-0x3ba:
    seen|=16;
    if(u->d[1]!=0x1430||memcmp(f.mem+0x1430,"%lu\n",5))return 7;
    q=get(&f,u->d[2]+2);break;
  case 0x1a00:printf("%u %u %u %u\n",u->d[0],seen,q,i);return 0;
  }
  unsigned pc=u->pc;
  NeoBusCpuStatus st=step(&c,&g,113);
  if(st!=NEO_BCPU_RETIRED){fprintf(stderr,"pc=%x op=%x st=%u\n",pc,get(&f,pc),st);return 4;}
 }
 return 5;
}