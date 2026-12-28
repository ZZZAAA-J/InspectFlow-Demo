#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "driver/uart.h"
#include "esp_heap_caps.h"
#include "esp_timer.h"
#include "esp_rom_crc.h"
#include "esp32s3/rom/tjpgd.h"
#include "vision.h"

#define MAX_JPG 48000
static uint8_t *rgb,*jpg;
static unsigned left,offset,pixels;
static uint32_t pool[2048];
static float nt=1.9f,st=.47f,ct=8.f;
static UINT input(JDEC *jd,BYTE *dst,UINT n){
    if(n>left)n=left;
    if(dst)memcpy(dst,jpg+offset,n);
    offset+=n;left-=n;return n;
}
static UINT output(JDEC *jd,void *block,JRECT *r){
    if(r->right>=W||r->bottom>=W||r->left>r->right||r->top>r->bottom)return 0;
    unsigned width=r->right-r->left+1;
    for(int y=r->top;y<=r->bottom;y++){
        memcpy(rgb+3*(y*W+r->left),(uint8_t*)block+3*width*(y-r->top),3*width);
        pixels+=width;
    }
    return 1;
}
#include "panel.h"
#include "sorter.h"
static char result[160];
static void run(unsigned id,unsigned size){
    left=size;offset=0;pixels=0;
    int64_t t=esp_timer_get_time();
    JDEC jd={0}; int rc=jd_prepare(&jd,input,pool,sizeof pool,NULL);
    if(!rc&&jd.width==W&&jd.height==W)rc=jd_decomp(&jd,output,0);
    if(rc||pixels!=N){draw(NULL,"JPEG ERROR",0xf800);snprintf(result,sizeof result,"ERR JPEG %d %u\n",rc,pixels);return;}
    int64_t t1=esp_timer_get_time();
    Scores s={0};
    int valid=inspect_image(rgb,&s);
    unsigned bits=(s.notch>=nt)|((s.spot>=st)<<1)|((s.crease>=ct)<<2);
    // Bit 3 records a supplemental spot hit. Keep bit 1 for spot clients.
    if(valid && !bits && check_interior((int)s.radius)) bits=2u|8u;
    const char *label=!valid?"REVIEW":bits?"NG":"OK";
    int phase=update_sort(7,valid,bits,NULL,0);
    if(phase==LEFT||phase==RIGHT||phase==JAM||phase==CHECK||phase==VERIFY||phase==CENTER){
        draw(rgb,names[phase],phase==LEFT?0x37f1:0xfe60);
    }else display_card(rgb,valid,bits);
    int64_t t2=esp_timer_get_time();
    snprintf(result,sizeof result,"R %u %s %u %.4f %.5f %.3f %.2f %lld %lld %u\n",id,label,bits,s.notch,s.spot,s.crease,s.radius,t1-t,t2-t1,(unsigned)heap_caps_get_minimum_free_size(MALLOC_CAP_INTERNAL|MALLOC_CAP_8BIT));
}
#include "network.h"
void app_main(void){
    ESP_ERROR_CHECK(uart_driver_install(UART_NUM_0,32768,0,0,NULL,0));
    jpg=heap_caps_malloc(MAX_JPG,MALLOC_CAP_SPIRAM|MALLOC_CAP_8BIT);
    rgb=heap_caps_malloc(3*N,MALLOC_CAP_SPIRAM|MALLOC_CAP_8BIT);
    if(!rgb||!jpg)abort();
    init_vision();init_sort();
    panel_init();draw(NULL,"INSPECTFLOW 11",0x07ff);
    puts("InspectFlow Edge V11 READY");
    char line[96];int n=0;
    for(;;){
        uint8_t ch;
        if(uart_read_bytes(0,&ch,1,pdMS_TO_TICKS(1800))!=1){if(panel_active)draw(NULL,"WAIT CARD",0x07ff);continue;}
        if(ch=='\r')continue;
        if(ch!='\n'){if(n<95)line[n++]=ch;continue;}
        line[n]=0;n=0;
        if(!strncmp(line,"SIM ",4)){
            int op=line[4]-'0';
            if(strlen(line)==5&&op>=0&&op<=6&&op!=2){
                char status[64];
                update_sort(op,0,0,status,sizeof status);
                printf("S %s\n",status);
            }else puts("ERR SIM");
            continue;
        }
        if(!strncmp(line,"NET ",4)){update_sort(0,0,0,NULL,0);connect_net(line);continue;}
        unsigned id,len,crc,baud;float a,b,c;
        if(!strcmp(line,"PING")){puts("EDGE PONG");continue;}
        if(sscanf(line,"BAUD %u",&baud)==1&&(baud==115200||baud==460800||baud==921600)){
            puts("SWITCH");fflush(stdout);uart_wait_tx_done(0,pdMS_TO_TICKS(100));
            uart_set_baudrate(0,baud);continue;
        }
        if(sscanf(line,"LIMIT %f %f %f",&a,&b,&c)==3&&a>0&&a<100&&b>0&&b<1&&c>0&&c<40){
            nt=a;st=b;ct=c;printf("LIMIT %.4f %.5f %.3f\n",nt,st,ct);continue;
        }
        if(sscanf(line,"J %u %u %x",&id,&len,&crc)!=3||len>MAX_JPG||len<64){puts("ERR HEADER");continue;}
        puts("SEND");fflush(stdout);
        int got=uart_read_bytes(0,jpg,len,pdMS_TO_TICKS(5200));
        if(got!=(int)len||esp_rom_crc32_le(0,jpg,len)!=crc){printf("ERR CRC %d\n",got);continue;}
        run(id,len);fputs(result,stdout);
    }
}
