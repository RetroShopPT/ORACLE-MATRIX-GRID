#include <stdint.h>
#include <stdio.h>
#include <inttypes.h>
#ifdef _MSC_VER
#define READ_NUM scanf_s
#else
#define READ_NUM scanf
#endif
int main(void) {
    uint32_t word;
    while (READ_NUM("%" SCNu32,&word)==1) {
        printf("%" PRIu32 "\n",word%UINT32_C(256));
    }
    return 0;
}
