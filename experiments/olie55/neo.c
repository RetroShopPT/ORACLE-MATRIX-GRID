#define main fixture_main
#include "neo68k_bus_cpu_test.c"
#undef main
#include "common.h"
#include <windows.h>
static void bench(void){
 LARGE_INTEGER h,start,end; QueryPerformanceFrequency(&h);
 unsigned check=0;
 uint16_t ops[]={0x7007,0x7203,0xc0c1,0x80c1,0xc141,0xd081,0x9081,0xb081,0x5280,0x5380,0x4e71,0x4840};
 for(int rep=0;rep<256;rep++){
  Fixture f; NeoBusCpu c; Neo68kRuntime r=base(&f,&c,0,8192);
  for(unsigned i=0;i<768;i++)put(&f,4096+i*2,ops[i%12]);
  assert(neo_bcpu_init(&c,&r,respond,&f,0));NeoGuestClock g={0,113};
  if(rep==0)QueryPerformanceCounter(&start);
  for(int i=0;i<768;i++){NeoBusCpuStatus st=step(&c,&g,113);assert(st==NEO_BCPU_RETIRED);}
  assert(c.runtime.cpu.pc==4096+1536);
  check+=c.runtime.cpu.d[0]+c.runtime.cpu.d[1]+c.runtime.cpu.sr;
 }
 QueryPerformanceCounter(&end);
 printf("%u %.6f\n",check,(end.QuadPart-start.QuadPart)*1e9/h.QuadPart/196608.);
}
int main(int argc,char **argv){
 if(argc>1){bench();return 0;}
 while(nextcase()){
  Fixture f;NeoBusCpu c;Neo68kRuntime r=base(&f,&c,0,8192|s);
  r.cpu.d[0]=a;r.cpu.d[1]=b;r.cpu.a[0]=1024;r.cpu.a[1]=1280;
  memcpy(f.mem,ram,8192);
  assert(neo_bcpu_init(&c,&r,respond,&f,0));NeoGuestClock g={0,113};
  NeoBusCpuStatus st=step(&c,&g,113);assert(st==NEO_BCPU_RETIRED);
  emit(c.runtime.cpu.d[0],c.runtime.cpu.d[1],c.runtime.cpu.a[0],c.runtime.cpu.a[1],c.runtime.cpu.pc,c.runtime.cpu.sr);
 }
}