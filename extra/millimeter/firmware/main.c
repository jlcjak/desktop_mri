/* mm-2 • Prototype USB instrument. USB CDC control, finite hardware-timed shots only.
 * Never use on people or animals. There is NO cover sensor or hardware safety
 * interlock. Disconnect external power before touching J6, J7 or the wire.
 */
#include "pico/stdlib.h"
#include "pico/stdio_usb.h"
#include "hardware/clocks.h"
#include "hardware/watchdog.h"
#include "hardware/dma.h"
#include "hardware/adc.h"
#include "hardware/pio.h"
#include "hardware/structs/pio.h"
#include "scan.pio.h"
#include "sequence.h"
#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#include <errno.h>

#define BUS pio0
enum { PIN_CLOCK=0, PIN_DATA=1, PIN_TX=9, PIN_ARM=10, PIN_T=11, PIN_A=12, PIN_JACK_N=13,
       PIN_RX_EN=14, MOTOR=16, PIN_LED=25, PIN_PEAK=26 };
enum { SM_ADC=0, SM_RF=1, SM_GATE=2, ADC_CH=0, RF_CH=1, GATE_CH=2, PEAK_CH=3, WINDOWS_CH=4, DMA_COUNT=5 };
#define SMASK 7u
#define ACTIVE_PINS ((1u<<PIN_TX)|(7u<<PIN_ARM)|(1u<<PIN_CLOCK))
#define MOTOR_MASK (15u<<MOTOR)
static int dma[DMA_COUNT];
static uint entry[3];
static pio_sm_config config[3];
static plan_t plan;
static uint32_t samples[RX_WORDS] __attribute__((aligned(4)));
static uint16_t peaks[MAX_PEAK];
static uint64_t armed_until,next_run;
static bool rx_alive;
static uint32_t step_index;
static uint32_t frames;
static bool power(void){ return !gpio_get(PIN_JACK_N); }
static bool armed(void){ return time_us_64()<armed_until && power() && stdio_usb_connected(); }

