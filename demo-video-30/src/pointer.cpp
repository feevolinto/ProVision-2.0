// Smooth only the mouse, preserving the live UI and all click targets.
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdio>
#include <deque>
#include <vector>
using namespace std;
constexpr int W=1920,H=960,N=W*H*3/2;
struct Frame{
 vector<unsigned char> pic=vector<unsigned char>(N);
 int x=-1,y=-1;
 void locate(){
  // Test the dark arrowhead, white outline, and tail. The recorded pointer
  // is 30 x 38 physical pixels at the capture's 1.25 display scale.
  int best=0;
  for(int j=0;j<H-38;j++){
   const auto *p=pic.data()+j*W;
   for(int i=0;i<W-30;i++,p++){
    if(p[13*W+6]>83||p[13*W+2]<175||p[16*W+14]>93||p[8*W+15]<172||p[26*W+15]>90)continue;
    int score=0;
    for(int r=7;r<21;r++){
     score+=p[r*W+6]<80;
     score+=p[r*W+2]>175;
     score+=p[r*W+int(1.27*r)-4]<96;
     score+=p[r*W+int(1.27*r)]>152;
    }
    for(int r=21;r<31;r++){
     int c=12+(r-21)/2;
     score+=p[r*W+c]<88;
     score+=p[r*W+c+5]>147;
    }
    if(score>best&&score>=63){best=score;x=i;y=j;}
   }
  }
 }
};
deque<Frame> q;
int changed=0,seen=0,total=0;
void emit(int k){
 const Frame& a=q[k]; ++total;
 int x=a.x,y=a.y;
 auto original=[&](){fwrite(a.pic.data(),1,N,stdout);};
 if(x<0){original();return;} ++seen;
 double X=0,Y=0,weight=0;
 for(int d=-4;d<=4;d++){
  const Frame& b=q[clamp(k+d,0,int(q.size())-1)];
  if(b.x<0||hypot(x-b.x,y-b.y)>150*abs(d)+25)continue;
  double w=exp(-d*d/5.8);
  X+=b.x*w;Y+=b.y*w;weight+=w;
 }
 int dx=lround(X/weight)-x,dy=lround(Y/weight)-y;
 if(hypot(dx,dy)<1.5||hypot(dx,dy)>125){original();return;}
 // In a moving shot choose the nearest matching unobstructed background.
 int idx=-1,best=100000000;
 for(int j=0;j<int(q.size());j++){
  const auto& b=q[j];
  if(b.x<0||(abs(b.x-x)<37&&abs(b.y-y)<44))continue;
  int score=36*abs(k-j);
  for(int r=-3;r<42;r+=3)for(int c=-3;c<34;c+=3){
   if(c>=0&&c<30&&r>=0&&r<38)continue;
   if(x+c<0||x+c>=W||y+r<0||y+r>=H)continue;
   int u=(y+r)*W+x+c;score+=abs(a.pic[u]-b.pic[u]);
  }
  if(score<best){idx=j;best=score;}
 }
 if(idx<0||best>1750){original();return;}
 ++changed;
 static vector<unsigned char> dst(N);
 copy(a.pic.begin(),a.pic.end(),dst.begin());
 for(int plane=0;plane<3;plane++){
  int s=plane?2:1,w=W/s,base=plane?W*H+(plane-1)*W*H/4:0;
  for(int pass=0;pass<2;pass++)for(int r=-2;r<=40;r+=s)for(int c=-2;c<=30;c+=s){
   bool head=r<=31&&c<=r*1.29+4&&r<33-.54*c;
   bool tail=r>=16&&r<=38&&abs(c-(r*.5+2))<=6;
   if(!head&&!tail)continue;
   int xx=x+c,yy=y+r;
   if(min(xx,xx+dx)<0||max(xx,xx+dx)>=W||min(yy,yy+dy)<0||max(yy,yy+dy)>=H)continue;
   int u=base+yy/s*w+xx/s,v=base+(yy+dy)/s*w+(xx+dx)/s;
   if(!pass)dst[u]=q[idx].pic[u];
   else if(a.pic[yy*W+xx]<118||abs(a.pic[yy*W+xx]-q[idx].pic[yy*W+xx])>8)
     dst[v]=a.pic[u];
  }
 }
 fwrite(dst.data(),1,N,stdout);
}
int main(){
 int k=0;
 while(true){
  q.emplace_back();Frame& f=q.back();
  if(fread(f.pic.data(),1,N,stdin)!=N){q.pop_back();break;}
  f.locate();
  if(int(q.size())>k+5){emit(k++);if(k>5){q.pop_front();--k;}}
 }
 while(k<int(q.size()))emit(k++);
 fprintf(stderr,"Pointer found %d/%d frames, adjusted %d\n",seen,total,changed);
}
