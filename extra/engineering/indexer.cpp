// Time-domain model of the indexer, units rad kg m s N. No hardware I/O.
// Model states referred to the output shaft except for the electromagnetic phase.
// The command repeats main.c ramps. Contacts are compression-only Kelvin-Voigt.
// Current builds with one RL lag. Gear losses, stiction and stiffness are assumptions.
// Read the scenario table in motion.py alongside each result.
#include <cstdio>
#include <cstdlib>
#include <cmath>
#include <algorithm>
#include <array>
#include <string>
using namespace std;
constexpr double pi=3.141592653589793,deg=180/pi;
struct Joint {double pos=0,vel=0,peak=0;void advance(double trq,double I,double damping,double drag,double dt){
    // Proximal dry friction step prevents sign reversal at a stationary contact.
    double q=vel*I+dt*trq;
    double limit=drag*dt;
    if(fabs(vel)<.0008&&fabs(q)<=1.32*limit)q=0.;
    else q=copysign(max(0.,fabs(q)-limit),q);
    vel=q/(I+dt*damping);pos+=dt*vel;
    peak=max(peak,fabs(vel));
}};
struct Scenario{
    double gear=63.68395,cmdgear=63.68395,torque=.038,stiction=.29,mass=.046,unbalance=0.0007;
    double flat_width=3.28,dog_clear=.30,gear_play=.45,offx=.04,offy=-.085,spring=2.2;
    double axial=.055,resist_roll=.17,rotor_J=.000143,coil=.00086;
    int period=2500,segments=16,takeup=256,dt_us=20;
    double length=15;
    int start_us=12000,end_us=25000;
};
double contact(double gap,double dvel,double dead,double k,double c){
    if(gap> dead)return max(0.,k*(gap-dead)+c*dvel);
    if(gap<-dead)return min(0.,k*(gap+dead)+c*dvel);
    return 0.;
}
#ifdef POSTFIT
#include "retention.hpp"
#endif
struct Machine{
    #ifdef POSTFIT
    LockedParts locked;
    #endif
    Scenario p;
    Joint j[4];
    double t=0,ia=0,ib=0,target=0;
    int commands=0,motion_us=0;long us=0,emit=0;
    double flat,ratio;
    double maxlag=0,gearMoment=0,driveMoment=0,dogMoment=0,peakSpeed=0;
    double max_residual=0,max_after=0,slip=0,last_stop=0,heat=0;
    double staticTorque=0,avgGap=0,degperstep=0,first_loss=0,peak_error=0,final=0;
    bool record;
    FILE* outfile;
    double reference=0;
    double maxphi=0;
    double jrotor,jload;
    Machine(const Scenario &q,FILE* f):p(q),record(false),outfile(f){
        ratio=8.*p.gear; // 8 electrical cycles x 8 half-steps per motor revolution
        degperstep=360./(64*p.gear);
        flat=asin(.5*p.flat_width/2.5)-asin(1.5/2.5);
        // Approximate inertia of a 23 g shell, front stop, sealed insert and load.
        jrotor=p.rotor_J;
        jload=(.023*pow(.01125,2)+.0045*pow(.0115,2)+max(.003,p.mass-.0275)*pow(.0074,2));
    }
    void integrate(int duration,int on){
        // Command phase starts at an unknown electrical zero. Taking up slack
        // defines the image origin after the first move.
        double phase=(commands%8)*pi/4;
        double level=on?((commands&1)?1.19:1.):0.;
        double ia0=level*cos(phase),ib0=level*sin(phase);
        int n=0;
        while(n<duration){
            int d=min(p.dt_us,duration-n);
            if(record&&outfile&&emit>us)d=min(d,(int)(emit-us));
            double dt=d*1.e-6;
            if(d<=0)abort();
            double a=1.-exp(-dt/p.coil);
            ia+=a*(ia0-ia);ib+=a*(ib0-ib);
            const double elec=j[0].pos*ratio;
            // Torque constant quoted at the output, including gearbox efficiency.
            double m=p.torque*(ib*cos(elec)-ia*sin(elec));
            double lag=fabs(commands*pi/4-elec);
            if(on)maxlag=max(maxlag,lag);
            // 4 full-step detent wells per electrical revolution.
            m-=.0019*sin(4*elec);
            heat+=dt*(ia*ia+ib*ib)*.39; // winding J, nominal scale
            double g=contact(j[0].pos-j[1].pos,j[0].vel-j[1].vel,p.gear_play/deg,2.4,.00057);
            double f=contact(j[1].pos-j[2].pos,j[1].vel-j[2].vel,flat,6.1,.00072);
            // Two opposed dogs. A small residual centre offset consumes part of
            // the circumferential clearance, periodically with rotation.
            double a3=j[3].pos;
            double normal=p.offx*cos(a3)+p.offy*sin(a3);
            double tangent=-p.offx*sin(a3)+p.offy*cos(a3);
            double gap=sqrt(max(0.,p.dog_clear*p.dog_clear-normal*normal));
            double rot=j[2].pos-j[3].pos,vr=j[2].vel-j[3].vel;
            double left=contact(rot+tangent/6.5,vr-normal*j[3].vel/6.5,gap/6.5,.5*p.spring,.00048);
            double right=contact(rot-tangent/6.5,vr+normal*j[3].vel/6.5,gap/6.5,.5*p.spring,.00048);
            double dog=left+right;
            double grav=p.mass*9.81;
            double moment=grav*p.unbalance*cos(a3+.43);
            double mu=p.stiction*(.87+.13*cos(3*a3));
            double friction=mu*((grav+p.resist_roll)*.0118+p.axial*.0145);
            staticTorque=max(staticTorque,friction*1.32+fabs(moment));
            gearMoment=max(gearMoment,fabs(g));driveMoment=max(driveMoment,fabs(f));dogMoment=max(dogMoment,fabs(dog));
            j[0].advance(m-g,jrotor,.009,.0012,dt);
            j[1].advance(g-f,3.8e-7,.00009,.0006,dt);
            j[2].advance(f-dog,6.1e-7,.000024,.00001,dt);
            #ifdef POSTFIT
            locked.advance(j[3],dog,friction,dt,p);
            #else
            j[3].advance(dog-moment,jload,.00012,friction,dt);
            #endif
            us+=d;n+=d;
            if(record&&outfile&&us>=emit){
                fprintf(outfile,"%.6f,%d,%d,%.7f,%.7f,%.7f,%.7f,%.6f,%.6f,%.6f,%.6f,%.6f\n",
                    us*1e-6,commands-p.takeup,on,j[0].pos,j[1].pos,j[2].pos,j[3].pos,j[3].vel,ia,ib,dog*1000,m*1000);
                emit+=1000;
            }
        }
    }
    void move(int delta){
        int remaining=delta;
        while(remaining>0){
            int count=min(remaining,256);
            integrate(p.start_us,1);
            for(int i=0;i<count;i++){
                ++commands;
                int q=min(i,count-1-i);
                int extra=q>=16?0:((16-q)*p.period)/16;
                integrate(p.period+extra,1);
                motion_us+=p.period+extra;
            }
            integrate(p.end_us,1);
            remaining-=count;
            if(remaining>0)integrate(3500,0);
        }
    }
    void run(){
        if(p.takeup){move(p.takeup);integrate(260000,0);}
        first_loss=(commands*degperstep-j[3].pos*deg);
        reference=j[3].pos;
        #ifdef POSTFIT
        locked.datum(reference);
        #endif
        record=true;us=0;emit=0;
        int prev=0;
        for(int i=1;i<=p.segments;i++){
            int next=round(64*p.cmdgear*i/p.segments);
            move(next-prev);
            int wait=round(p.length*1.e6*i/p.segments)-us;
            wait=max(250000,wait);
            integrate(200000,0);
            double r0=j[3].pos;
            max_residual=max(max_residual,fabs(j[3].vel));
            integrate(wait-200000,0);
            max_after=max(max_after,fabs(j[3].pos-r0)*deg);
            double x=(j[3].pos-reference)*deg;
            double raw=x-360.*next/(64*p.cmdgear);
            peak_error=max(peak_error,fabs(raw));
            final=x;
            #ifdef POSTFIT
            locked.checkStop(j[3].pos,raw);
            #endif
            prev=next;
        }
        printf("%.6f,%.7f,%.6f,%.6f,%.6f,%.6f,%.6f,%.7f,%.7f,%.7f,%.7f,%.6f,%.6f,%.6f,%.6f\n",
            us*1e-6,first_loss,peak_error,final,maxlag,staticTorque*1e3,dogMoment*1e3,
            max_residual,max_after,gearMoment*1e3,driveMoment*1e3,j[3].peak,heat,jload*1e6,motion_us*1e-6);
    }
};
int main(int argc,char**argv){
    Scenario p;
    #ifdef POSTFIT
    if(argc!=30)return 2;
    #else
    if(argc!=25)return 2;
    #endif
    p.gear=atof(argv[1]);p.cmdgear=atof(argv[2]);p.torque=atof(argv[3]);p.stiction=atof(argv[4]);p.mass=atof(argv[5]);p.unbalance=atof(argv[6]);
    p.flat_width=atof(argv[7]);p.dog_clear=atof(argv[8]);p.gear_play=atof(argv[9]);p.offx=atof(argv[10]);p.offy=atof(argv[11]);p.spring=atof(argv[12]);
    p.axial=atof(argv[13]);p.resist_roll=atof(argv[14]);p.rotor_J=atof(argv[15]);p.coil=atof(argv[16]);p.period=atoi(argv[17]);p.segments=atoi(argv[18]);
    p.takeup=atoi(argv[19]);p.dt_us=atoi(argv[20]);p.length=atof(argv[21]);
    p.start_us=atoi(argv[22]);p.end_us=atoi(argv[23]);
    FILE* f=nullptr;
    if(string(argv[24])!="-"){
        f=fopen(argv[24],"w");if(!f)return 3;
        fprintf(f,"time,half_steps,on,motor_equiv,shaft,drive,barrel,speed,ia,ib,dog_mNm,output_mNm\n");
    }
    Machine m(p,f);
    #ifdef POSTFIT
    m.locked.prepare(p,atof(argv[25]),atof(argv[26]),atof(argv[27]),atof(argv[28]),atof(argv[29]));
    #endif
    m.run();
    #ifdef POSTFIT
    m.locked.report();
    #endif
    if(f)fclose(f);
}
