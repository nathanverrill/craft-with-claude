/* A still of the composed volume: rays through the blocks, sun with shadows, sky light, haze. See render.py. */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <math.h>
#include <string.h>
#include <pthread.h>
#include <fcntl.h>
#include <sys/mman.h>
#include <sys/stat.h>
typedef struct { uint8_t r,g,b,kind; } Col;    /* kind: 0 air, 1 full, 2 lower slab, 3 upper slab, 4 post, 5 thin (bars, pane), 6 glass, 7 water, 8 leaves, 9 carpet, 10 stair, 11 lamp, 12 plant */
static int32_t *idx; static uint16_t *sec; static Col *pal; static int W,D,NY=24; static float sun[3]; static int gx,gz;
static void *map(const char*p){int f=open(p,O_RDONLY);struct stat s;fstat(f,&s);if(!s.st_size)return 0;return mmap(0,s.st_size,PROT_READ,MAP_PRIVATE,f,0);}
static inline int get(int x,int y,int z){ if(y<0||y>=384)return 0; if(x<0||z<0||x>=W||z>=D) return y<=64?gx:0;
 int32_t i=idx[((y>>4)*(D>>4)+(z>>4))*(W>>4)+(x>>4)]; if(i==0) return 0; if(i<0) return -i-1; return sec[(size_t)(i-1)*4096+((y&15)<<8|(z&15)<<4|(x&15))]; }
static inline uint32_t hash(int x,int y,int z){uint32_t h=x*374761393u+y*668265263u+z*2147483647u;h=(h^(h>>13))*1274126177u;return h^(h>>16);}
static int boxhit(const float*o,const float*d,int x,int y,int z,const float*b,float*t,int*ax){ float t0=-1e9f,t1=1e9f;int a0=0;int c[3]={x,y,z};
 for(int a=0;a<3;a++){float lo=c[a]+b[a],hi=c[a]+b[a+3];if(fabsf(d[a])<1e-9f){if(o[a]<lo||o[a]>hi)return 0;continue;}float p=(lo-o[a])/d[a],q=(hi-o[a])/d[a];if(p>q){float s=p;p=q;q=s;}if(p>t0){t0=p;a0=a;}if(q<t1)t1=q;}
 if(t0>t1||t1<0)return 0;*t=t0>0?t0:0;*ax=a0;return 1;}
static const float B[8][6]={{0,0,0,1,1,1},{0,0,0,1,.5,1},{0,.5,0,1,1,1},{.36,0,.36,.64,1,.64},{.44,0,0,.56,1,1},{0,0,.44,1,1,.56},{0,0,0,1,.07,1},{.1,0,.1,.9,.8,.9}};
/* first thing hit: returns block, sets t and axis. shade: also counts what lets some light by */
static int march(const float*o,const float*d,float maxt,float*th,int*ax,int shadow,float*tint){
 int x=floorf(o[0]),y=floorf(o[1]),z=floorf(o[2]),sx=d[0]>0?1:-1,sy=d[1]>0?1:-1,sz=d[2]>0?1:-1;
 float ix=fabsf(1/(d[0]==0?1e-9f:d[0])),iy=fabsf(1/(d[1]==0?1e-9f:d[1])),iz=fabsf(1/(d[2]==0?1e-9f:d[2]));
 float tx=(sx>0?x+1-o[0]:o[0]-x)*ix,ty=(sy>0?y+1-o[1]:o[1]-y)*iy,tz=(sz>0?z+1-o[2]:o[2]-z)*iz,t=0;int a=1;int last=-1;
 while(t<maxt){
  if(y>=384&&sy>0)return 0; if(y<0)return 0;
  int id=get(x,y,z);
  if(id){int k=pal[id].kind;float tt;int aa;
   if(k==1||k==11){*th=t;*ax=a;return id;}
   if(k==8){ if(!shadow||(hash(x,y,z)&7)){*th=t;*ax=a;return id;} }
   else if(k==7){ if(shadow)return 0; *th=t;*ax=a;return id; }
   else if(k==6){ if(last!=id){tint[0]*=.55f+.45f*pal[id].r/255;tint[1]*=.55f+.45f*pal[id].g/255;tint[2]*=.55f+.45f*pal[id].b/255;tint[3]*=.72f;} }
   else {int lo,hi; if(k==2)lo=hi=1;else if(k==3)lo=hi=2;else if(k==4)lo=hi=3;else if(k==5){lo=4;hi=5;}else if(k==9)lo=hi=6;else if(k==12)lo=hi=7;else {lo=1;hi=1;}
    float best=1e9f;int ba=0; for(int q=lo;q<=hi;q++) if(boxhit(o,d,x,y,z,B[q],&tt,&aa)&&tt<best){best=tt;ba=aa;}
    if(k==10){ float s[6]={0,.5,.25,1,1,.75}; if(boxhit(o,d,x,y,z,s,&tt,&aa)&&tt<best){best=tt;ba=aa;} }
    if(best<1e8f && !((k==5||k==12)&&(hash(x*3+(int)(best*37),y,z)&1)) ){*th=best;*ax=ba;return id;} }
   last=id;
  } else last=0;
  if(tx<ty&&tx<tz){t=tx;tx+=ix;x+=sx;a=0;}else if(ty<tz){t=ty;ty+=iy;y+=sy;a=1;}else{t=tz;tz+=iz;z+=sz;a=2;}
 } return 0;}
