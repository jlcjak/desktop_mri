#include "sequence.h"
#include <string.h>
#include <limits.h>

static void enable(plan_t *p,int start,int stop,uint32_t mask){
    for(int t=start;t<stop;t++) p->gate[t/10]|=mask<<(3*(t%10));
}
static void burst(plan_t *p,int centre,int width,int quadrant){
    int start=centre*SYS_MHZ-width*(SYS_MHZ/2), end=start+width*SYS_MHZ;
    uint32_t ph=p->dds_step*(uint32_t)start+((uint32_t)quadrant<<30);
    for(int tick=start;tick<end;tick++){
        if(!(ph>>31)) p->tx[tick>>5]|=1u<<(tick&31);
        ph+=p->dds_step;
    }
    enable(p,start/SYS_MHZ-3,(end+SYS_MHZ-1)/SYS_MHZ+3,1u);
    p->rf_words=(end+31)/32+12;
}
static void gradient(plan_t *p,int centre180,int width,uint32_t mask){
    int first=(width<0?FIRST_US:centre180)+GUARD_US;
    int duration=width<0?-width:width;
    enable(p,first,first+duration,mask);
}
bool compile_plan(const shot_t *s,plan_t *p){
    if(s->mode<NOISE||s->mode>ECHO||s->phase<0||s->phase>3) return false;
    if(s->hz<1100000||s->hz>2000000||s->width<2||s->width>MAX_T90) return false;
    if(s->pre<0||s->pre>MAX_PRE_US||s->post<16||s->post>MAX_POST_US) return false;
    if(s->tau<650||s->tau>MAX_TAU) return false;
    int limit=s->tau-2*GUARD_US;
    if(s->t< -limit||s->t>limit||s->a< -limit||s->a>limit) return false;
    if(s->mode!=ECHO&&(s->a||s->t)) return false;
    if(s->mode!=ECHO&&s->pre>FIRST_US-64) return false;
    memset(p,0,sizeof *p);
    p->dds_step=(uint32_t)((((uint64_t)s->hz<<32)+SYS_MHZ*500000u)/(SYS_MHZ*1000000u));
    p->rf_words=16;
    p->centre_us=FIRST_US;
    if(s->mode!=NOISE)burst(p,FIRST_US,s->width,s->phase);
    if(s->mode==ECHO){
        burst(p,FIRST_US+s->tau,2*s->width,1);
        gradient(p,FIRST_US+s->tau,s->t,2u);
        gradient(p,FIRST_US+s->tau,s->a,4u);
        p->centre_us=FIRST_US+2*s->tau;
    }
    p->first_sample=(p->centre_us-s->pre)*ADC_MHZ;
    p->count=(s->pre+s->post)*ADC_MHZ;
    p->duration_us=p->centre_us+s->post+90;
    p->rx_words=(p->duration_us*ADC_MHZ+3)/4;
    p->gate_words=(p->duration_us+9)/10;
    return p->rf_words<=RF_WORDS && p->gate_words<=GATE_WORDS && p->rx_words<=RX_WORDS
        && p->first_sample>=0 && p->first_sample+p->count<=p->rx_words*4;
}
uint8_t step_pattern(unsigned index){
    // J5 pin 1 comes from GP19 and pin 4 from GP16.
    static const uint8_t sequence[8]={8,12,4,6,2,3,1,9};
    return sequence[index&7];
}
uint32_t frame_check(const uint8_t *buf,int n){
    uint32_t crc=0xffffffffu;
    for(int i=0;i<n;++i){
        crc^=buf[i];
        for(unsigned b=0;b<8;b++) crc=(crc>>1)^(0xedb88320u&(0u-(crc&1u)));
    }
    return ~crc;
}
