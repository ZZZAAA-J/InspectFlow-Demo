#pragma once
#include <stdint.h>
// V7 supplement only: pass the existing 256x256 gray plane after valid rim fitting.
// Run only when V7 would return OK. Do not override REVIEW.
static inline int interior_spot(const uint8_t *gray, int radius) {
    if (!gray || radius < 96 || radius > 120) return 0;
    int r=radius-14;
    for (int y=-r;y<=r;y++) for (int x=-r;x<=r;x++) {
        if (x*x+y*y>r*r) continue;
        const uint8_t *p=gray+(128+y)*256+128+x;
        int m=*p;
        if(m>p[-1]||m>p[1]||m>p[-256]||m>p[256]||
           m>p[-257]||m>p[257]||m>p[-255]||m>p[255]) continue;
        int core=4*m+p[-1]+p[1]+p[-256]+p[256];
        for(int a=4;a<=6;a+=2) {
            int b=a/2+1;
            int offsets[4]={a,256*a,257*b,255*b};
            int low=255;
            for(int j=0;j<4;j++) {
                int k=offsets[j];
                if(p[k]<low) low=p[k];
                if(p[-k]<low) low=p[-k];
            }
            int ref=8*low;
            if(5*(ref-core)>=(ref>640?ref:640)) return 1;
        }
    }
    return 0;
}
