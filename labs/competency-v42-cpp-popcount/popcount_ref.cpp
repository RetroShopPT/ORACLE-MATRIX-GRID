#include <bit>
#include <cstdint>
#include <iostream>
int main() {
    std::uint32_t a,b;
    while(std::cin>>a>>b) {
        auto m=a^b;
        unsigned n=0;
        for(auto t=m;t;t>>=1)n+=t&1u;
        auto native=std::popcount(m);
        if(n!=static_cast<unsigned>(native))return 2;
        std::cout<<native<<'\n';
    }
    return std::cin.eof()?0:3;
}
