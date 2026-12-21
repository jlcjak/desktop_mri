// Bloch evolution at every isochromat. No data from reconstruction.
// The map between the first echo and the next excitation is affine. Its
// first three columns also map the phase difference to each later echo.
#ifdef __CUDACC__
#define FN __device__ __forceinline__
#else
#define FN inline
#endif
struct Vec {float x,y,z;};
struct Pair {float c,s;};
FN Vec apply(const float* a,Vec v){
    return {a[0]*v.x+a[1]*v.y+a[2]*v.z+a[3],
            a[4]*v.x+a[5]*v.y+a[6]*v.z+a[7],
            a[8]*v.x+a[9]*v.y+a[10]*v.z+a[11]};
}
FN Pair mult(Pair a,Pair b){return {a.c*b.c-a.s*b.s,a.c*b.s+a.s*b.c};}
FN Vec precess(Vec v, Pair p,float e){return {p.c*v.x-p.s*v.y,p.c*v.y+p.s*v.x,e*(v.z-1.f)+1.f};}
FN void one(int i,int nr,int nz,int count,int sites,const int* order,const float* matrix,
            const Pair* table,float* result){
    // Within a view, carry all 3 components from shot to shot. Start the
    // next angle fully recovered. The host enforces a rest before each one.
    if(i>=sites)return;
    const float* p=matrix+50*i;
    const Pair* q=table+2*(nr+nz)*i;
    Vec state={0.f,0.f,1.f};
    for(int k=0;k<count;k++){
        int r=order[3*k],a=nr+order[3*k+1],n=order[3*k+2];
        Pair pre=mult(q[2*r],q[2*a]);
        Pair post=mult(q[2*r+1],q[2*a+1]);
        Vec sum={0,0,0};
        for(int j=0;j<n;j++){
            Vec pos=apply(p,state);
            pos=precess(pos,pre,p[48]);
            pos=apply(p+24,pos);
            pos=precess(pos,post,p[49]);
            state=apply(p+36,pos);
            Vec neg=apply(p+12,state);
            neg=precess(neg,pre,p[48]);
            neg=apply(p+24,neg);
            neg=precess(neg,post,p[49]);
            state=apply(p+36,neg);
            sum.x+=pos.x-neg.x;sum.y+=pos.y-neg.y;sum.z+=pos.z-neg.z;
        }
        float scale=.5f/n;
        float* dest=result+3*(k*sites+i);
        dest[0]=scale*sum.x;dest[1]=scale*sum.y;dest[2]=scale*sum.z;
    }
}
#ifdef __CUDACC__
extern "C" __global__ void evolve(int nr,int nz,int count,int sites,const int* order,
                     const float* matrix,const Pair* table,float* result){
    one(blockIdx.x*blockDim.x+threadIdx.x,nr,nz,count,sites,order,matrix,table,result);
}
#else
extern "C" void evolve(int nr,int nz,int count,int sites,const int* order,
                     const float* matrix,const Pair* table,float* result){
    #pragma omp parallel for schedule(static)
    for(int i=0;i<sites;i++)one(i,nr,nz,count,sites,order,matrix,table,result);
}
#endif
#ifdef __CUDACC__
// Separate stress path. Save every real shot before averaging, with nonuniform dwell.
extern "C" __global__ void shots(int nr,int nz,int count,int sites,const int* order,
         const float* matrix,const Pair* table,const float* rate,const float* extra,
         const Pair* advance,float* result){
    int i=blockIdx.x*blockDim.x+threadIdx.x;
    if(i>=sites)return;
    const float* p=matrix+50*i;
    const Pair* q=table+2*(nr+nz)*i;
    Vec state={0.f,0.f,1.f};
    for(int k=0;k<count;k++){
        int r=order[3*k],a=nr+order[3*k+1],n=order[3*k+2];
        Pair pre=mult(q[2*r],q[2*a]);
        Pair post=mult(q[2*r+1],q[2*a+1]);
        Vec pos=apply(p+12*n,state);
        pos=precess(pos,pre,p[48]);
        pos=apply(p+24,pos);
        pos=precess(pos,post,p[49]);
        float* dest=result+3*(k*sites+i);
        dest[0]=pos.x;dest[1]=pos.y;dest[2]=pos.z;
        state=apply(p+36,pos);
        float dt=extra[k];
        float f=-6.28318530718f*dt*rate[3*i];
        float e=expf(-dt*rate[3*i+2]);
        Pair r0={cosf(f)*e,sinf(f)*e};
        state=precess(state,mult(advance[k],r0),expf(-dt*rate[3*i+1]));
    }
}
#endif
