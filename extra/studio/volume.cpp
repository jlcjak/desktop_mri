// Ray-cast the 3-D spin density volume reconstructed from simulated k-space.
// Each ray is recast at every angle. No 2-D warping or surface replacement.
// Screen basis at 0 degrees = (z right, x up, y forward).
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <string>
#include <fstream>
#include <iostream>
#include <vector>
#include <png.h>
using namespace std;
struct Vec {
    float x,y,z;
    Vec operator+(Vec q)const{return {x+q.x,y+q.y,z+q.z};}
    Vec operator-(Vec q)const{return {x-q.x,y-q.y,z-q.z};}
    Vec operator*(float s)const{return {x*s,y*s,z*s};}
    float dot(Vec v)const{return x*v.x+y*v.y+z*v.z;}
    Vec unit()const{return *this*(1.f/sqrtf(dot(*this)+1.e-12f));}
    Vec turn(float a)const{return {x*cosf(a)-y*sinf(a),x*sinf(a)+y*cosf(a),z};}
};
constexpr int N=121;
constexpr float mm=N/24.f;
constexpr float rad=3.14159265358979f/180.f;
constexpr Vec origin={N/2,N/2,N/2};
float sat(float v){return min(1.f,max(0.f,v));}
float smooth(float v){v=sat(v);return v*v*(3-2*v);}
float lerp(float a,float b,float t){return a+t*(b-a);}
struct Volume {
    vector<float> data;
    Volume(const char*path):data(N*N*N){
        ifstream f(path,ios::binary);
        f.read(reinterpret_cast<char*>(data.data()),sizeof(float)*data.size());
        if(!f)throw runtime_error("invalid volume or dimension");
        for(float&v:data)v*=1/.00048f;
    }
    inline float sample(Vec p)const{
        int x=(int)p.x,y=(int)p.y,z=(int)p.z;
        if((unsigned)x>=N-1||(unsigned)y>=N-1||(unsigned)z>=N-1)return 0;
        int i=x+N*(y+N*z);
        const float* b=data.data()+i;
        float u=p.x-x,v=p.y-y,w=p.z-z;
        float a=lerp(lerp(b[0],b[1],u),lerp(b[N],b[N+1],u),v);
        b+=N*N;
        return lerp(a,lerp(lerp(b[0],b[1],u),lerp(b[N],b[N+1],u),v),w);
    }
    Vec normal(Vec p,float h=.92f)const{
        Vec x{h,0,0},y{0,h,0},z{0,0,h};
        return Vec{sample(p-x)-sample(p+x),sample(p-y)-sample(p+y),sample(p-z)-sample(p+z)}.unit();
    }
};
struct Camera{
    Vec U,V,W,sun;
    float fov;
    Camera(float theta,float pitch,float roll,float frame){
        float a=theta*rad,b=pitch*rad,k=roll*rad;
        Vec x=Vec{0,-sinf(b),cosf(b)}.turn(-a),y=Vec{1,0,0}.turn(-a),z=Vec{0,cosf(b),sinf(b)}.turn(-a);
        U=x*cosf(k)-y*sinf(k);V=x*sinf(k)+y*cosf(k);W=z;
        sun=(U*-.50+V*.79+W*.46).unit();fov=frame;
    }
    Vec render(float x,float y,const Volume&vol,int mode)const{
        // Filmic emission transfer plus a front gradient normal and local maximum.
        Vec start=origin+(U*x+V*y+Vec{0.f,0.f,-.29f})*mm;
        const float step=.092f;
        Vec delta=W*(-step*mm);
        Vec p=start+W*(10.f*mm);
        float tr=1.f,peak=0.f,acc=0.f,proj=0.f,sh=0.f,alpha=0.f,edge=0.f,ss=0.f,front=0.f;
        float threshold=.135f;
        for(int i=0;i<219;i++,p=p+delta){
            float q=vol.sample(p);
            if(q<.055f)continue;
            peak=max(peak,q);
            float mag=max(0.f,q-threshold);
            float den=smooth((q-.065f)/.31f);
            proj+=mag*step;
            if(q>.24f&&ss==0){
                ss=1;
                Vec n=vol.normal(p,1.3f);
                sh=.30f+.62f*sat(n.dot(sun))+.09f*sat(n.dot(W));
                edge=1.f-sat(n.dot(W));
                front=1.f-(i*step)/20;
            }
            float a=step*(.055f*den+.21f*mag+.55f*mag*mag);
            acc+=tr*a*(.08f+.73f*q+.52f*mag*mag);
            tr*=1-a;
        }
        alpha=smooth((peak-.085f)/.20f);
        float s0=sat(proj*.18f);
        float mip=sat((peak-.10f)*1.12f);
        float vein=smooth((peak-.66f)*2.65f);
        float b=.06f*edge+.045f*front;
        float brightness=0.f;
        if(mode==0)brightness=.31f*mip+.37f*acc+.23f*vein+.11f*sh+.06f*s0+b;
        if(mode==1)brightness=.22f*mip+.21f*acc+.40f*vein+.24f*sh+.06f*s0+b;
        if(mode==2)brightness=.69f*mip+.15f*sh+.24f*vein+.03f*acc;
        if(mode==3)brightness=.32f*mip+.45f*acc+.13f*vein+.14f*sh;
        brightness=sat(brightness)*alpha;
        Vec dark={12.,24.,30.},glow={203.f,227.f,233.f},white={45.f,30.f,20.f};
        return dark+glow*brightness+white*(brightness*brightness*brightness*brightness);
    }
};
int main(int argc,char**argv){
    if(argc!=12){
        cerr<<"input float32.bin, output dir, width height first end frames_per_turn start_deg pitch roll mode\n";
        return 2;
    }
    Volume vol(argv[1]);
    int w=atoi(argv[3]),h=atoi(argv[4]),first=atoi(argv[5]),last=atoi(argv[6]);
    int count=atoi(argv[7]),mode=atoi(argv[11]);
    float start=atof(argv[8]),pitch=atof(argv[9]),roll=atof(argv[10]);
    vector<unsigned char> img((size_t)w*h*3);
    for(int f=first;f<last;f++){
        Camera camera(start+360.f*f/count,pitch,roll,23.2);
        #pragma omp parallel for schedule(dynamic,6)
        for(int y=0;y<h;y++)for(int x=0;x<w;x++){
            float u=(x+.5f-.5f*w)*camera.fov/w;
            float v=-(y+.5f-.5f*h)*camera.fov/w;
            Vec v0=camera.render(u,v,vol,mode);
            auto px=[&](float c){return (unsigned char)clamp(int(c+.5f),0,255);};
            img[3*(x+w*y)]=px(v0.x);img[3*(x+w*y)+1]=px(v0.y);img[3*(x+w*y)+2]=px(v0.z);
        }
        char name[64];snprintf(name,sizeof(name),"/f%04d.png",f);
        png_image dst{};dst.version=PNG_IMAGE_VERSION;dst.width=w;dst.height=h;dst.format=PNG_FORMAT_RGB;
        if(!png_image_write_to_file(&dst,(string(argv[2])+name).c_str(),0,img.data(),0,nullptr))throw runtime_error("PNG failed");
        if(f%20==0)cout<<f<<endl;
    }
}
