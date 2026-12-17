#include <arm_neon.h>
#include <cstdint>
#include <cstddef>
#ifndef KERNEL
#define KERNEL scalar
#endif
extern "C" void KERNEL(const uint8_t* a,const uint8_t* b,uint8_t* out,size_t n){
#ifdef USE_NEON
 size_t i=0;
 for(;i+16<=n;i+=16)vst1q_u8(out+i,vqaddq_u8(vld1q_u8(a+i),vld1q_u8(b+i)));
 for(;i<n;++i){unsigned z=unsigned(a[i])+b[i];out[i]=z>255?255:z;}
#else
 for(size_t i=0;i<n;++i){unsigned z=unsigned(a[i])+b[i];out[i]=z>255?255:z;}
#endif
}
