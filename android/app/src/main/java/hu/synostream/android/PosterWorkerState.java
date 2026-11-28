package hu.synostream.android;
import java.util.function.LongSupplier;
/** Monotonic idle state and matching Windows choreography; no Android dependency. */
final class PosterWorkerState {
 static final long DELAY=600000,DURATION=10000;
 final LongSupplier clock;long deadline;boolean allowed,running,disposed;
 PosterWorkerState(LongSupplier c){clock=c;deadline=c.getAsLong()+DELAY;}
 void activity(){running=false;deadline=clock.getAsLong()+DELAY;}
 void environment(boolean value){value=value&&!disposed;if(value!=allowed){activity();allowed=value;}}
 boolean start(){if(disposed||!allowed||running||clock.getAsLong()<deadline)return false;running=true;return true;}
 void finish(){activity();}
 boolean preview(){if(!allowed||disposed)return false;deadline=clock.getAsLong();return start();}
 void dispose(){activity();allowed=false;disposed=true;}
 static final class Pose {
  boolean walking,roller,press,inspect;int direction;double stride,bob,arm,otherArm,head;
 }
 static Pose pose(double seconds){double t=Math.max(0,Math.min(10,seconds));Pose p=new Pose();p.walking=t<2||t>=7&&t<7.4||t>=8;p.direction=t>=8?-1:1;p.stride=p.walking?24*Math.sin(Math.floor(t*8)*Math.PI/2):0;p.bob=p.walking?Math.abs(p.stride)/18:0;p.roller=t>=2&&t<5.5;p.press=t>=5.5&&t<7;p.inspect=t>=7&&t<8;p.arm=p.roller?-90+22*Math.sin(t*7):p.press?-18+4*Math.sin(t*9):-p.stride*.7;p.otherArm=p.walking?p.stride*.7:12;p.head=p.inspect?-8:0;return p;}
 static double travel(double t,double left,double scale){return travel(t,left,scale,0,1);}
 static double travel(double t,double left,double scale,double right,int side){double work=side==1?Math.max(24*scale,left-16*scale):right+16*scale;if(t<2)return -70*scale+(work+70*scale)*Math.max(0,t)/2;if(t<7)return work;if(t<8)return work-14*scale*side*Math.max(0,Math.min(1,(t-7.16)/.24));return (work-14*scale*side)*(1-(t-8)/2)-70*scale*(t-8)/2;}
}
