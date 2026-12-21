/* Compile on the host. Exercises the same buffers as the on-board build. */
#include <assert.h>
#include <stdio.h>
#include <math.h>
#include <limits.h>
#include "sequence.h"
static plan_t p,q;
static unsigned control(const plan_t *b,int tick) {
    return (b->gate[tick/10]>>(3*(tick%10)))&7u;
}
static unsigned rf(const plan_t *b,int tick) {
    return (b->tx[tick>>5]>>(tick&31))&1u;
}
int main(void){
    int scenarios=0;
    for(int mode=0;mode<=3;mode++)for(int tau=650;tau<=2600;tau+=325)
    for(int k=-1;k<=1;k++)for(int phase=0;phase<=3;phase++)
    for(int w=2;w<=90;w+=44){
        int length=(tau-2*GUARD_US)*k;
        shot_t s={mode,1100000+phase*300000,w,tau,mode==ECHO?length:0,mode==ECHO?-length:0,phase,mode==ECHO?600:64,600};
        assert(compile_plan(&s,&p));
        int duration_t=0,duration_a=0,duration_rf=0;
        for(int i=0;i<p.gate_words*10;i++){
            int state=control(&p,i);
            if(state&2)duration_t+=i<FIRST_US+tau?-1:1;
            if(state&4)duration_a+=i<FIRST_US+tau?-1:1;
            if(state&1)duration_rf++;
            assert((state&1)==0||(state&6)==0);
            if(i>p.centre_us+50)assert(!state);
        }
        assert(duration_t==s.t && duration_a==s.a);
        assert(duration_rf==(mode==NOISE?0:w+6+(mode==ECHO?2*w+6:0)));
        assert(p.rf_words<=RF_WORDS&&p.rx_words<=RX_WORDS&&p.gate_words<=GATE_WORDS);
        assert(p.first_sample+p.count<=4*p.rx_words);
        assert(fabs((double)p.dds_step*132000000.0/4294967296.0-s.hz)<.016);
        assert(!p.tx[p.rf_words-1]&&!p.gate[p.gate_words-1]);
        for(int i=0;i<32*p.rf_words;++i)if(rf(&p,i))assert(control(&p,i/SYS_MHZ)&1);
        scenarios++;
    }
    shot_t s={ECHO,1536509,43,2350,150,-150,0,100,100};
    assert(compile_plan(&s,&p));s.phase=2;assert(compile_plan(&s,&q));
    for(int i=0;i<p.rf_words*32;i++){
        int dx=i-FIRST_US*SYS_MHZ;
        unsigned pulse=dx>=-43*66&&dx<43*66;
        assert((rf(&p,i)^rf(&q,i))==pulse);
    }
    int check=0;
    for(int i=0;i<8;i++){
        int u=step_pattern(i),v=step_pattern(i+1);
        assert(u>0&&u<16);
        assert(__builtin_popcount(u^v)==1);
        check|=u;
    }
    assert(check==15&&step_pattern(0)==8&&step_pattern(2)==4&&step_pattern(4)==2&&step_pattern(6)==1);
    assert(frame_check((const uint8_t*)"123456789",9)==0xcbf43926);
#define INVALID(k,v) {shot_t a=s;a.k=v;assert(!compile_plan(&a,&p));}
    INVALID(mode,-1);INVALID(mode,4);INVALID(hz,0);INVALID(hz,2000001);
    INVALID(width,1);INVALID(width,91);INVALID(tau,0);INVALID(tau,2601);
    INVALID(t,INT_MIN);INVALID(t,1931);INVALID(a,INT_MAX);INVALID(a,-1931);
    INVALID(phase,4);INVALID(pre,601);INVALID(post,15);INVALID(post,601);
    INVALID(mode,NOISE);INVALID(mode,TUNE);INVALID(mode,FID);
    printf("%d sequence cases and 19 invalid cases passed. Phase cycling, motor order and CRC passed.\n",scenarios);
    return 0;
}
