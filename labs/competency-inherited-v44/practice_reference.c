/* Independent bit-serial witness for synthetic unsigned destinations. */
#include <stdint.h>
#include <inttypes.h>
#include <stdio.h>

int main(void) {
    unsigned op;
    uint32_t x, y;
    while (scanf("%u %" SCNu32 " %" SCNu32, &op, &x, &y) == 3) {
        uint32_t out = 0, carry = op == 1;
        for (unsigned i = 0; i < 32; ++i) {
            uint32_t a = (x >> i) & 1u, b = (y >> i) & 1u, bit;
            switch (op) {
            case 0:
            case 1:
                b ^= op == 1;
                bit = a ^ b ^ carry;
                carry = (a & b) | ((a ^ b) & carry);
                break;
            case 2: bit = a && b; break;
            case 3: bit = a || b; break;
            case 4: bit = a != b; break;
            case 5: bit = (x >> ((i + 16) % 32)) & 1u; break;
            case 6: bit = i < 8 ? b : a; break;
            case 7: bit = i < 16 ? b : a; break;
            case 8: bit = i < 16 ? a : (x >> 15) & 1u; break;
            case 9: bit = !a; break;
            default: return 2;
            }
            out |= bit << i;
        }
        printf("%" PRIu32 "\n", out);
    }
    return ferror(stdin) ? 1 : 0;
}