static void output_low(uint pin){
    gpio_init(pin);
    gpio_put(pin,0);
    gpio_set_dir(pin,GPIO_OUT);
}
static void pins_low(void) {
    // All PIO-controlled outputs share one PIO unit. Stop the clocks, then
    // write explicit pad values with an idle state machine.
    pio_set_sm_mask_enabled(BUS,SMASK,false);
    pio_sm_set_pins_with_mask(BUS,SM_RF,0,ACTIVE_PINS);
    gpio_put_masked(MOTOR_MASK,0);
}
static void disarm(void){
    armed_until=0;
    pins_low();
    gpio_put(PIN_LED,0);
}
static void init_bus(void){
    for(int pin=MOTOR;pin<MOTOR+4;pin++) output_low(pin);
    output_low(PIN_RX_EN);
    output_low(PIN_LED);
    gpio_init(PIN_JACK_N);
    gpio_set_dir(PIN_JACK_N,GPIO_IN);
    gpio_pull_up(PIN_JACK_N);
    adc_init();
    adc_gpio_init(PIN_PEAK);
    adc_select_input(0);
    adc_set_clkdiv(0);
    adc_fifo_setup(true,true,1,true,false);
    pio_claim_sm_mask(BUS,SMASK);
    entry[SM_ADC]=pio_add_program(BUS,&converter_program);
    entry[SM_RF]=pio_add_program(BUS,&carrier_program);
    entry[SM_GATE]=pio_add_program(BUS,&gates_program);
    config[SM_ADC]=converter_program_get_default_config(entry[SM_ADC]);
    sm_config_set_sideset_pins(&config[SM_ADC],PIN_CLOCK);
    sm_config_set_in_pins(&config[SM_ADC],PIN_DATA);
    sm_config_set_in_shift(&config[SM_ADC],true,true,32);
    // TX FIFO holds the skip and capture lengths. RX collects bytes.
    config[SM_RF]=carrier_program_get_default_config(entry[SM_RF]);
    sm_config_set_out_pins(&config[SM_RF],PIN_TX,1);
    sm_config_set_out_shift(&config[SM_RF],true,true,32);
    sm_config_set_fifo_join(&config[SM_RF],PIO_FIFO_JOIN_TX);
    config[SM_GATE]=gates_program_get_default_config(entry[SM_GATE]);
    sm_config_set_out_pins(&config[SM_GATE],PIN_ARM,3);
    sm_config_set_out_shift(&config[SM_GATE],true,false,32);
    sm_config_set_fifo_join(&config[SM_GATE],PIO_FIFO_JOIN_TX);
    sm_config_set_clkdiv_int_frac8(&config[SM_GATE],12,0);
    for(int i=0;i<3;i++) pio_sm_init(BUS,i,entry[i],&config[i]);
    pins_low();
    pio_sm_set_pindirs_with_mask(BUS,SM_RF,ACTIVE_PINS,ACTIVE_PINS);
    for(int pin=0;pin<=PIN_A;pin++){
        pio_gpio_init(BUS,pin);
        gpio_disable_pulls(pin);
        gpio_set_drive_strength(pin,GPIO_DRIVE_STRENGTH_4MA);
        gpio_set_slew_rate(pin,GPIO_SLEW_RATE_SLOW);
    }
    for(int i=0;i<DMA_COUNT;i++) dma[i]=dma_claim_unused_channel(true);
}
static void configure_dma(int ch,volatile void *dst,const volatile void *src,int words,uint dreq){
    dma_channel_config c=dma_channel_get_default_config(dma[ch]);
    bool input=ch==ADC_CH||ch==PEAK_CH;
    channel_config_set_transfer_data_size(&c,ch==PEAK_CH?DMA_SIZE_16:DMA_SIZE_32);
    channel_config_set_read_increment(&c,!input);
    channel_config_set_write_increment(&c,input);
    channel_config_set_dreq(&c,dreq);
    channel_config_set_high_priority(&c,true);
    dma_channel_configure(dma[ch],&c,dst,src,words,false);
}
static void halt_dma(void){
    pins_low();
    adc_run(false);
    for(int i=0;i<DMA_COUNT;i++) if(dma_channel_is_busy(dma[i]))dma_channel_abort(dma[i]);
    adc_fifo_drain();
}
static const char *capture(bool drive,bool train,int *peak,uint32_t *stamp){
    if(drive&&!armed())return "ARM";
    pins_low();
    for(int i=0;i<3;i++){
        pio_sm_init(BUS,i,entry[i],&config[i]);
        pio_sm_clear_fifos(BUS,i);
    }
    // Converter produces exactly rx_words. Windows end on 32-bit words.
    // The last window includes a short flush which is never sent as data.
    pio_sm_exec(BUS,SM_GATE,pio_encode_set(pio_x,0));
    adc_fifo_drain();
    configure_dma(ADC_CH,samples,&BUS->rxf[SM_ADC],plan.rx_words,pio_get_dreq(BUS,SM_ADC,false));
    configure_dma(RF_CH,&BUS->txf[SM_RF],plan.tx,plan.rf_words,pio_get_dreq(BUS,SM_RF,true));
    configure_dma(GATE_CH,&BUS->txf[SM_GATE],plan.gate,plan.gate_words,pio_get_dreq(BUS,SM_GATE,true));
    configure_dma(PEAK_CH,peaks,&adc_hw->fifo,MAX_PEAK,DREQ_ADC);
    configure_dma(WINDOWS_CH,&BUS->txf[SM_ADC],plan.window,plan.window_words,pio_get_dreq(BUS,SM_ADC,true));
    adc_hw->fcs |= ADC_FCS_OVER_BITS | ADC_FCS_UNDER_BITS;
    uint32_t dmamask=0;
    for(int i=0;i<DMA_COUNT;i++)dmamask|=1u<<dma[i];
    dma_start_channel_mask(dmamask);
    uint64_t limit=time_us_64()+500;
    while(pio_sm_get_tx_fifo_level(BUS,SM_RF)<4 || pio_sm_get_tx_fifo_level(BUS,SM_GATE)<4 ||
          pio_sm_get_tx_fifo_level(BUS,SM_ADC)<3){
        if(time_us_64()>limit){halt_dma();return "PREFILL";}
    }
    pio_sm_exec(BUS,SM_RF,pio_encode_pull(false,true));
    BUS->fdebug=0xffffffff;
    if(drive&&!armed()){halt_dma();return "POWER";}
    adc_run(true);
    uint64_t start=time_us_64();
    *stamp=(uint32_t)start;
    next_run=start+(train?TRAIN_MIN_TR_US:MIN_TR_US);
    pio_enable_sm_mask_in_sync(BUS,SMASK);
    int checked=0;
    while(dma_channel_is_busy(dma[ADC_CH])){
        if(time_us_64()-start>(uint)plan.duration_us+500u){halt_dma();return "TIMEOUT";}
        if(drive&&!power()){halt_dma();return "POWER";}
        // A software abort path only, NOT independent protection. ADC0
        // samples the existing tank detector. The detector must be calibrated.
        if(train){
            int end=MAX_PEAK-(int)dma_hw->ch[dma[PEAK_CH]].transfer_count;
            if(end>=MAX_PEAK){halt_dma();return "PEAKDMA";}
            while(checked+1<end){
                if(((volatile uint16_t*)peaks)[checked++]>=3850u){
                    halt_dma();return "DETECTOR";
                }
            }
        }
    }
    uint32_t dbg=BUS->fdebug;
    bool short_frame=dma_channel_is_busy(dma[GATE_CH])||dma_channel_is_busy(dma[RF_CH])
                     ||dma_channel_is_busy(dma[WINDOWS_CH]);
    bool peak_bad=adc_hw->fcs&(ADC_FCS_OVER_BITS|ADC_FCS_UNDER_BITS);
    pins_low();
    adc_run(false);
    int read=MAX_PEAK-(int)dma_hw->ch[dma[PEAK_CH]].transfer_count;
    halt_dma();
    if(short_frame||read<32||read>=MAX_PEAK||peak_bad)return "SHORT";
    if(dbg&((1u<<(PIO_FDEBUG_TXSTALL_LSB+SM_ADC))|(1u<<(PIO_FDEBUG_TXSTALL_LSB+SM_RF))|
            PIO_FDEBUG_TXOVER_BITS|PIO_FDEBUG_RXUNDER_BITS))return "TIMING";
    if(dbg&(1u<<(PIO_FDEBUG_RXSTALL_LSB+SM_ADC)))return "OVERRUN";
    int pk=0;
    for(int i=0;i<read;i++)if(peaks[i]>pk)pk=peaks[i];
    if(pk>4095||(train&&pk>=3850))return "DETECTOR";
    *peak=pk;
    return NULL;
}
static void report_error(const char *s){disarm();printf("ERR %s\n",s);}
static bool hold_phase(unsigned duration_ms){
    // Let the rotor settle into its last stable phase. The arm and power
    // checks remain active. All windings go open before the next RF shot.
    gpio_put_masked(MOTOR_MASK,(uint32_t)step_pattern(step_index)<<MOTOR);
    for(unsigned t=0;t<duration_ms;++t){
        if(!armed()){report_error("POWER");return false;}
        watchdog_update();
        sleep_ms(1);
    }
    return true;
}
static bool integers(char *s,int *out,int n){
    for(int i=0;i<n;i++){
        while(*s==' ')s++;
        if(!*s)return false;
        errno=0;
        char *end;
        long v=strtol(s,&end,10);
        if(errno||s==end||(*end&&*end!=' ')||v< -2000000L||v>2000000L)return false;
        out[i]=(int)v;
        s=end;
    }
    return *s==0;
}
static void command(char *line){
    if(!strcmp(line,"HELLO")){
        printf("LEAF 1 %u %u %u %u %u %u\n",clock_get_hz(clk_sys),ADC_MHZ*1000000u,
               (uint)power(),(uint)armed(),(uint)rx_alive,step_index);
    }else if(!strcmp(line,"CAPS")){
        printf("MM 2 %u %u %u %u 11010010 %u\n",TRAIN_MAX_COUNT,ECHO_GAP_US,TRAIN_SIDE_US,TRAIN_SIDE_US,TRAIN_MIN_TR_US);
    }else if(!strcmp(line,"OFF")){
        disarm();
        printf("OK OFF\n");
    }else if(!strcmp(line,"ARM COVERED")){
        if(!power()||!rx_alive){report_error("POWER");return;}
        armed_until=time_us_64()+60000000u;
        gpio_put(PIN_LED,1);
        printf("OK ARMED\n");
    }else if(!strncmp(line,"MOVE ",5)){
        int v[2];
        if(!integers(line+5,v,2)||v[0]<1||v[0]>512||v[1]<1800||v[1]>8000){
            report_error("MOVE");return;
        }
        if(!armed()){report_error("ARM");return;}
        // Always approach in one direction. Slew gradually out of and back to rest.
        if(!hold_phase(12))return;
        for(int i=0;i<v[0];i++){
            if(!armed()){report_error("POWER");return;}
            int d=i<v[0]-1-i?i:v[0]-1-i;
            int extra=d>=16?0:((16-d)*v[1])/16;
            gpio_put_masked(MOTOR_MASK,(uint32_t)step_pattern(++step_index)<<MOTOR);
            watchdog_update();
            sleep_us(v[1]+extra);
        }
        if(!hold_phase(25))return;
        gpio_put_masked(MOTOR_MASK,0);
        next_run=time_us_64()+250000;
        printf("OK MOVE %u\n",step_index);
    }else if(!strncmp(line,"SHOT ",5)||!strncmp(line,"TRAIN ",6)){
        bool train=line[0]=='T';
        int v[9]={0};
        if(!integers(line+(train?6:5),v,train?7:9)){report_error("FORMAT");return;}
        shot_t s=train?(shot_t){TRAIN,v[0],v[1],v[2],v[3],v[4],v[5],TRAIN_SIDE_US,TRAIN_SIDE_US,v[6]}
                      :(shot_t){v[0],v[1],v[2],v[3],v[4],v[5],v[6],v[7],v[8],1};
        if(!train&&(s.mode<NOISE||s.mode>ECHO)){report_error("MODE");return;}
        bool drive=s.mode!=NOISE;
        if(!rx_alive||(drive&&!armed())){report_error("ARM");return;}
        if(!compile_plan(&s,&plan)){report_error("RANGE");return;}
        while(time_us_64()<next_run){
            if(!stdio_usb_connected()||(drive&&!armed())){report_error("POWER");return;}
            sleep_ms(1);
        }
        int peak=0;
        uint32_t stamp;
        const char *failure=capture(drive,train,&peak,&stamp);
        if(failure){report_error(failure);return;}
        uint8_t *bytes=(uint8_t*)samples;
        uint32_t crc=frame_check(bytes,plan.count);
        ++frames;
        if(train){
            printf("ECHOES %u %d %d %d %u %d %u %d %d %d %d %d %08x\n",frames,plan.count,plan.first_sample,
                plan.centre_us,plan.dds_step,peak,stamp,s.width,s.t,s.a,s.phase,s.echoes,crc);
        }else{
            printf("DATA %u %d %d %d %u %d %08x\n",frames,plan.count,plan.first_sample,
                plan.centre_us,plan.dds_step,peak,crc);
        }
        stdio_put_string((const char*)bytes,plan.count,false,false);
        stdio_put_string("\n",1,false,false);
        stdio_flush();
    }else report_error("COMMAND");
}
int main(void){
    set_sys_clock_khz(SYS_MHZ*1000u,true);
    init_bus();
    stdio_init_all();
    watchdog_enable(2500,true);
    char line[99];int used=0;bool drop=false;
    for(;;){
        watchdog_update();
        bool connected=stdio_usb_connected();
        if(!connected){
            if(rx_alive||armed_until){
                disarm();gpio_put(PIN_RX_EN,0);rx_alive=false;
            }
            used=0;drop=false;sleep_ms(5);continue;
        }
        if(!rx_alive){
            gpio_put(PIN_RX_EN,1);
            sleep_ms(20);
            rx_alive=true;
        }
        if(armed_until&&!armed())disarm();
        int c=getchar_timeout_us(1000);
        if(c==PICO_ERROR_TIMEOUT)continue;
        if(c=='\r')continue;
        if(c=='\n'){
            line[used]=0;
            if(drop)report_error("LINE");
            else if(used)command(line);
            used=0;drop=false;
        }else if(c<32 || c>126 || used>=(int)sizeof(line)-1) drop=true;
        else line[used++]=(char)c;
    }
}
