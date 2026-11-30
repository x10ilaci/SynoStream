"""Monotonic, UI-independent visual components policy and shared scene choreography."""
import math

class IdleGate:
    DELAY = 300.0
    DURATION = 10.0
    def __init__(self, clock, repeat=True):
        self.clock=clock;self.deadline=clock()+self.DELAY;self.repeat=repeat;self.spent=False
        self.allowed=False;self.running=False;self.disposed=False
    @property
    def waiting(self):
        return self.allowed and not self.running and not self.disposed and (self.repeat or not self.spent)
    def activity(self):
        self.running=False;self.spent=False;self.deadline=self.clock()+self.DELAY
    def environment(self, allowed):
        allowed=bool(allowed) and not self.disposed
        if allowed!=self.allowed:
            self.running=False;self.deadline=self.clock()+self.DELAY;self.allowed=allowed
    def start(self):
        if not self.waiting or self.clock()<self.deadline:return False
        self.running=True;self.spent=True;return True
    def finish(self):
        self.running=False;self.deadline=self.clock()+self.DELAY
    def preview(self):
        if not self.allowed or self.disposed:return False
        self.spent=False;self.deadline=self.clock();return self.start()
    def dispose(self):self.activity();self.allowed=False;self.disposed=True


def pose(seconds):
    t=max(0.,min(10.,seconds));walking=t<2 or 7<=t<7.4 or t>=8
    tick=math.floor(t*8);swing=24*math.sin(tick*math.pi/2) if walking else 0
    roll=2<=t<5.5;press=5.5<=t<7
    return dict(walking=walking,direction=-1 if t>=8 else 1,
                stride=swing,bob=abs(swing)/18 if walking else 0,
                arm=-90+22*math.sin(t*7) if roll else (-18+4*math.sin(t*9) if press else -swing*.7),
                other_arm=swing*.7 if walking else 12,
                head=-8 if 7<=t<8 else 0,
                roller=roll,press=press,inspect=7<=t<8)

def travel(seconds,width,poster_left,scale,poster_right=None,side=1):
    work=max(24*scale,poster_left-16*scale) if side==1 else poster_right+16*scale
    if seconds<2:return -70*scale+(work+70*scale)*max(0,seconds)/2
    if seconds<7:return work
    if seconds<8:return work-14*scale*side*max(0.,min(1.,(seconds-7.16)/.24))
    return (work-14*scale*side)*(1-(seconds-8)/2)-70*scale*(seconds-8)/2

def joint_point(pivot,point,degrees):
    angle=math.radians(degrees);c=math.cos(angle);s=math.sin(angle)
    return pivot[0]+point[0]*c-point[1]*s,pivot[1]+point[0]*s+point[1]*c
