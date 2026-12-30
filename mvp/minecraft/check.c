/* What in the volume does not touch the ground: flood from every ground cell through solid faces. Writes the loose cells as int32 x,y,z,block. */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <fcntl.h>
#include <sys/mman.h>
#include <sys/stat.h>
static int32_t*idx;static uint16_t*sec;static uint8_t*solid;static int W,D;static uint8_t*seen;
static void*map(const char*p){int f=open(p,O_RDONLY);struct stat s;fstat(f,&s);return mmap(0,s.st_size,PROT_READ,MAP_PRIVATE,f,0);}
static inline int get(int x,int y,int z){int32_t i=idx[((y>>4)*(D>>4)+(z>>4))*(W>>4)+(x>>4)];if(i<=0)return i?-i-1:0;return sec[(size_t)(i-1)*4096+((y&15)<<8|(z&15)<<4|(x&15))];}
#define N(x,y,z) (((size_t)(y)*D+(z))*W+(x))
#define SEEN(n) (seen[(n)>>3]>>((n)&7)&1)
#define MARK(n) seen[(n)>>3]|=1<<((n)&7)
static uint64_t*st;static size_t sp,cap;
static inline void push(int x,int y,int z){size_t n=N(x,y,z);if(SEEN(n)||!solid[get(x,y,z)])return;MARK(n);if(sp==cap)st=realloc(st,(cap*=2)*8);st[sp++]=(uint64_t)y<<40|(uint64_t)z<<20|x;}
int main(int n,char**a){/* index sections solid top(int16) W D out */
 idx=map(a[1]);sec=map(a[2]);solid=map(a[3]);int16_t*top=map(a[4]);W=atoi(a[5]);D=atoi(a[6]);seen=calloc((size_t)W*D*384/8+1,1);cap=1<<26;st=malloc(cap*8);
 for(int z=0;z<D;z++)for(int x=0;x<W;x++){push(x,64,z);for(int k=0;k<4;k++)push(x,top[(size_t)z*W+x]+64-k,z);
  while(sp){uint64_t v=st[--sp];int X=v&0xfffff,Z=v>>20&0xfffff,Y=v>>40;if(X)push(X-1,Y,Z);if(X<W-1)push(X+1,Y,Z);if(Z)push(X,Y,Z-1);if(Z<D-1)push(X,Y,Z+1);if(Y)push(X,Y-1,Z);if(Y<383)push(X,Y+1,Z);}}
 FILE*f=fopen(a[7],"wb");long c=0;for(int y=65;y<384;y++)for(int z=0;z<D;z++)for(int x=0;x<W;x++){int b=get(x,y,z);if(b&&solid[b]&&!SEEN(N(x,y,z))){int32_t r[4]={x,y-64,z,b};fwrite(r,16,1,f);c++;}}
 fclose(f);printf("%ld\n",c);return 0;}
