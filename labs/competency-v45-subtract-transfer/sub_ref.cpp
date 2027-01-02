#include <cstdint>
#include <iostream>
int main() {
    std::uint32_t x,y;
    while(std::cin>>x>>y) {
        auto actual=std::uint32_t(x-y);
        auto alternate=std::uint32_t(std::uint64_t(x)+std::uint64_t(~y)+1);
        if(actual!=alternate) return 2;
        std::cout<<actual<<'\n';
    }
    return std::cin.eof()?0:3;
}
