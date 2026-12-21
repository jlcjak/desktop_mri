#include "sequence.h"
#include <string.h>
#include <limits.h>

_Static_assert((TRAIN_SIDE_US*ADC_MHZ)%4==0,"align capture windows");
_Static_assert(MAX_PEAK*2>MAX_SHOT_US+550,"detector buffer");
_Static_assert(MAX_SHOT_US>=FIRST_US+2*TRAIN_MAX_TAU+(TRAIN_MAX_COUNT-1)*ECHO_GAP_US+TRAIN_SIDE_US+TAIL_US,"timing");
_Static_assert(RX_WORDS*4>=(MAX_PRE_US+MAX_POST_US+TAIL_US)*ADC_MHZ,"legacy frame");

static void enable(plan_t *p,int start,int stop,uint32_t mask){
    for(int t=start;t<stop;t++) p->gate[t/10]|=mask<<(3*(t%10));
}
typedef struct {int used,last;} runs_t;
static bool emit(plan_t *p,runs_t *r,int end,int pin){
    /* 32-bit words contain two little-endian 16-bit runs. Lowest bit out
       first, then 15-bit duration minus three (including final JMP). */
    if(end<r->last+3)return false;
    while(end>r->last){
        int n=end-r->last;
        if(n>32770)n=n<32773?n-3:32770;
        if(r->used>=2*RF_WORDS||n<3)return false;
        uint32_t data=(uint32_t)(2*(n-3)+pin);
        p->tx[r->used/2]|=data<<(16*(r->used&1));
        r->used++;r->last+=n;
    }
    return true;
}
static bool burst(plan_t *p,runs_t *r,int centre,int width,int quadrant){
    int start=centre*SYS_MHZ-width*(SYS_MHZ/2), end=start+width*SYS_MHZ;
    uint32_t ph=p->dds_step*(uint32_t)start+((uint32_t)quadrant<<30);
    int tick=start;
    while(tick<end){
        /* Exact DDS transition, skipping over a constant half-period. */
        const unsigned n=1u+(0x7fffffffu-(ph&0x7fffffffu))/p->dds_step;
        int stop=tick+(int)n;
        if(stop>end)stop=end;
        /* Drop only a fractional high sliver at the edge of a burst.
           At most two 132 MHz clocks can be lost at either end. */
        if(!(ph>>31)&&stop-tick>=3){
            if(!emit(p,r,tick,0)||!emit(p,r,stop,1))return false;
        }
        ph+=(uint32_t)(stop-tick)*p->dds_step;
        tick=stop;
    }
    enable(p,start/SYS_MHZ-3,(end+SYS_MHZ-1)/SYS_MHZ+3,1u);
    return true;
}
static void gradient(plan_t *p,int centre180,int width,uint32_t mask){
    int first=(width<0?FIRST_US:centre180)+GUARD_US;
    int duration=width<0?-width:width;
    enable(p,first,first+duration,mask);
}
bool compile_plan(const shot_t *s,plan_t *p){
    if(!s||!p||s->mode<NOISE||s->mode>TRAIN||s->phase<0||s->phase>3) return false;
    if(s->hz<1100000||s->hz>2000000||s->width<2||s->width>MAX_T90) return false;
    if(s->mode==TRAIN){
        if(s->tau<1500||s->tau>TRAIN_MAX_TAU||s->width<20||s->width>TRAIN_MAX_WIDTH)return false;
        if(s->pre!=TRAIN_SIDE_US||s->post!=TRAIN_SIDE_US||(s->phase!=0&&s->phase!=2))return false;
        if(s->echoes!=1&&s->echoes!=4&&s->echoes!=8&&s->echoes!=16&&s->echoes!=24)return false;
    }else{
        if(s->echoes!=1||s->pre<0||s->pre>MAX_PRE_US||s->post<16||s->post>MAX_POST_US)return false;
        if(s->tau<650||s->tau>MAX_TAU)return false;
        if(s->mode!=ECHO&&(s->a||s->t||s->pre>FIRST_US-64))return false;
    }
    int limit=s->tau-2*GUARD_US;
    if(s->t< -limit||s->t>limit||s->a< -limit||s->a>limit)return false;
    memset(p,0,sizeof *p);
    p->dds_step=(uint32_t)((((uint64_t)s->hz<<32)+SYS_MHZ*500000u)/(SYS_MHZ*1000000u));
    runs_t r={0,0};
    p->centre_us=FIRST_US;
    if(s->mode!=NOISE&&!burst(p,&r,FIRST_US,s->width,s->phase))return false;
    if(s->mode==ECHO||s->mode==TRAIN){
        static const int q[8]={1,1,0,1,0,0,1,0};
        if(!burst(p,&r,FIRST_US+s->tau,2*s->width,q[0]))return false;
        gradient(p,FIRST_US+s->tau,s->t,2u);
        gradient(p,FIRST_US+s->tau,s->a,4u);
        p->centre_us=FIRST_US+2*s->tau;
        for(int j=1;j<s->echoes;j++){
            int t=p->centre_us+j*ECHO_GAP_US-ECHO_GAP_US/2;
            if(!burst(p,&r,t,2*s->width,q[j%8]))return false;
        }
    }
    p->first_sample=(p->centre_us-s->pre)*ADC_MHZ;
    int points=(s->pre+s->post)*ADC_MHZ;
    p->count=points*s->echoes;
    p->duration_us=p->centre_us+(s->echoes-1)*ECHO_GAP_US+s->post+TAIL_US;
    p->rx_words=(p->count+ADC_MHZ*TAIL_US+3)/4;
    p->gate_words=(p->duration_us+9)/10;
    for(int j=0;j<s->echoes;j++){
        /* The first IN reads sample zero eight clocks after the start.
           The subsequent loops count *uncaptured* conversions only. */
        int skip=j?ECHO_GAP_US*ADC_MHZ-points-4:p->first_sample-3;
        int count=j==s->echoes-1?4*p->rx_words-j*points:points;
        if(skip<1||count<1||count%4)return false;
        p->window[p->window_words++]=(uint32_t)skip;
        p->window[p->window_words++]=(uint32_t)(count-1);
    }
    p->window[p->window_words++]=0;
    /* Last run holds low beyond the last read. A few all-low words
       guarantee the initial FIFO prefill even for a short noise shot. */
    if(!emit(p,&r,(p->duration_us+720)*SYS_MHZ,0))return false;
    p->rf_words=(r.used+1)/2;
    if(p->rf_words<4)p->rf_words=4;
    return p->rf_words<=RF_WORDS&&p->rx_words<=RX_WORDS&&p->gate_words<=GATE_WORDS
        && p->window_words<=WINDOW_WORDS&&p->duration_us<=MAX_SHOT_US&&p->count<=p->rx_words*4;
}
uint8_t step_pattern(unsigned index){
    static const uint8_t sequence[8]={8,12,4,6,2,3,1,9};
    return sequence[index&7];
}
uint32_t frame_check(const uint8_t *buf,int n){
    uint32_t crc=0xffffffffu;
    static const uint32_t lut[16]={
        0x00000000,0x1db71064,0x3b6e20c8,0x26d930ac,
        0x76dc4190,0x6b6b51f4,0x4db26158,0x5005713c,
        0xedb88320,0xf00f9344,0xd6d6a3e8,0xcb61b38c,
        0x9b64c2b0,0x86d3d2d4,0xa00ae278,0xbdbdf21c};
    for(int i=0;i<n;++i){
        crc^=buf[i];
        crc=(crc>>4)^lut[crc&15u];
        crc=(crc>>4)^lut[crc&15u];
    }
    return ~crc;
}

