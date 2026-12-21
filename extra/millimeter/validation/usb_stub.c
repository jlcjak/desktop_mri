/* Test double for the pins, clocks and USB. The parser and dispatch are
   included verbatim from firmware/main.c at test time by virtual.py. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <stdbool.h>
#include <errno.h>
#include <assert.h>
#include <stdarg.h>
#include "sequence.h"
typedef unsigned int uint;
enum {PIN_LED=25,MOTOR=16,MOTOR_MASK=15<<16,clk_sys=0};
static uint64_t armed_until,next_run,now;
static bool rx_alive,connected,external;
static uint32_t step_index,frames;
static int detector,count;
static uint8_t bytes_out[RX_WORDS*4+256];
static plan_t plan;
static uint8_t samples[RX_WORDS*4];
static int nget;
static uint64_t time_us_64(void){return now;}
static bool power(void){return external;}
static bool stdio_usb_connected(void){return connected;}
static bool armed(void){return now<armed_until&&power()&&stdio_usb_connected();}
static void disarm(void){armed_until=0;}
static void sleep_ms(int m){now+=(uint64_t)m*1000;}
static void sleep_us(int m){now+=(uint64_t)m;}
static void watchdog_update(void){}
static void gpio_put(int p,int v){(void)p;(void)v;}
static void gpio_put_masked(int p,int v){(void)p;(void)v;}
static unsigned clock_get_hz(int c){(void)c;return 132000000;}
static void stdio_put_string(const char *s,int n,bool newline,bool cr){
    (void)newline;(void)cr;
    assert(count+n<(int)sizeof bytes_out);
    memcpy(bytes_out+count,s,n);count+=n;
}
static void stdio_flush(void){}
static int textout(const char *s,...){
    va_list v;
    va_start(v,s);
    int n=vsnprintf((char*)bytes_out+count,sizeof(bytes_out)-count,s,v);
    va_end(v);
    assert(n>=0&&count+n<(int)sizeof bytes_out);count+=n;return n;
}
static const char *capture(bool drive,bool train,int *peak,uint32_t *stamp){
    if(drive&&!armed())return "ARM";
    if(nget!=plan.count)return "MODEL_SIZE";
    if(train&&detector>=3850)return "DETECTOR";
    *peak=detector;*stamp=(uint32_t)now;
    next_run=now+(train?250000:100000);
    now+=plan.duration_us;
    return NULL;
}
#define printf textout
#include "dispatch.inc"
#undef printf
void boot_virtual(void){
    rx_alive=connected=external=true;
    step_index=0;frames=0;
    now=next_run=armed_until=0;
}
int transact(char *cmd,const unsigned char *body,int n,int peak,int ext,uint64_t t,void *dst){
    assert(n<=(int)sizeof samples&&t>=now);
    now=t;external=(ext!=0);
    if(!armed())disarm();
    if(n)memcpy(samples,body,n);
    nget=n;detector=peak;count=0;
    if(strlen(cmd)>=99)report_error("LINE");
    else if(*cmd)command(cmd);
    memcpy(dst,bytes_out,count);
    return count;
}
uint64_t virtual_time(void){return now;}
uint32_t get_steps(void){return step_index;}
uint32_t get_frames(void){return frames;}
int virtual_armed(void){return armed();}

