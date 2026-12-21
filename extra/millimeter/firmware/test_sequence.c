/* Native tests of the exact on-board planner. No electronics involved. */
#include <assert.h>
#include <stdio.h>
#include <math.h>
#include <limits.h>
#include "sequence.h"
static plan_t p;
static int cases,invalid,slivers,worst,high_water[3];
static unsigned control(const plan_t *b,int tick) {
    return (b->gate[tick/10]>>(3*(tick%10)))&7u;
}
static void check(shot_t s) {
    assert(compile_plan(&s,&p));
    assert(fabs((double)p.dds_step*132000000.0/4294967296.0-s.hz)<.016);
    assert(p.rx_words<=RX_WORDS&&p.gate_words<=GATE_WORDS&&p.rf_words<=RF_WORDS);
    assert(p.rf_words>=4&&p.window_words==s.echoes*2+1&&p.gate_words>=4);
    int centre=256+(s.mode>=ECHO?2*s.tau:0), total=0;
    assert(p.first_sample==(centre-s.pre)*22&&p.centre_us==centre);
    for(int j=0;j<s.echoes;j++){
        int skip=(int)p.window[2*j]+(j?4:3);
        int n=(int)p.window[2*j+1]+1;
        total+=skip;
        assert(total==p.first_sample+30800*j);
        assert(n%4==0&&n>0);
        if(j+1<s.echoes)assert(n==(s.pre+s.post)*22);
        total+=n;
    }
    assert(!p.window[p.window_words-1]);
    assert(total==22*p.duration_us||total==22*p.duration_us+2);
    assert(4*p.rx_words-p.count>=1980&&4*p.rx_words-p.count<=1983);
    int duration_t=0,duration_a=0,duration_rf=0;
    for(int i=0;i<p.gate_words*10;i++){
        int state=control(&p,i);
        if(state&2)duration_t+=i<FIRST_US+s.tau?-1:1;
        if(state&4)duration_a+=i<FIRST_US+s.tau?-1:1;
        if(state&1)duration_rf++;
        assert((state&1)==0||(state&6)==0);
        if(i>p.duration_us-50)assert(!state);
        if(state&6){
            int d=(i-FIRST_US)%s.tau;
            assert(d>=210&&d<s.tau-210);
            assert(i>=FIRST_US&&i<centre);
        }
    }
    assert(duration_t==s.t&&duration_a==s.a);
    int rf0=s.mode==NOISE?0:s.width+6+s.width%2;
    assert(duration_rf==rf0+(s.mode>=ECHO?s.echoes*(2*s.width+6):0));
    int nc=s.mode>=ECHO?s.echoes+1:(s.mode!=NOISE);
    int expected[26][4]={{0}};
    for(int j=0;j<nc;j++){
        int t=j>1?centre+(j-1)*1400-700:FIRST_US+j*s.tau;
        int d=j?132*s.width:66*s.width;
        int q=j?("11010010"[(j-1)%8]-'0'):s.phase;
        expected[j][0]=t*132-d;
        expected[j][1]=t*132+d;
        expected[j][2]=q;
        /* Count expected highs, without reusing the assembler logic. */
        for(int tick=expected[j][0];tick<expected[j][1];tick++)
            expected[j][3]+=!(((uint32_t)tick*p.dds_step+((uint32_t)q<<30))>>31);
    }
    int t=0,b=0;
    for(int j=0;j<p.rf_words*2;j++){
        unsigned data=(p.tx[j/2]>>(16*(j%2)))&65535u;
        int n=(data>>1)+3;
        if(data&1u){
            while(b<nc&&t>=expected[b][1])b++;
            assert(b<nc&&t>=expected[b][0]&&t+n<=expected[b][1]);
            assert(control(&p,t/132)&1);
            for(int i=t;i<t+n;i++)
                assert(!(((uint32_t)i*p.dds_step+((uint32_t)expected[b][2]<<30))>>31));
            expected[b][3]-=n;
        }
        t+=n;
    }
    for(int i=0;i<nc;i++){
        int e=expected[i][3];
        assert(e>=0&&e<=4);
        if(e>0)slivers++;
        if(e>worst)worst=e;
    }
    assert(t>=(p.duration_us+700)*SYS_MHZ);
    if(p.rf_words>high_water[0])high_water[0]=p.rf_words;
    if(p.gate_words>high_water[1])high_water[1]=p.gate_words;
    if(p.rx_words>high_water[2])high_water[2]=p.rx_words;
    cases++;
}
int main(void){
    for(int mode=0;mode<=3;mode++)for(int tau=650;tau<=2600;tau+=325)
    for(int k=-1;k<=1;k++)for(int phase=0;phase<=3;phase++)
    for(int w=2;w<=90;w+=44){
        int l=(tau-420)*k;
        check((shot_t){mode,1100000+phase*300000,w,tau,mode==ECHO?l:0,mode==ECHO?-l:0,phase,mode==ECHO?600:64,600,1});
    }
    int echo_options[]={1,4,8,16,24};
    int hz_options[]={1100000,1536509,1539559,2000000};
    int tau_options[]={1500,3300,3700,4000};
    int w_options[]={20,41,60};
    for(int i=0;i<5;i++)for(int j=0;j<4;j++)for(int k=0;k<4;k++)
    for(int phase=0;phase<3;phase+=2)for(int w=0;w<3;w++)for(int z=-1;z<=1;z++)for(int a=-1;a<=1;a++){
        int tau=tau_options[k],l=tau-420;
        check((shot_t){TRAIN,hz_options[j],w_options[w],tau,z*l,a*l,phase,140,140,echo_options[i]});
    }
    for(int i=0;i<192;i++){
        check((shot_t){TUNE,1536509,43,650,0,0,i%4,i,16+i%2,1});
        check((shot_t){ECHO,1221131+i,89,651,220,-170,2,i,17,1});
    }
    for(int i=0;i<8;i++){
        int u=step_pattern(i),v=step_pattern(i+1);
        assert(u>0&&u<16&&__builtin_popcount(u^v)==1);
    }
    assert(step_pattern(0)==8&&step_pattern(2)==4&&step_pattern(4)==2&&step_pattern(6)==1);
    assert(frame_check((const uint8_t*)"123456789",9)==0xcbf43926);
    shot_t s={ECHO,1536509,43,2350,150,-150,0,100,100,1};
#define INVALID(k,v) {shot_t q=s;q.k=v;assert(!compile_plan(&q,&p));invalid++;}
    INVALID(mode,-1);INVALID(mode,4);INVALID(hz,0);INVALID(hz,2000001);
    INVALID(width,1);INVALID(width,91);INVALID(tau,0);INVALID(tau,2601);
    INVALID(t,INT_MIN);INVALID(t,1931);INVALID(a,INT_MAX);INVALID(a,-1931);
    INVALID(phase,4);INVALID(pre,601);INVALID(post,15);INVALID(post,601);
    INVALID(mode,NOISE);INVALID(mode,TUNE);INVALID(mode,FID);
    s=(shot_t){TRAIN,1536509,41,3700,0,0,0,140,140,24};
    INVALID(mode,5);INVALID(phase,-1);INVALID(phase,1);INVALID(phase,3);
    INVALID(echoes,0);INVALID(echoes,23);INVALID(echoes,25);INVALID(echoes,INT_MAX);
    INVALID(pre,0);INVALID(post,150);INVALID(t,3281);INVALID(a,-3281);
    INVALID(tau,1499);INVALID(tau,4001);INVALID(width,19);INVALID(width,61);
    INVALID(a,INT_MIN);INVALID(hz,1099999);INVALID(hz,INT_MAX);
    printf("%d valid cases, %d invalid cases. RF/GATE/ADC high-water marks %d/%d/%d words.\n",cases,invalid,high_water[0],high_water[1],high_water[2]);
    printf("%d bursts with short DDS edges omitted. Worst omission %d clocks in one burst.\n",slivers,worst);
    return 0;
}
