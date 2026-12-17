#include <algorithm>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <vector>
#include <cstdlib>
using Fn=void(*)(const uint8_t*,const uint8_t*,uint8_t*,size_t);
extern "C" void scalar(const uint8_t*,const uint8_t*,uint8_t*,size_t);
extern "C" void autovec(const uint8_t*,const uint8_t*,uint8_t*,size_t);
extern "C" void neon(const uint8_t*,const uint8_t*,uint8_t*,size_t);
int main(){
 const size_t n=1048579;std::vector<uint8_t>a(n),b(n),out(n),ref(n);
 uint32_t rng=0x12345678;
 for(size_t i=0;i<n;++i){rng=rng*1664525u+1013904223u;a[i]=rng>>24;rng=rng*1664525u+1013904223u;b[i]=rng>>24;ref[i]=std::min(255u,unsigned(a[i])+b[i]);}
 Fn funcs[]={scalar,autovec,neon};const char*names[]={"scalar_no_vector","compiler_auto","explicit_neon"};
 for(auto f:funcs){f(a.data(),b.data(),out.data(),n);if(out!=ref)return 2;}
 double times[3][9];for(int trial=0;trial<9;++trial)for(int j=0;j<3;++j){
 int k=(trial+j)%3;auto t=std::chrono::steady_clock::now();
 for(int rep=0;rep<32;++rep)funcs[k](a.data(),b.data(),out.data(),n);
 auto e=std::chrono::steady_clock::now();if(out!=ref)return 3;
 times[k][trial]=std::chrono::duration<double,std::milli>(e-t).count();
 }
 printf("{\"bytes_per_pass\":%zu,\"passes_per_trial\":32,\"trials\":9,\"all_outputs_equal\":true,\"timings_ms\":{",n);
 for(int k=0;k<3;++k){printf("%s\"%s\":[",k?",":"",names[k]);for(int i=0;i<9;++i)printf("%s%.6f",i?",":"",times[k][i]);printf("]");}puts("}}");
}
