#include "Moira.h"
#include <cstdio>
using namespace moira;
struct Probe:Moira{
 u32 read32(u32) const override{return 0;}
 void write32(u32,u32) const override{}
 u8 read8(u32) const override{return 0;}
 u16 read16(u32) const override{return 0;}
 void write8(u32,u8) const override{}
 void write16(u32,u16) const override{}
};
int main(){
 static Probe cpu;
 cpu.setModel(CPUModel::M68000);
 for(unsigned i=0;i<65536;i++){
 auto k=cpu.getInstrInfo(i).I;
 putchar(k==Instr::MULU||k==Instr::MULS?'1':k==Instr::DIVU||k==Instr::DIVS?'2':k==Instr::EXG?'3':k==Instr::CMPM?'4':'0');
 }
}