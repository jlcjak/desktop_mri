// Video composition. Hardware motion is a Cycles render region over the static
// plate. Its position is verified against the first full-frame render below.
// The entire right-hand volume is a newly cast camera view for each pose.
#include <cairo/cairo.h>
#include <pango/pangocairo.h>
#include <algorithm>
#include <cstdio>
#include <cstdlib>
#include <cmath>
#include <iostream>
#include <vector>
#include <stdexcept>
#include <string>
using namespace std;
struct Image{
    cairo_surface_t* s;
    int w,h;
    Image(string name){
        s=cairo_image_surface_create_from_png(name.c_str());
        if(cairo_surface_status(s)!=CAIRO_STATUS_SUCCESS)throw runtime_error(name);
        w=cairo_image_surface_get_width(s);h=cairo_image_surface_get_height(s);
    }
    Image(int w,int h):w(w),h(h){s=cairo_image_surface_create(CAIRO_FORMAT_RGB24,w,h);}
    Image(const Image&)=delete;
    ~Image(){cairo_surface_destroy(s);}
    unsigned char* pixels(){return cairo_image_surface_get_data(s);}
    unsigned char* pix(int x,int y){return pixels()+cairo_image_surface_get_stride(s)*y+4*x;}
};
struct Rect{double x,y,w,h,r;};
void round(cairo_t*c,Rect b){
    auto [x,y,w,h,r]=b;
    cairo_new_path(c);
    cairo_arc(c,x+w-r,y+r,r,-M_PI_2,0);
    cairo_arc(c,x+w-r,y+h-r,r,0,M_PI_2);
    cairo_arc(c,x+r,y+h-r,r,M_PI_2,M_PI);
    cairo_arc(c,x+r,y+r,r,M_PI,M_PI+M_PI_2);
    cairo_close_path(c);
}
void color(cairo_t*c,int r,int g,int b){cairo_set_source_rgb(c,r/255.,g/255.,b/255.);}
void draw(cairo_t*c,Image&img,Rect b,bool fill=true){
    cairo_save(c);round(c,b);cairo_clip(c);
    double sc=fill?max(b.w/img.w,b.h/img.h):min(b.w/img.w,b.h/img.h);
    cairo_translate(c,b.x+(b.w-img.w*sc)/2,b.y+(b.h-img.h*sc)/2);
    cairo_scale(c,sc,sc);
    cairo_set_source_surface(c,img.s,0,0);
    auto source=cairo_get_source(c);
    cairo_pattern_set_filter(source,CAIRO_FILTER_GOOD);
    cairo_pattern_set_extend(source,CAIRO_EXTEND_PAD);
    cairo_paint(c);cairo_restore(c);
}
void title(cairo_t*c,string msg,double x,double y,double size){
    auto layout=pango_cairo_create_layout(c);
    auto font=pango_font_description_from_string("Noto Sans Medium");
    pango_font_description_set_absolute_size(font,size*PANGO_SCALE);
    pango_layout_set_font_description(layout,font);
    pango_layout_set_text(layout,msg.c_str(),-1);
    int w,h;pango_layout_get_pixel_size(layout,&w,&h);
    cairo_move_to(c,x-w/2.,y-h/2.);
    pango_cairo_show_layout(c,layout);
    g_object_unref(layout);pango_font_description_free(font);
}
void arrow(cairo_t*c,double x,double y){
    color(c,239,240,236);
    cairo_arc(c,x,y,39,0,2*M_PI);cairo_fill(c);
    color(c,28,85,76);
    cairo_arc(c,x,y,34.8,0,2*M_PI);cairo_fill(c);
    color(c,254,255,248);cairo_set_line_width(c,4.35);cairo_set_line_join(c,CAIRO_LINE_JOIN_ROUND);cairo_set_line_cap(c,CAIRO_LINE_CAP_ROUND);
    cairo_move_to(c,x,y-14.4);cairo_line_to(c,x,y+14);
    cairo_move_to(c,x-12,y+2.2);cairo_line_to(c,x,y+14.2);cairo_line_to(c,x+12,y+2.2);
    cairo_stroke(c);
}
string filename(string folder,int i){
    char code[24];snprintf(code,sizeof(code),"/f%04i.png",i);return folder+code;
}
int align(Image&stage,Image&motion){
    int best=0;double err=1e15;
    for(int y=288;y<=300;y++){
        double e=0;
        for(int j=0;j<motion.h-16;j+=3)
        for(int i=14;i<motion.w-16;i+=4){
            auto a=stage.pix(i+118,j+y),b=motion.pix(i,j);e+=abs(a[1]-b[1]);
        }
        if(e<err){best=y;err=e;}
    }
    cerr<<"Verified crop origin (118,"<<best<<") with mean channel error "<<err*12/(motion.w*motion.h)<<"\n";
    if(err*12/(motion.w*motion.h)>2.0)throw runtime_error("misaligned input region");
    return best;
}
void put(Image&screen,Image&stage,Image&moving,int y0){
    cairo_surface_flush(screen.s);
    for(int j=0;j<moving.h;j++){
        auto a=stage.pix(118,j+y0);
        auto b=moving.pix(0,j);
        auto q=screen.pix(118,j+y0);
        for(int i=0;i<moving.w;i++){
            // Keep static surfaces stable and feather over a 30px region, well
            // outside the silhouette of the rotating members and contact shadows.
            float t=min(1.f,min({i,j,moving.w-i-1,moving.h-j-1})/30.f);
            t=t*t*(3-2*t);
            for(int k=0;k<3;k++)q[i*4+k]=a[i*4+k]+(int)roundf((b[i*4+k]-a[i*4+k])*t);
            q[i*4+3]=255;
        }
    }
    cairo_surface_mark_dirty(screen.s);
}
int main(int argc,char**argv){
    if(argc!=4){
        cerr<<"compose first stop stdout|poster.png"<<endl;return 1;
    }
    Image stage("side/f0000.png"),screen("side/f0000.png"),p("moving/f0000.png"),leaf("leaf-image.png");
    int y0=align(stage,p);
    Image canvas(1920,1080);
    auto ctx=cairo_create(canvas.s);
    bool raw=string(argv[3])=="stdout";
    Rect left{20,20,1241,1040,25},top{1277,20,623,480,25},bottom{1277,516,623,544,25};
    for(int i=atoi(argv[1]);i<atoi(argv[2]);i++){
        Image motion(filename("moving",i));
        Image recon(filename("volume-frames",i%150));
        put(screen,stage,motion,y0);
        color(ctx,239,240,236);cairo_paint(ctx);
        draw(ctx,screen,left);
        draw(ctx,leaf,top);
        color(ctx,12,24,30);round(ctx,bottom);cairo_fill(ctx);
        draw(ctx,recon,{bottom.x+2,538,bottom.w-4,442,22},false);
        color(ctx,193,213,215);title(ctx,"Ideal reconstruction",1588.5,1006,28.);
        arrow(ctx,1588.5,508);
        cairo_surface_flush(canvas.s);
        if(raw){
            if(fwrite(canvas.pixels(),1,1920*1080*4,stdout)!=size_t(1920*1080*4))return 5;
        }else cairo_surface_write_to_png(canvas.s,argv[3]);
    }
    cairo_destroy(ctx);
}
