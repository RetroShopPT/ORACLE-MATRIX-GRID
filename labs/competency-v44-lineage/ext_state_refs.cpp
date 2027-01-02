// Standalone MC68000 EXT.W D0 differential fixture. No external images.
#include "Moira.h"
extern "C" {
#include "m68k.h"
}
#include <cstdint>
#include <cstdio>
#include <initializer_list>
#include <cstdlib>

static unsigned read_word(unsigned a) {
    switch (a) {
        case 0: return 0;
        case 2: return 0x800;
        case 4: return 0;
        case 6: return 0x200;
        case 0x200: return 0x4880; // EXT.W D0
        case 0x202: case 0x204: case 0x206: return 0x4e71;
        default: std::abort();
    }
}
extern "C" {
unsigned m68k_read_memory_8(unsigned a) {
    return (read_word(a & ~1u) >> ((a & 1) ? 0 : 8)) & 255;
}
unsigned m68k_read_memory_16(unsigned a) { return read_word(a); }
unsigned m68k_read_memory_32(unsigned a) { return read_word(a) * 65536u + read_word(a + 2); }
void m68k_write_memory_8(unsigned, unsigned) { std::abort(); }
void m68k_write_memory_16(unsigned, unsigned) { std::abort(); }
void m68k_write_memory_32(unsigned, unsigned) { std::abort(); }
void m68k_write_memory_32_pd(unsigned, unsigned) { std::abort(); }
}

using namespace moira;
struct Cpu final : Moira {
    Cpu() { setModel(CPUModel::M68000); }
    u8 read8(u32 a) const override { return m68k_read_memory_8(a); }
    u16 read16(u32 a) const override { return read_word(a); }
    u32 read32(u32 a) const override { return m68k_read_memory_32(a); }
    void write8(u32, u8) const override { std::abort(); }
    void write16(u32, u16) const override { std::abort(); }
    void write32(u32, u32) const override { std::abort(); }
};

int main() {
    Cpu cpu;
    m68k_init();
    m68k_set_cpu_type(M68K_CPU_TYPE_68000);
    unsigned count = 0;
    for (unsigned base : {0x1234ff00u, 0xabcd0000u}) {
        for (unsigned b = 0; b < 256; ++b) {
            for (unsigned flags = 0; flags < 32; ++flags) {
                unsigned d = base | b;
                cpu.setIPL(0);
                cpu.reset();
                cpu.setSR(0x2000 | flags);
                cpu.setD(0, d);
                m68k_set_irq(0);
                m68k_pulse_reset();
                m68k_execute(1); // consume reset cycles only
                m68k_set_reg(M68K_REG_SR, 0x2000 | flags);
                m68k_set_reg(M68K_REG_D0, d);
                if (cpu.getPC0() != 0x200 || m68k_get_reg(nullptr, M68K_REG_PC) != 0x200)
                    return 2;
                cpu.execute();
                m68k_execute(1);
                unsigned reg = cpu.getD(0), sr = cpu.getSR();
                if (reg != m68k_get_reg(nullptr, M68K_REG_D0) ||
                    sr != m68k_get_reg(nullptr, M68K_REG_SR) ||
                    cpu.getPC0() != 0x202 || m68k_get_reg(nullptr, M68K_REG_PC) != 0x202) {
                    std::fprintf(stderr, "reference mismatch %u %u\n", d, flags);
                    return 3;
                }
                std::printf("%u %u %u %u\n", d, flags, reg, sr & 31);
                ++count;
            }
        }
    }
    return count == 16384 ? 0 : 4;
}
