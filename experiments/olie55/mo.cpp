#include "Moira.h"
#include "common.h"
using namespace moira;
struct Probe:Moira{
 u8 read8(u32 p) const override{return ram[p&8191];}
 u16 read16(u32 p) const override{return (read8(p)<<8)|read8(p+1);}
 u32 read32(u32 p) const override{return (u32(read16(p))<<16)|read16(p+2);}
 void write8(u32 p,u8 v) const override{ram[p&8191]=v;}
 void write16(u32 p,u16 v) const override{write8(p,v>>8);write8(p+1,v);}
 void write32(u32 p,u32 v) const override{write16(p,v>>16);write16(p+2,v);}
};
int main(){
 static Probe cpu;cpu.setModel(CPUModel::M68000);
 while(nextcase()){
 cpu.reset();cpu.setSR(0x2000|s);cpu.setD(0,a);cpu.setD(1,b);cpu.setA(0,0x400);cpu.setA(1,0x500);
 cpu.execute();
 emit(cpu.getD(0),cpu.getD(1),cpu.getA(0),cpu.getA(1),cpu.getPC(),cpu.getCCR());
 }
}