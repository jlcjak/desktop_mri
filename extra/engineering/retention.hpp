// Companion model for a post-print transverse PETG key. Used only in
// retention.py. The original four-body drive model is unchanged by default.
// SI internally. Contacts at both interfaces have a dead band with compliant
// stops. The projections below conserve angular momentum at internal contacts.
struct LockedParts {
    struct Member{
        double q=0,v=0,m=0,I=0,dead=0,k=0,c=0,tau=0,lever=1;
        double force=0,rel=0,datum=0,change=0,stop=0;
        void init(double mass,double radius,double r,double play,double K,double friction,double zeta,double barrel_I){
            m=mass; I=m*radius*radius; lever=r;
            // Each part can ride to a different edge of the same straight pin.
            // Use innermost contact on both wall pairs and no credit for preload.
            dead=.5*play*(1/r+1/.01020);
            k=K*r*r; c=2*zeta*sqrt(k*I*barrel_I/(I+barrel_I)); tau=friction;
        }
    };
    Member caddy,cap;
    double Im=0,mb=0,peakAcceleration=0,peakLoad=0,maxResidual=0,sampleMoment=0,capMoment=0;
    int64_t updates=0;
    void prepare(const Scenario&p,double clear_mm,double stiffness_N_mm,double dry_mNm,double zeta,double key_g){
        const double key=key_g*.001;
        mb=.02313+key;
        // A straight key across the diameter rotates about its midpoint.
        Im=.02313*pow(.01125,2)+key*pow(.0292,2)/12.;
        const double load=p.mass-.02313-.00421;
        if(load<.005||clear_mm<0||stiffness_N_mm<0||dry_mNm<0||zeta<0)abort();
        caddy.init(load,.00855,.00790,clear_mm*.001,1000*stiffness_N_mm,dry_mNm*.001,zeta,Im);
        cap.init(.00421,.01262,.012025,clear_mm*.001,1000*stiffness_N_mm,dry_mNm*.0005,zeta,Im);
    }
    void advance(Joint&b,double dog,double drag,double dt,const Scenario&p){
        ++updates;
        double prior=b.vel;
        const double gr=p.unbalance*9.81;
        double M=Im+.00012*dt;
        b.vel=(Im*b.vel+(dog-mb*gr*cos(b.pos+.43))*dt)/M;
        double overall=0;
        for(auto* a:{&caddy,&cap}){
            double t=contact(a->q-b.pos,a->v-prior,a->dead,a->k,a->c);
            a->v-=dt*(a->m*gr*cos(a->q+.43)+t)/a->I;
            b.vel+=dt*t/M;
            double f=fabs(t)/a->lever;
            a->force=max(a->force,f);overall+=f;
        }
        peakLoad=max(peakLoad,overall);
        // Coulomb friction at the two rotating fits and the fixed journal.
        // Gauss-Seidel on bounded impulses, including the static branch.
        double journal=0,s1=0,s2=0;
        const double bd=drag*dt*(fabs(prior)<.0008?1.32:1.);
        auto hold=[&](Member&a,double& s){
            if(!a.tau)return;
            double next=clamp(s+(a.v-b.vel)/(1./a.I+1./M),-a.tau*dt,a.tau*dt);
            b.vel+=(next-s)/M;
            a.v-=(next-s)/a.I;
            s=next;
        };
        double res=0;
        for(int i=0;i<32;++i){
            double v0=b.vel,v1=caddy.v,v2=cap.v;
            double next=clamp(journal+b.vel*M,-bd,bd);
            b.vel-=(next-journal)/M;
            journal=next;
            hold(caddy,s1);hold(cap,s2);
            res=max(fabs(v0-b.vel),max(fabs(v1-caddy.v),fabs(v2-cap.v)));
            if(res<1e-8)break;
        }
        maxResidual=max(maxResidual,res);
        sampleMoment=max(sampleMoment,fabs(s1)/dt);
        capMoment=max(capMoment,fabs(s2)/dt);
        b.pos+=dt*b.vel;b.peak=max(b.peak,fabs(b.vel));
        peakAcceleration=max(peakAcceleration,fabs((b.vel-prior)/dt));
        for(auto* a:{&caddy,&cap}){
            a->q+=a->v*dt;
            a->rel=max(a->rel,fabs(a->q-b.pos));
        }
    }
    void datum(double br){
        for(auto* a:{&caddy,&cap})a->datum=a->q-br;
    }
    void checkStop(double br,double err){
        for(auto* a:{&caddy,&cap}){
            const double drift=(a->q-br-a->datum)*deg;
            a->change=max(a->change,fabs(drift));
            a->stop=max(a->stop,fabs(err+drift));
        }
    }
    void report(){
        printf("%lld,%.8g,%.8g,%.8g,%.8g,%.8g,%.8g,%.8g,%.8g,%.8g,%.8g,%.8g,%.8g,%.8g,%.8g\n",
            (long long)updates,peakAcceleration,caddy.force,cap.force,peakLoad,caddy.rel*deg,cap.rel*deg,
            caddy.change,cap.change,caddy.stop,cap.stop,sampleMoment*1000,capMoment*1000,maxResidual,
            (Im+caddy.I+cap.I)*1.e6);
    }
};
