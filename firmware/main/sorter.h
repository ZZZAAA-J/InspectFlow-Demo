#pragma once
#include "driver/ledc.h"
#include "freertos/semphr.h"

// All state incl. motor writes is serialized. The watchdog runs independently
// of JPEG decoding, the LCD and blocking TCP reads.
enum phase {OFF, CLEAR, READY, SCAN, LEFT, RIGHT, CENTER, VERIFY, CHECK, JAM};
static const char *names[]={"OFF","CLEAR","READY","SCAN","LEFT","RIGHT","CENTER","VERIFY","CHECK","JAM"};
static struct {
    int mode,phase,empty,frames,hits,uncertain,candidate;
    int64_t contact,start,seen,shown,until,first_empty;
} sorter;
static SemaphoreHandle_t guard;
static bool configured,pwm;
static int64_t millis(void){return esp_timer_get_time()/1000;}
static uint32_t duty(unsigned us){return (us*16384u+10000)/20000;}
static void pulse(unsigned us){
    if(sorter.mode!=2)return;
    if(!configured){
        ledc_timer_config_t t={.speed_mode=LEDC_LOW_SPEED_MODE,.duty_resolution=LEDC_TIMER_14_BIT,
            .timer_num=LEDC_TIMER_0,.freq_hz=50,.clk_cfg=LEDC_AUTO_CLK};
        ESP_ERROR_CHECK(ledc_timer_config(&t));
        configured=true;
    }
    if(!pwm){
        ledc_channel_config_t c={.speed_mode=LEDC_LOW_SPEED_MODE,.channel=LEDC_CHANNEL_0,
            .timer_sel=LEDC_TIMER_0,.gpio_num=38,.duty=duty(1500)};
        ESP_ERROR_CHECK(ledc_channel_config(&c));
        pwm=true;
    }
    // guard serializes all writes. No fade service is needed for pulse changes.
    ESP_ERROR_CHECK(ledc_set_duty(LEDC_LOW_SPEED_MODE,LEDC_CHANNEL_0,duty(us)));
    ESP_ERROR_CHECK(ledc_update_duty(LEDC_LOW_SPEED_MODE,LEDC_CHANNEL_0));
}
static int64_t disable_at;
static void stop_sort(int64_t now){
    if(pwm&&!disable_at){
        pulse(1500);
        disable_at=now+500;
    }
    memset(&sorter,0,sizeof sorter);
}
static void tick(int64_t now){
    if(disable_at&&now>=disable_at){
        ESP_ERROR_CHECK(ledc_stop(LEDC_LOW_SPEED_MODE,LEDC_CHANNEL_0,0));
        pwm=false;disable_at=0;
    }
    if(!sorter.mode)return;
    if(now-sorter.contact>1800){stop_sort(now);return;}
    if((sorter.phase==LEFT||sorter.phase==RIGHT)&&now>=sorter.until){
        pulse(1500);sorter.phase=CENTER;sorter.until=now+500;
    }else if(sorter.phase==CENTER&&now>=sorter.until){
        sorter.phase=VERIFY;sorter.until=now+4000;
    }else if(sorter.phase==VERIFY&&now>=sorter.until){
        sorter.phase=JAM;
    }
}
static void monitor_sort(void *unused){
    for(;;){
        xSemaphoreTake(guard,portMAX_DELAY);
        tick(millis());
        xSemaphoreGive(guard);
        vTaskDelay(pdMS_TO_TICKS(20));
    }
}
static void init_sort(void){
    guard=xSemaphoreCreateMutex();
    if(!guard||xTaskCreate(monitor_sort,"return_center",3072,NULL,5,NULL)!=pdPASS)abort();
}
static void reset_vote(void){
    sorter.start=sorter.seen=sorter.shown=0;
    sorter.frames=sorter.hits=sorter.uncertain=sorter.candidate=0;
}
static void vote(int64_t now,int valid,unsigned bits){
    if(sorter.phase!=READY&&sorter.phase!=SCAN)return;
    if(sorter.phase==READY){
        sorter.phase=SCAN;sorter.start=now;
    }else if(now-sorter.seen>900){
        sorter.phase=CHECK;return;
    }
    sorter.seen=now;
    if(now-sorter.start<400){
        if(valid&&(bits&6)&&!sorter.hits)sorter.hits=1;
        return;
    }
    sorter.frames++;
    if(!valid)sorter.uncertain=1;
    else if(bits)sorter.hits++;
    if(sorter.frames<5)return;
    int route=sorter.hits>=2?RIGHT:(!sorter.hits&&!sorter.uncertain?LEFT:0);
    if(!route||!valid){
        sorter.candidate=0;
        if(sorter.frames>=8)sorter.phase=CHECK;
        return;
    }
    if(sorter.candidate!=route){
        sorter.candidate=route;sorter.shown=now;return;
    }
    if(now-sorter.shown<350)return;
    pulse(route==LEFT?1000:2000);
    sorter.phase=route;sorter.until=now+1000;
}
// Controls: 0 stop, 1 simulate, 2 arm (authenticated live session only),
// 3 verified empty, 4 unknown/moving, 5 manual removal, 6 heartbeat, 7 frame.
static int update_sort(int op,int valid,unsigned bits,char *out,size_t size){
    xSemaphoreTake(guard,portMAX_DELAY);
    int64_t now=millis();
    tick(now);
    if(op==0)stop_sort(now);
    else if((op==1||op==2)&&!sorter.mode&&!disable_at){
        sorter.mode=op;sorter.phase=CLEAR;
    }else if(sorter.mode){
        if(op==3&&(sorter.phase==CLEAR||sorter.phase==VERIFY||sorter.phase==CHECK||sorter.phase==JAM||sorter.phase==SCAN||sorter.phase==READY)){
            if(!sorter.empty)sorter.first_empty=now;
            if(sorter.empty<4)sorter.empty++;
            if(sorter.phase==SCAN){sorter.phase=CLEAR;reset_vote();}
            if(sorter.empty>=4&&now-sorter.first_empty>=350&&(sorter.phase==CLEAR||sorter.phase==VERIFY)){
                if(!pwm&&sorter.mode==2){
                    pulse(1500);sorter.phase=CENTER;sorter.until=now+500;
                }else sorter.phase=READY;
                reset_vote();sorter.empty=0;
            }
        }else if(op==5){
            if((sorter.phase==JAM||sorter.phase==CHECK)&&sorter.empty>=4&&now-sorter.first_empty>=350){
                reset_vote();sorter.phase=CLEAR;sorter.empty=0;
            }
        }else if(op!=6){
            sorter.empty=0;
            if(op==4&&sorter.phase==SCAN){
                sorter.phase=sorter.hits||sorter.uncertain?CHECK:READY;reset_vote();
            }
            if(op==7)vote(now,valid,bits);
        }
    }
    sorter.contact=now;
    int phase=sorter.phase;
    if(out)snprintf(out,size,"%s %s %d %d %d",sorter.mode==2?"AUTO":sorter.mode?"SIM":"OFF",
        names[phase],sorter.frames,sorter.hits,pwm);
    xSemaphoreGive(guard);
    return phase;
}
