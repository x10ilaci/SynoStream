"""Offline-rendered rigid toy model: frame choice only, never image mirroring."""
CLIPS={'walk_right':16,'walk_left':16,'arrive_right':8,'arrive_left':20,'work_right':60,'work_left':60,'turn_right':32,'turn_left':32}

def actor_x(seconds,left,scale,right,side,entry=-70):
    work=max(24*scale,left-16*scale) if side==1 else right+16*scale
    if seconds<2:return entry*scale+(work-entry*scale)*max(0,seconds)/2
    if seconds<8:return work
    u=min(1.,max(0.,(seconds-8)/2));return work*(1-u)-70*scale*u

def frame_plan(seconds,left,scale,right,side,counts=None,entry=-70):
    counts=counts or CLIPS;t=max(0.,min(10.,seconds));label='right' if side==1 else 'left'
    if t<2 or t>=8:
        origin=0 if t<2 else 8;clip='walk_right' if t<2 else 'walk_left'
        distance=abs(actor_x(t,left,scale,right,side,entry)-actor_x(origin,left,scale,right,side,entry))/scale
        u=(distance%44)/44;index=min(counts[clip]-1,int(u*counts[clip]))
        return clip,index
    if t<2.3:clip='arrive_'+label;u=(t-2)/.3
    elif t<7:clip='work_'+label;u=(t-2.3)/4.7
    else:clip='turn_'+label;u=t-7
    return clip,min(counts[clip]-1,max(0,int(u*counts[clip])))
