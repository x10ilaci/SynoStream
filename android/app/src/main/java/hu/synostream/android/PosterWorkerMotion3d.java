package hu.synostream.android;
/** Select real pre-rendered camera views; no mirroring or anisotropic scale. */
final class PosterWorkerMotion3d {
 static final class Plan {final String clip;final int index;Plan(String c,int i){clip=c;index=i;}}
 static double x(double t,double left,double scale,double right,int side){double work=side==1?Math.max(24*scale,left-16*scale):right+16*scale;if(t<2)return -70*scale+(work+70*scale)*Math.max(0,t)/2;if(t<8)return work;double u=Math.min(1,Math.max(0,(t-8)/2));return work*(1-u)-70*scale*u;}
 static Plan plan(double seconds,double left,double scale,double right,int side,java.util.Map<String,Integer> counts){double t=Math.max(0,Math.min(10,seconds)),u;String label=side==1?"right":"left",clip;
  if(t<2||t>=8){double origin=t<2?0:8;clip=t<2?"walk_right":"walk_left";double distance=Math.abs(x(t,left,scale,right,side)-x(origin,left,scale,right,side))/scale;u=(distance%44)/44;return new Plan(clip,Math.min(counts.get(clip)-1,(int)(u*counts.get(clip))));}
  if(t<2.3){clip="arrive_"+label;u=(t-2)/.3;}else if(t<7){clip="work_"+label;u=(t-2.3)/4.7;}else{clip="turn_"+label;u=t-7;}
  return new Plan(clip,Math.min(counts.get(clip)-1,Math.max(0,(int)(u*counts.get(clip)))));
 }
}
