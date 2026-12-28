#include "driver/spi_master.h"
#include "driver/gpio.h"
#include "esp_attr.h"
#include "lcdfont.h"

// SPI2, panel wiring and power-on registers from the kit's V4 LCD driver.
static spi_device_handle_t panel;
static DMA_ATTR uint8_t strip[240*8*2];
static void write_spi(int dc,const void *p,size_t len){
    ESP_ERROR_CHECK(gpio_set_level(47,dc));
    spi_transaction_t tx={.length=len*8,.tx_buffer=p};
    if(len<=4){
        tx.flags=SPI_TRANS_USE_TXDATA;
        memcpy(tx.tx_data,p,len);
    }
    ESP_ERROR_CHECK(spi_device_polling_transmit(panel,&tx));
}
static void cmd(uint8_t c){write_spi(0,&c,1);}
static void data8(uint8_t v){write_spi(1,&v,1);}
static void panel_init(void){
    spi_bus_config_t bus={.mosi_io_num=11,.miso_io_num=-1,.sclk_io_num=12,
        .quadwp_io_num=-1,.quadhd_io_num=-1,.max_transfer_sz=sizeof strip};
    ESP_ERROR_CHECK(spi_bus_initialize(SPI2_HOST,&bus,SPI_DMA_CH_AUTO));
    spi_device_interface_config_t dev={.clock_speed_hz=40000000,.spics_io_num=48,.queue_size=1};
    ESP_ERROR_CHECK(spi_bus_add_device(SPI2_HOST,&dev,&panel));
    gpio_config_t pins={.mode=GPIO_MODE_OUTPUT,.pin_bit_mask=(1ULL<<47)|(1ULL<<40)|(1ULL<<21)};
    ESP_ERROR_CHECK(gpio_config(&pins));
    gpio_set_level(40,0);
    gpio_set_level(21,0);vTaskDelay(pdMS_TO_TICKS(100));
    gpio_set_level(21,1);vTaskDelay(pdMS_TO_TICKS(200));
    cmd(0x11);vTaskDelay(pdMS_TO_TICKS(120));
    cmd(0xB2);
    data8(0x0C);
    data8(0x0C);
    data8(0x00);
    data8(0x33);
    data8(0x33);

    cmd(0x35);
    data8(0x00);

    cmd(0x36);
    data8(0x70);
    data8(0xA0);

    cmd(0x3A);
    data8(0x05);

    cmd(0xB7);
    data8(0x35);

    cmd(0xBB);
    data8(0x2D);

    cmd(0xC0);
    data8(0x2C);

    cmd(0xC2);
    data8(0x01);

    cmd(0xC3);
    data8(0x15);

    cmd(0xC4);
    data8(0x20);

    cmd(0xC6);
    data8(0x0F);

    cmd(0xD0);
    data8(0xA4);
    data8(0xA1);

    cmd(0xD6);
    data8(0xA1);

    cmd(0xE0);
    data8(0x70);
    data8(0x05);
    data8(0x0A);
    data8(0x0B);
    data8(0x0A);
    data8(0x27);
    data8(0x2F);
    data8(0x44);
    data8(0x47);
    data8(0x37);
    data8(0x14);
    data8(0x14);
    data8(0x29);
    data8(0x2F);

    cmd(0xE1);
    data8(0x70);
    data8(0x07);
    data8(0x0C);
    data8(0x08);
    data8(0x08);
    data8(0x04);
    data8(0x2F);
    data8(0x33);
    data8(0x46);
    data8(0x18);
    data8(0x15);
    data8(0x15);
    data8(0x2B);
    data8(0x2D);

    cmd(0x21);
    cmd(0x29);
    cmd(0x2C);


}
static int panel_active;
static void draw(const uint8_t *image,const char *label,uint16_t accent){
    const uint8_t range[]={0,0,0,239};
    cmd(0x2a);write_spi(1,range,4);
    cmd(0x2b);write_spi(1,range,4);
    cmd(0x2c);
    int width=strlen(label)*16;
    for(int y=0;y<240;y++){
        uint8_t *out=strip+480*(y%8);
        for(int x=0;x<240;x++){
            uint16_t color=0x08e4;
            if(image&&y<208&&x>=16&&x<224){
                const uint8_t *p=image+3*((y*256/208)*256+(x-16)*256/208);
                color=((p[0]&248)<<8)|((p[1]&252)<<3)|(p[2]>>3);
            }else if(image&&y<208&&(x<5||x>=235))color=accent;
            int ty=y-(image?208:104),tx=x-(240-width)/2;
            if(ty>=0&&ty<32&&tx>=0&&tx<width){
                int ch=label[tx/16]-32;
                if(ascii_3216[ch][2*ty+(tx%16)/8]&(1<<(tx%8)))color=accent;
            }
            *out++=color>>8;*out++=color;
        }
        if((y%8)==7)write_spi(1,strip,sizeof strip);
    }
    gpio_set_level(40,1);
    panel_active=image!=NULL;
}
static void display_card(const uint8_t *image,int valid,unsigned bits){
    char tag[16]="NG";
    if(bits&1)strcat(tag," CUT");
    if(bits&2)strcat(tag," DOT");
    if(bits&4)strcat(tag," FOLD");
    draw(image,!valid?"REVIEW":bits?tag:"OK",!valid?0xfe60:bits?0xfa08:0x37f1);
}
