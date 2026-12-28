#include "vision.h"
#include <math.h>
#include <stdlib.h>
#include "esp_heap_caps.h"
#define K 720
static uint8_t *gray,*light,*mask;
static float sn[K],cs[K],rr[K],res[K];
static inline int lim(int x,int lo,int hi){return x<lo?lo:x>hi?hi:x;}
static inline int xy(int x,int y){return y*W+x;}
static inline int pix(float x,float y){return xy(lim((int)(x+.5f),0,255),lim((int)(y+.5f),0,255));}
void init_vision(void){
    gray=heap_caps_malloc(N*3,MALLOC_CAP_SPIRAM|MALLOC_CAP_8BIT);
    if(!gray)abort();
    light=gray+N;mask=light+N;
    for(int i=0;i<K;i++){cs[i]=cosf(i*(6.28318531f/K));sn[i]=sinf(i*(6.28318531f/K));}
}
// Project chroma onto the direction from the background to the disc.
static int planes(const uint8_t *rgb){
    int sums[2][3]={{0}},cnt[2]={0};
    for(int y=0;y<W;y+=2)for(int x=0;x<W;x+=2){
        int inner=(x>=88&&x<168&&y>=88&&y<168);
        if(!inner&&y>=6&&y<250)continue;
        cnt[inner]++;
        for(int j=0;j<3;j++)sums[inner][j]+=rgb[3*xy(x,y)+j];
    }
    int d[3],sum=0;
    for(int j=0;j<3;j++){
        d[j]=sums[1][j]/cnt[1]-sums[0][j]/cnt[0];sum+=d[j];
    }
    int norm=0,base=0;
    for(int j=0;j<3;j++){
        d[j]=3*d[j]-sum;norm+=d[j]*d[j];base+=d[j]*(sums[0][j]/cnt[0]);
    }
    if(norm<600)return 0;
    float scale=600.f/norm;
    for(int i=0;i<N;i++){
        int a=rgb[3*i],b=rgb[3*i+1],c=rgb[3*i+2];
        gray[i]=(a*77+b*150+c*29)>>8;
        light[i]=a>b?(a>c?a:c):(b>c?b:c);
        mask[i]=lim((int)((a*d[0]+b*d[1]+c*d[2]-base)*scale+24),0,255);
    }
    return 1;
}
// Oversampled radial crossing, then a robust low-order fit for offset and ellipticity.
static float rim(Scores *s){
    float sum=0;
    for(int i=0;i<K;i++){
        float x=cs[i],y=sn[i],r=0;
        int last=0;
        for(int j=134;j>=48;j--){
            float px=127.5f+j*x,py=127.5f+j*y;
            if(px<0||px>=255||py<0||py>=255)continue;
            int ix=px,iy=py,k=xy(ix,iy);
            float u=px-ix,v=py-iy;
            int t=(1-v)*((1-u)*mask[k]+u*mask[k+1])+v*((1-u)*mask[k+W]+u*mask[k+W+1]);
            if(t>=120){r=j+(t-120.f)/(t-last);break;}
            last=t;
        }
        if(r<49)return 0;
        rr[i]=r;sum+=r;
    }
    float radius=sum/K;
    if(radius<96||radius>120)return 0;
    for(int i=0;i<K;i++)res[i]=rr[i]-radius;
    for(int pass=0;pass<8;pass++){
        float m=0,a=0,b=0,c=0,d=0;
        for(int i=0;i<K;i++){
            float v=res[i];float cap=pass<3?4.f:1.5f; v=fminf(cap,fmaxf(-cap,v));
            m+=v;a+=v*cs[i];b+=v*sn[i];c+=v*cs[2*i%K];d+=v*sn[2*i%K];
        }
        for(int i=0;i<K;i++)res[i]-=(m+2*(a*cs[i]+b*sn[i]+c*cs[2*i%K]+d*sn[2*i%K]))/K;
    }
    float peak=0;int out=0;
    for(int i=0;i<K;i++){
        float v=-(res[(i+K-1)%K]+2*res[i]+res[(i+1)%K])*.25f;
        if(fabsf(res[i])>4)out++;
        float shoulder=0;
        for(int j=7;j<=15;j++)shoulder+=res[(i+K-j)%K]+res[(i+j)%K];
        if(v<4)v=fminf(v,(v+shoulder/18)*1.18f);
        if(v>peak)peak=v;
    }
    if(out>K/4)return 0;
    s->notch=100*peak/radius;
    return radius;
}
// Relative darkness of a small core compared with a ring around it.
static float spots(int radius){
    float best=0;int r=radius-6;
    for(int y=128-r;y<=128+r;y++)for(int x=128-r;x<=128+r;x++){
        if((x-128)*(x-128)+(y-128)*(y-128)>r*r)continue;
        int i=xy(x,y);
        int mid=light[i];
        if(mid>light[i-1]||mid>light[i+1]||mid>light[i-W]||mid>light[i+W])continue;
        int core=mid*4+light[i-1]+light[i+1]+light[i-W]+light[i+W];
        for(int j=5;j<=9;j+=4){
            int k=j*W,h=(j*7/10),v=h*W;
            int ring=light[i-j]+light[i+j]+light[i-k]+light[i+k]+light[i-h-v]+light[i+h-v]+light[i-h+v]+light[i+h+v];
            if(ring>200&&core<ring)best=fmaxf(best,1.f-(float)core/ring);
        }
    }
    return best;
}
static inline int blur(int i){return (gray[i]*4+gray[i-1]+gray[i+1]+gray[i-W]+gray[i+W]+4)>>3;}
static inline int median5(int *p){
    int v[5];
    for(int i=0;i<5;i++){
        int j=i;while(j&&v[j-1]>p[i]){v[j]=v[j-1];j--;}v[j]=p[i];
    }
    return v[2];
}
// Directional contrast on both sides, compensate broad illumination gradients.
static float crease(int radius){
    int best=0;
    for(int a=0;a<K/2;a+=8){
        float dx=cs[a],dy=sn[a];
        int k1=(int)roundf(4*dx)*W-(int)roundf(4*dy);
        int k2=2*k1;
        for(int b=-66;b<=66;b+=3){
            int parts[13]={0};
            for(int i=0;i<65;i++){
                float u=(i-32)*2.75f;
                if(u*u+b*b>.79f*radius*radius)continue;
                int j=pix(127.5f+u*dx-b*dy,127.5f+u*dy+b*dx);
                int v=2*(blur(j+k1)-blur(j-k1))-(blur(j+k2)-blur(j-k2));
                parts[i/5]+=lim(v,-35,35);
            }
            for(int i=0;i<=8;i++){
                int score=abs(median5(parts+i));
                if(score>best)best=score;
            }
        }
    }
    return best*.2f;
}
int inspect_image(const uint8_t *rgb,Scores *s){
    if(!planes(rgb))return 0;
    s->radius=rim(s);if(!s->radius)return 0;
    s->spot=spots(s->radius);s->crease=crease(s->radius);
    return 1;
}

#include "interior_spot.h"
int check_interior(int radius){return interior_spot(gray,radius);}
