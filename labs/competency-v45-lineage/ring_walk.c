/* Reference counts actual cursor increments, reserving one slot. */
#include <stdio.h>
static int next(int i, int n) { return i+1 == n ? 0 : i+1; }

int main(void) {
    for (int n=32; n<=4096; n*=2) {
        const int distance[] = {0,1,2,n/2-1,n/2,n/2+1,n-2,n-1};
        for (int i=0; i<8; ++i) {
            int read=(n/2+7*i)%n;
            for (int j=0; j<n; ++j) {
                int write=read;
                for (int k=0; k<distance[i]; ++k) write=next(write,n);
                int free_slots=0;
                for (int pos=write; next(pos,n)!=read; pos=next(pos,n)) ++free_slots;
                printf("%d %d %d %d %d %d\n",n,i,read,write,distance[i],free_slots);
                read=next(read,n);
            }
        }
    }
    return ferror(stdout) ? 1 : 0;
}
