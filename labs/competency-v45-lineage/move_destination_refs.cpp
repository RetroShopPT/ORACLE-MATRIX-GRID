// Standalone MC68000 SWAP / MOVE.W / SWAP differential fixture. No external images.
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
        case 0x200: case 0x204: return 0x4840; // SWAP D0
        case 0x202: return 0x3001; // MOVE.W D1,D0
        case 0x206: case 0x208: case 0x20a: return 0x4e71;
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
    for (unsigned i = 0; i < 65536; ++i) {
        unsigned d = (i << 16) | (i ^ 0x55aa);
        unsigned src = ((i ^ 0x1234) << 16) | (i * 257u + 19u) % 65536u;
        unsigned flags = i & 31;
        cpu.setIPL(0);
        cpu.reset();
        cpu.setSR(0x2000 | flags);
        cpu.setD(0, d);
        cpu.setD(1, src);
        m68k_set_irq(0);
        m68k_pulse_reset();
        m68k_execute(1); // consume reset cycles only
        m68k_set_reg(M68K_REG_SR, 0x2000 | flags);
        m68k_set_reg(M68K_REG_D0, d);
        m68k_set_reg(M68K_REG_D1, src);
        if (cpu.getPC0() != 0x200 || m68k_get_reg(nullptr, M68K_REG_PC) != 0x200)
            return 2;
        unsigned expected = d;
        for (unsigned j = 0; j < 3; ++j) {
            expected = j == 1 ? (expected & 0xffff0000u) | (src & 65535u)
                              : (expected << 16) | (expected >> 16);
            cpu.execute();
            m68k_execute(1);
            if (cpu.getD(0) != expected || m68k_get_reg(nullptr,M68K_REG_D0) != expected ||
                cpu.getPC0() != 0x202 + 2*j || m68k_get_reg(nullptr,M68K_REG_PC) != 0x202 + 2*j ||
                cpu.getSR() != m68k_get_reg(nullptr,M68K_REG_SR)) {
                std::fprintf(stderr, "mismatch input %u step %u\n", i, j);
                return 5;
            }
        }
        unsigned reg = cpu.getD(0), sr = cpu.getSR();
        if (cpu.getD(1) != src || m68k_get_reg(nullptr, M68K_REG_D1) != src ||
            reg != m68k_get_reg(nullptr, M68K_REG_D0) ||
            sr != m68k_get_reg(nullptr, M68K_REG_SR) ||
            cpu.getPC0() != 0x206 || m68k_get_reg(nullptr, M68K_REG_PC) != 0x206) {
            std::fprintf(stderr, "reference mismatch %u %u\n", d, flags);
            return 3;
        }
        std::printf("%u %u %u %u\n", d, src, reg, sr & 31);
        ++count;
    }
    return count == 65536 ? 0 : 4;
}
