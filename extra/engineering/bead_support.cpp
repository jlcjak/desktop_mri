// Read-only engineering check of sliced filament centrelines, with variable widths.
// PrusaSlicer 2.9.7, absolute coordinates, G1, 0.4 mm nozzle, 0.2 mm layers.
// Detect unsupported spans in a bead by following the material actually laid
// in the previous layer. Also report chords (distance between unsupported ends).
// This is an overhang and bridge screen. It does not predict actual PETG sag.
#include <cstdio>
#include <cstdlib>
#include <vector>
#include <string>
#include <cmath>
#include <fstream>
#include <iostream>
#include <algorithm>
#include <map>
#include <stdexcept>
using namespace std;
struct Segment {
    double x,y,dx,dy,inv,rad;
    Segment(double x,double y,double u,double v,double w):x(x),y(y),dx(u-x),dy(v-y),inv(1./(dx*dx+dy*dy)),rad(w/2){}
    double gap(double a,double b)const{
        double t=clamp(((a-x)*dx+(b-y)*dy)*inv,0.,1.);
        double s=a-x-t*dx,r=b-y-t*dy;
        return sqrt(s*s+r*r)-rad;
    }
};
constexpr int N=224;
struct Layer {
    vector<Segment> beads;
    vector<vector<int>> grid;
    Layer():grid(N*N){}
    void reset(){beads.clear();for(auto& cell:grid)cell.clear();}
    void add(Segment s){
        double r=0.88+s.rad;
        int n=max(1,(int)ceil(hypot(s.dx,s.dy)/2.1));
        int id=beads.size();beads.push_back(s);
        for(int i=0;i<n;++i){
            double x=s.x+s.dx*i/n,y=s.y+s.dy*i/n;
            for(int j=floor(min(x,x+s.dx/n)-r);j<=max(x,x+s.dx/n)+r;++j)
            for(int k=floor(min(y,y+s.dy/n)-r);k<=max(y,y+s.dy/n)+r;++k){
                if(j<0||j>=N||k<0||k>=N) throw runtime_error("outside bed");
                auto& cell=grid[j*N+k];if(cell.empty()||cell.back()!=id)cell.push_back(id);
            }
        }
    }
    bool supports(double a,double b,double r)const{
        auto& cell=grid.at(int(a)*N+int(b));
        for(auto id:cell)if(beads[id].gap(a,b)<=r)return true;
        return false;
    }
};
struct Measurement{
    double total=0,uncovered=0,run=0,longest=0,chord=0,startx=0,starty=0;
    double x=0,y=0,z=0;
    int bridges=0;
    void sample(bool supported,double a,double b,double elev,double dist){
        total+=dist;
        if(supported){run=0;return;}
        if(run==0){startx=a;starty=b;bridges++;}
        run+=dist;uncovered+=dist;
        if(run>longest){longest=run;x=startx;y=starty;z=elev;}
        chord=max(chord,hypot(a-startx,b-starty)+dist);
    }
};
int main(int argc,char**argv){
    if(argc<2)return 2;
    ifstream f(argv[1]);if(!f)return 3;
    double sampling=argc>2?stod(argv[2]):.07;
    double overlap=argc>3?stod(argv[3]):.06;
    if(sampling<=0||overlap<0||overlap>.24)return 4;
    // Support interfaces have their own Z steps. Keep the two histories
    // separate and count a configured breakaway gap only for support.
    Layer model[2],support;
    int n=0,nmodel=0;
    double x=0,y=0,z=0,e=0,width=.45,top=-5,interface=-5,height=.2;
    double release=argc>4?stod(argv[4]):.2;
    string s,type="unset";
    map<string,Measurement> log;
    while(getline(f,s)){
        if(s.rfind(";LAYER_CHANGE",0)==0){
            ++n;log[type].run=0;
        }
        else if(s.rfind(";TYPE:",0)==0){log[type].run=0;type=s.substr(6);}
        else if(s.rfind(";WIDTH:",0)==0)width=stod(s.substr(7));
        else if(s.rfind(";HEIGHT:",0)==0)height=stod(s.substr(8));
        else if(s.rfind("G92 E",0)==0)e=stod(s.substr(5));
        else if(s.rfind("M83",0)==0||s.rfind("G91",0)==0||s.rfind("G2 ",0)==0||s.rfind("G3 ",0)==0)throw runtime_error("relative or arc move");
        else if(s.rfind("G1 ",0)==0||s.rfind("G0 ",0)==0){
            double a=x,b=y,c=z,d=e;
            for(const char* p=s.c_str()+3;*p&&*p!=';';++p){
                switch(*p){
                    case 'X':a=strtod(p+1,nullptr);break;
                    case 'Y':b=strtod(p+1,nullptr);break;
                    case 'Z':c=strtod(p+1,nullptr);break;
                    case 'E':d=strtod(p+1,nullptr);break;
                }
            }
            double len=hypot(a-x,b-y);
            auto& m=log[type];
            if(len>1.e-5&&d>e&&c==z&&n){
                Segment line(x,y,a,b,width);
                bool is_support=type.find("Support material")==0;
                if(is_support){
                    if(z>interface+.0005){support.reset();interface=z;}
                    support.add(line);
                }else{
                    if(z>top+.0005){
                        top=z;++nmodel;model[nmodel%2].reset();
                    }
                    model[nmodel%2].add(line);
                }
                if(!is_support&&nmodel>1&&type!="Internal infill"&&type!="Skirt/Brim"){
                    int count=max(1,(int)ceil(len/sampling));
                    double tolerance=min(.78,width*.5-overlap);
                    for(int i=0;i<count;++i){
                        double u=x+(a-x)*(i+.5)/count,v=y+(b-y)*(i+.5)/count;
                        bool supported=model[1-nmodel%2].supports(u,v,tolerance);
                        if(!supported&&interface<z-.001&&z-interface<=height+release+.002)
                            supported=support.supports(u,v,tolerance);
                        m.sample(supported,u,v,z,len/count);
                    }
                }
            }else if(len>.001||d<e||c!=z)m.run=0;
            x=a;y=b;z=c;e=d;
        }
    }
    if(n==0||log["External perimeter"].total<1)throw runtime_error("missing layers");
    cout.precision(8);
    cout<<"type,layers,extrusion_mm,unsupported_mm,runs,longest_mm,max_chord_mm,x,y,z\n";
    for(auto& [key,v]:log)if(v.total>0)cout<<key<<","<<n<<","<<v.total<<","<<v.uncovered<<","<<v.bridges<<","<<v.longest<<","<<v.chord<<","<<v.x<<","<<v.y<<","<<v.z<<"\n";
}