static float cam[3],fw[3],rt[3],up[3],fl;static int PW,PH,ortho;static float oscale;static uint8_t*img;static int nextrow;static pthread_mutex_t mu=PTHREAD_MUTEX_INITIALIZER;
static void skyc(const float*d,float*c){float h=d[1]<0?0:d[1];h=powf(h,.55f);c[0]=205-120*h;c[1]=222-85*h;c[2]=240-25*h;}
static void trace(float*o,float*d,float*c){
 float tint[4]={1,1,1,1},t;int ax;float far=6000;int id=march(o,d,far,&t,&ax,0,tint);float s[3];skyc(d,s);
 if(!id){for(int q=0;q<3;q++)c[q]=s[q]*(tint[q]*.6f+.4f);return;}
 float p[3]={o[0]+d[0]*t,o[1]+d[1]*t,o[2]+d[2]*t},n[3]={0,0,0};n[ax]=d[ax]>0?-1:1;
 int bx=floorf(p[0]-n[0]*.01f),by=floorf(p[1]-n[1]*.01f),bz=floorf(p[2]-n[2]*.01f);
 float v=.94f+.12f*(hash(bx,by,bz)&255)/255.f; if(pal[id].kind==8)v=.82f+.36f*(hash(bx,by,bz)&255)/255.f;
 float q[3]={p[0]+n[0]*.02f,p[1]+n[1]*.02f,p[2]+n[2]*.02f},dt=n[0]*sun[0]+n[1]*sun[1]+n[2]*sun[2],li=0;
 if(dt>0){float tt;int aa;float ti[4]={1,1,1,1};if(!march(q,sun,900,&tt,&aa,1,ti))li=dt*ti[3];}
 /* open sky: a few short rays */ float occ=0;static const float R[5][3]={{0,1,0},{.8,.55,.2},{-.8,.55,-.2},{.2,.55,-.8},{-.2,.55,.8}};
 for(int k=0;k<5;k++){float r[3]={R[k][0]+n[0]*.6f,R[k][1]+n[1]*.6f,R[k][2]+n[2]*.6f};float tt;int aa;float ti[4]={1,1,1,1};if(march(q,r,14,&tt,&aa,1,ti))occ+=.2f*(1-tt/14);}
 float amb=(ax==1?(n[1]>0?.52f:.30f):(ax==0?.42f:.46f))*(1-.75f*occ);
 float L[3]={amb*1.0f+li*.66f,amb*1.04f+li*.63f,amb*1.12f+li*.55f}; if(pal[id].kind==11){L[0]=L[1]=L[2]=1.1f;}
 float base[3]={pal[id].r*v,pal[id].g*v,pal[id].b*v}; float f=1-expf(-t/4200.f);
 for(int k=0;k<3;k++){float w=base[k]*L[k]; if(pal[id].kind==7)w=w*.75f+s[k]*.22f; w*=tint[k]; if(tint[3]<1)w=w*.88f+s[k]*.10f; c[k]=ortho?w:w*(1-f)+s[k]*f;}
}
static void*work(void*_){for(;;){pthread_mutex_lock(&mu);int r=nextrow++;pthread_mutex_unlock(&mu);if(r>=PH)return 0;
 for(int i=0;i<PW;i++){float acc[3]={0,0,0};for(int s=0;s<4;s++){float u=(i+.25f+.5f*(s&1)-PW/2.f),v=(PH/2.f-(r+.25f+.5f*(s>>1)));float o[3],d[3],c[3];
  if(ortho){for(int k=0;k<3;k++){o[k]=cam[k]+(rt[k]*u+up[k]*v)*oscale;d[k]=fw[k];}}
  else{float l=0;for(int k=0;k<3;k++){o[k]=cam[k];d[k]=fw[k]*fl+rt[k]*u+up[k]*v;l+=d[k]*d[k];}l=sqrtf(l);for(int k=0;k<3;k++)d[k]/=l;}
  trace(o,d,c);for(int k=0;k<3;k++)acc[k]+=c[k]/4;}
  for(int k=0;k<3;k++){float w=acc[k];img[(r*PW+i)*3+k]=w<0?0:w>255?255:(uint8_t)w;}}}}
int main(int n,char**a){ /* index.raw sections.bin palette.bin W D gx | cam3 yaw pitch fov PW PH ortho oscale sunyaw sunpitch out */
 idx=map(a[1]);sec=map(a[2]);pal=map(a[3]);W=atoi(a[4]);D=atoi(a[5]);gx=atoi(a[6]);for(int k=0;k<3;k++)cam[k]=atof(a[7+k]);
 float y=atof(a[10])*M_PI/180,p=atof(a[11])*M_PI/180,fov=atof(a[12])*M_PI/180;PW=atoi(a[13]);PH=atoi(a[14]);ortho=atoi(a[15]);oscale=atof(a[16]);float sy=atof(a[17])*M_PI/180,sp=atof(a[18])*M_PI/180;
 fw[0]=-sinf(y)*cosf(p);fw[1]=-sinf(p);fw[2]=cosf(y)*cosf(p);rt[0]=-cosf(y);rt[1]=0;rt[2]=-sinf(y);
 up[0]=rt[1]*fw[2]-rt[2]*fw[1];up[1]=rt[2]*fw[0]-rt[0]*fw[2];up[2]=rt[0]*fw[1]-rt[1]*fw[0];
 fl=PW/2.f/tanf(fov/2);sun[0]=-sinf(sy)*cosf(sp);sun[1]=sinf(sp);sun[2]=cosf(sy)*cosf(sp);
 img=malloc(PW*PH*3);pthread_t t[10];for(int i=0;i<10;i++)pthread_create(t+i,0,work,0);for(int i=0;i<10;i++)pthread_join(t[i],0);
 FILE*f=fopen(a[19],"wb");fprintf(f,"P6 %d %d 255\n",PW,PH);fwrite(img,3,PW*PH,f);fclose(f);return 0;}
