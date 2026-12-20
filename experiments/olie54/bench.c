#include <windows.h>
#include <stdio.h>
#include <stdint.h>
#include "pred.h"
static uint16_t ops[65536];
static volatile unsigned sink;
typedef int (*fn)(uint16_t);
__attribute__((noinline)) double measure(fn f){
 LARGE_INTEGER a,b,hz;
 QueryPerformanceFrequency(&hz);
 unsigned sum=0;
 QueryPerformanceCounter(&a);
 for(unsigned k=0;k<32;k++)
  for(unsigned i=0;i<65536;i++)sum+=f(ops[i]);
 QueryPerformanceCounter(&b);
 sink=sum;
 return 1e9*(b.QuadPart-a.QuadPart)/hz.QuadPart/(65536.*32);
}
int main(void){
 fn funcs[]={PAIRS};
 for(unsigned i=0;i<65536;i++){
  ops[i]=i;
  for(int j=0;j<8;j++)putchar('0'+funcs[j](i));
 }
 putchar('\n');
 unsigned seed=17;
 for(unsigned i=65535;i>0;i--){
  seed=1664525u*seed+1013904223u;
  unsigned j=seed%(i+1);
  uint16_t tmp=ops[i];ops[i]=ops[j];ops[j]=tmp;
 }
 for(int j=0;j<8;j++)measure(funcs[j]);
 for(int r=0;r<11;r++)
 for(int k=0;k<8;k++){
  int j=(r&1)?7-k:k;
  printf("%d %.6f\n",j,measure(funcs[j]));
 }
}