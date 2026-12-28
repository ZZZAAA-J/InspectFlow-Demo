#include "esp_system.h"
#include "esp_wifi.h"
#include "esp_event.h"
#include "esp_netif.h"
#include "esp_log.h"
#include "lwip/sockets.h"
#include "lwip/tcp.h"
#include "freertos/event_groups.h"

static EventGroupHandle_t flags;
static esp_netif_t *sta;
static char ticket[33];
static int retries;
static void on_net(void *arg,esp_event_base_t base,int32_t id,void *data){
    if(base==IP_EVENT){
        retries=0;
        xEventGroupSetBits(flags,1);
    }else if(id==WIFI_EVENT_STA_DISCONNECTED){
        xEventGroupClearBits(flags,1);
        printf("OFFLINE %u\n",((wifi_event_sta_disconnected_t*)data)->reason);
        if(++retries<=5)esp_wifi_connect();
        else xEventGroupSetBits(flags,2);
    }
}
static int receive_all(int fd,void *buf,int n){
    uint8_t *p=buf;
    while(n>0){
        int k=recv(fd,p,n,0);
        if(k<=0)return 0;
        p+=k;n-=k;
    }
    return 1;
}
static int reply(int fd,const char *str){
    int n=strlen(str);
    while(n>0){
        int k=send(fd,str,n,0);
        if(k<=0)return 0;
        str+=k;n-=k;
    }
    return 1;
}
static void client(int fd){
    char key[32];
    if(!receive_all(fd,key,32)||memcmp(key,ticket,32)||!reply(fd,"EDGE9\n"))return;
    draw(NULL,"WAIT CARD",0x07ff);
    unsigned last_id=0;
    int last_phase=-1;
    for(;;){
        fd_set read_set;FD_ZERO(&read_set);FD_SET(fd,&read_set);
        struct timeval ttl={.tv_sec=1,.tv_usec=500000};
        int ready=select(fd+1,&read_set,NULL,NULL,&ttl);
        if(ready<0)return;
        if(!ready){
            update_sort(0,0,0,NULL,0);
            draw(NULL,"WAIT CARD",0x07ff);
            return;
        }
        uint32_t h[3];
        if(!receive_all(fd,h,sizeof h))return;
        unsigned id=ntohl(h[0]),len=ntohl(h[1]),crc=ntohl(h[2]);
        if(!id||id<=last_id)return;
        last_id=id;
        if(len==0){
            if(crc<0x534f0000u||crc>0x534f0006u)return;
            int op=crc-0x534f0000u;
            char state[64],line[96];
            int phase=update_sort(op,0,0,state,sizeof state);
            if(op!=6&&(phase!=last_phase||panel_active)){
                char title[16];
                snprintf(title,sizeof title,"%s %s",state[0]=='A'?"AUTO":state[0]=='S'?"SIM":"OFF",names[phase]);
                draw(NULL,phase==OFF?"WAIT CARD":title,phase==CHECK||phase==JAM?0xfe60:0x07ff);
                last_phase=phase;
            }
            snprintf(line,sizeof line,"S %u %s\n",id,state);
            if(!reply(fd,line))return;
            continue;
        }
        if(len<64||len>MAX_JPG){reply(fd,"ERR LENGTH\n");return;}
        if(!receive_all(fd,jpg,len))return;
        if(esp_rom_crc32_le(0,jpg,len)!=crc){reply(fd,"ERR CRC\n");return;}
        run(id,len);
        if(!reply(fd,result)||result[0]!='R')return;
    }
}
static void serve(void){
    for(;;){
        EventBits_t b=xEventGroupWaitBits(flags,3,pdFALSE,pdFALSE,portMAX_DELAY);
        if(b&2){puts("WIFI FAILED");return;}
        esp_netif_ip_info_t info;
        if(esp_netif_get_ip_info(sta,&info)!=ESP_OK||!info.ip.addr)continue;
        int sock=socket(AF_INET,SOCK_STREAM,IPPROTO_TCP);
        if(sock<0){puts("ERR SOCKET");return;}
        int one=1;
        setsockopt(sock,SOL_SOCKET,SO_REUSEADDR,&one,sizeof one);
        struct sockaddr_in addr={.sin_family=AF_INET,.sin_port=htons(8765),.sin_addr.s_addr=info.ip.addr};
        if(bind(sock,(struct sockaddr*)&addr,sizeof addr)||listen(sock,1)){
            close(sock);puts("ERR BIND");return;
        }
        draw(NULL,"WIFI READY",0x07ff);
        printf("LISTEN " IPSTR " " IPSTR "\n",IP2STR(&info.ip),IP2STR(&info.gw));
        fflush(stdout);
        while(xEventGroupGetBits(flags)&1){
            fd_set f;FD_ZERO(&f);FD_SET(sock,&f);
            struct timeval t={.tv_sec=1};
            int n=select(sock+1,&f,NULL,NULL,&t);
            if(n<0)break;
            if(!n)continue;
            struct sockaddr_in peer;
            socklen_t sz=sizeof peer;
            int fd=accept(sock,(struct sockaddr*)&peer,&sz);
            if(fd<0)continue;
            if(peer.sin_addr.s_addr==info.gw.addr){
                struct timeval timeout={.tv_sec=1};
                setsockopt(fd,SOL_SOCKET,SO_RCVTIMEO,&timeout,sizeof timeout);
                setsockopt(fd,SOL_SOCKET,SO_SNDTIMEO,&timeout,sizeof timeout);
                setsockopt(fd,IPPROTO_TCP,TCP_NODELAY,&one,sizeof one);
                client(fd);
                update_sort(0,0,0,NULL,0);
                draw(NULL,"WAIT LINK",0x07ff);
            }
            close(fd);
        }
        close(sock);
    }
}
static void connect_net(char *line){
    wifi_config_t cfg={0};
    int a=0,b=0;
    if(sscanf(line,"NET %d %d %32s",&a,&b,ticket)!=3||a<1||a>32||b<8||b>63||strlen(ticket)!=32){
        puts("ERR NET");return;
    }
    puts("CREDENTIALS");fflush(stdout);
    if(uart_read_bytes(0,cfg.sta.ssid,a,pdMS_TO_TICKS(3000))!=a||
       uart_read_bytes(0,cfg.sta.password,b,pdMS_TO_TICKS(3000))!=b){
        puts("ERR CONFIG");return;
    }
    cfg.sta.threshold.authmode=WIFI_AUTH_WPA2_PSK;
    flags=xEventGroupCreate();
    if(!flags)abort();
    esp_log_level_set("wifi",ESP_LOG_WARN);
    ESP_ERROR_CHECK(esp_netif_init());
    ESP_ERROR_CHECK(esp_event_loop_create_default());
    sta=esp_netif_create_default_wifi_sta();
    wifi_init_config_t init=WIFI_INIT_CONFIG_DEFAULT();
    init.nvs_enable=0;
    ESP_ERROR_CHECK(esp_wifi_init(&init));
    ESP_ERROR_CHECK(esp_wifi_set_storage(WIFI_STORAGE_RAM));
    ESP_ERROR_CHECK(esp_event_handler_register(WIFI_EVENT,WIFI_EVENT_STA_DISCONNECTED,on_net,NULL));
    ESP_ERROR_CHECK(esp_event_handler_register(IP_EVENT,IP_EVENT_STA_GOT_IP,on_net,NULL));
    ESP_ERROR_CHECK(esp_wifi_set_mode(WIFI_MODE_STA));
    ESP_ERROR_CHECK(esp_wifi_set_config(WIFI_IF_STA,&cfg));
    memset(&cfg,0,sizeof cfg);
    ESP_ERROR_CHECK(esp_wifi_start());
    ESP_ERROR_CHECK(esp_wifi_set_ps(WIFI_PS_NONE));
    ESP_ERROR_CHECK(esp_wifi_connect());
    draw(NULL,"JOIN WIFI",0x07ff);
    serve();
    esp_restart();
}
