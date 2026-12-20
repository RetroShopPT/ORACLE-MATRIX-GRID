#include "common.h"
#include "m68k.h"
unsigned m68k_read_memory_8(unsigned p){return ram[p&8191];}
unsigned m68k_read_memory_16(unsigned p){return m68k_read_memory_8(p)*256+m68k_read_memory_8(p+1);}
unsigned m68k_read_memory_32(unsigned p){return (m68k_read_memory_16(p)<<16)|m68k_read_memory_16(p+2);}
void m68k_write_memory_8(unsigned p,unsigned v){ram[p&8191]=v;}
void m68k_write_memory_16(unsigned p,unsigned v){m68k_write_memory_8(p,v>>8);m68k_write_memory_8(p+1,v);}
void m68k_write_memory_32(unsigned p,unsigned v){m68k_write_memory_16(p,v>>16);m68k_write_memory_16(p+2,v);}
void m68k_write_memory_32_pd(unsigned p,unsigned v){m68k_write_memory_32(p,v);}
#define G(x) m68k_get_reg(NULL,M68K_REG_##x)
int main(void){
 m68k_init();m68k_set_cpu_type(M68K_CPU_TYPE_68000);
 while(nextcase()){
 m68k_pulse_reset();m68k_execute(1);m68k_set_reg(M68K_REG_PC,4096);m68k_set_reg(M68K_REG_SR,8192|s);
 m68k_set_reg(M68K_REG_D0,a);m68k_set_reg(M68K_REG_D1,b);m68k_set_reg(M68K_REG_A0,1024);m68k_set_reg(M68K_REG_A1,1280);
 m68k_execute(1);
 emit(G(D0),G(D1),G(A0),G(A1),G(PC),G(SR));
 }
}