// MOVE.B D1,D0 register-direct differential witness for existing reference builds.
#include "Moira.h"
extern "C" {
#include "m68k.h"
}
#include <array>
#include <cstdint>
#include <cstdio>
using namespace moira;
using Ram = std::array<uint8_t,65536>;
static uint16_t rd(const Ram& r,uint32_t a){return uint16_t((r.at(a)<<8)|r.at(a+1));}
static void wr(Ram& r,uint32_t a,uint16_t v){r.at(a)=uint8_t(v>>8);r.at(a+1)=uint8_t(v);}
static void wr32(Ram& r,uint32_t a,uint32_t v){wr(r,a,uint16_t(v>>16));wr(r,a+2,uint16_t(v));}
struct Machine final:Moira {
 mutable Ram ram{};
 Machine(){setModel(CPUModel::M68000);}
 u8 read8(u32 a) const override{return ram.at(a);}
 u16 read16(u32 a) const override{return rd(ram,a);}
 u32 read32(u32 a) const override{return (u32(rd(ram,a))<<16)|rd(ram,a+2);}
 void write8(u32 a,u8 v) const override{ram.at(a)=v;}
 void write16(u32 a,u16 v) const override{wr(ram,a,v);}
 void write32(u32 a,u32 v) const override{wr32(ram,a,v);}
};
static Ram mus{};
extern "C" {
unsigned m68k_read_memory_8(unsigned a){return mus.at(a);}
unsigned m68k_read_memory_16(unsigned a){return rd(mus,a);}
unsigned m68k_read_memory_32(unsigned a){return (uint32_t(rd(mus,a))<<16)|rd(mus,a+2);}
void m68k_write_memory_8(unsigned a,unsigned v){mus.at(a)=uint8_t(v);}
void m68k_write_memory_16(unsigned a,unsigned v){wr(mus,a,uint16_t(v));}
void m68k_write_memory_32(unsigned a,unsigned v){wr32(mus,a,v);}
void m68k_write_memory_32_pd(unsigned a,unsigned v){wr(mus,a+2,uint16_t(v));wr(mus,a,uint16_t(v>>16));}
}
int main(){
 constexpr uint32_t pc=0x400,srhi=0x2700;
 Machine m;
 m68k_init();m68k_set_cpu_type(M68K_CPU_TYPE_68000);
 Ram image{};for(uint32_t a=0;a<image.size();a+=2)wr(image,a,0x4e71);
 wr32(image,0,0x8000);wr32(image,4,pc);wr(image,pc,0x1001);
 unsigned total=0,moira_ok=0,musashi_ok=0;
 for(unsigned b=0;b<256;b++)for(unsigned c=0;c<32;c++){
   uint32_t d=0x9abc3400u+((b*13u+c)&255u);
   uint32_t s=0x12345600u+b;
   uint32_t sr=srhi|c;
   uint32_t expected=(d/256)*256+b;
   uint32_t expected_sr=srhi|((c/16)*16+(b>=128?8:0)+(b==0?4:0));
   m.ram=image;mus=image;m.setIPL(0);m.reset();m.setSR(sr);m.setD(0,d);m.setD(1,s);
   m68k_set_irq(0);m68k_pulse_reset();m68k_execute(1);m68k_set_reg(M68K_REG_SR,sr);m68k_set_reg(M68K_REG_D0,d);m68k_set_reg(M68K_REG_D1,s);
   m.execute();m68k_execute(1);
   bool a=m.getD(0)==expected&&m.getD(1)==s&&m.getSR()==expected_sr&&m.getPC0()==pc+2;
   bool u=m68k_get_reg(nullptr,M68K_REG_D0)==expected&&m68k_get_reg(nullptr,M68K_REG_D1)==s&&m68k_get_reg(nullptr,M68K_REG_SR)==expected_sr&&m68k_get_reg(nullptr,M68K_REG_PC)==pc+2;
   if(!a||!u){std::printf("mismatch byte=%u ccr=%u moira=%d musashi=%d\n",b,c,a,u);return 1;}
   total++;moira_ok+=a;musashi_ok+=u;
 }
 std::printf("unique=%u moira=%u musashi=%u\n",total,moira_ok,musashi_ok);
 return 0;
}
