#include <arm_neon.h>
#include <algorithm>
#include <cstdint>
#include <cstdio>
extern "C" unsigned sat_arm64(unsigned,unsigned);
int main(){
 bool arm=true,neon=true,cpp=true;
 for(unsigned a=0;a<256;++a)for(unsigned b=0;b<256;b+=16){
 uint8_t bs[16], results[16], wraps[16];
 for(unsigned j=0;j<16;++j)bs[j]=b+j;
 auto x=vdupq_n_u8(a),y=vld1q_u8(bs);
 vst1q_u8(results,vqaddq_u8(x,y));vst1q_u8(wraps,vaddq_u8(x,y));
 for(unsigned j=0;j<16;++j){
 unsigned z=a+b+j, oracle=z>255?255:z;
 arm &= sat_arm64(a,b+j)==oracle;
 neon &= results[j]==oracle && wraps[j]==(z&255);
 cpp &= std::min(255u,a+b+j)==oracle && uint8_t(z)==(z&255);
 }}
 if(arm)puts("ARM64 PASS 65536");
 if(neon)puts("NEON PASS 65536");
 if(cpp)puts("C++ PASS 65536");
 return (arm&&neon&&cpp)?0:1;
}
