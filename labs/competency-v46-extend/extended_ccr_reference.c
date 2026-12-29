/* Independent bit-serial full-adder/full-subtractor reference; unsigned only.
   Return result in low 32 bits and XNZVC in bits 32..36. */
#include <stdint.h>
uint64_t reference(unsigned sub, unsigned width, uint32_t src, uint32_t dst,
                   unsigned x, unsigned z) {
    unsigned carry = x, cin_sign = 0, bit = 0;
    uint32_t r = 0;
    for (unsigned i=0; i<width; ++i) {
        unsigned a=(src>>i)&1u, b=(dst>>i)&1u;
        if (i==width-1) cin_sign=carry;
        bit=a^b^carry;
        unsigned next;
        if (sub)
            next=((!b) & (a|carry)) | (a&carry);
        else
            next=(a&b)|(a&carry)|(b&carry);
        r |= (uint32_t)bit<<i;
        carry=next;
    }
    unsigned flags=(carry<<4)|(bit<<3)|((z && r==0)<<2)|
                   ((cin_sign^carry)<<1)|carry;
    return ((uint64_t)flags<<32)|r;
}
