(function(global){
 'use strict';
 const clamp=(x,a=0,b=1)=>Math.max(a,Math.min(b,x));
 const smooth=x=>{x=clamp(x);return x*x*(3-2*x)};
 const lerp=(a,b,u)=>a+(b-a)*u;
 const TIMES=[[0,0],[5,2.8],[5.35,3.05],[6.3,3.65],[7.45,4.5],[7.8,4.7],[10.2,6.5],[11,7.25],[12,8],[15,10]];
 function choreography(t){for(let i=1;i<TIMES.length;i++){const [a,x]=TIMES[i-1],[b,y]=TIMES[i];if(t<=b)return lerp(x,y,(t-a)/(b-a))}return 10}
 function corner(target,angle){
  const c=Math.cos(angle),s=Math.sin(angle);
  return {x:target.x+target.w*c+target.h*s,y:target.y+target.h+target.w*s-target.h*c};
 }
 function stateAt(t,data,W,H,target){
  t=clamp(t,0,data.duration);const q=choreography(t),index=Math.min(data.frames.length-1,Math.floor(t*data.fps)),f=data.frames[index],neutral=data.frames[data.neutral_frame||0],reach=data.frames[data.reach_frame];
  const referenceHeight=data.reference_actor_pixels||neutral.crop[3];
  const desiredHeight=clamp(data.preferred_actor_height*H/720,data.minimum_actor_height,data.maximum_actor_height);
  const neutralHandHeight=neutral.foot[1]-neutral.grip[1];
  const scale=Math.min(desiredHeight/referenceHeight,(H-8-target.y)/neutralHandHeight);
  const y=target.y+neutralHandHeight*scale;
  const eligible=referenceHeight*scale>=data.minimum_actor_height-.01&&y-Math.max(neutral.crop[3],referenceHeight)*scale>=4;
  const radius=Math.hypot(target.w,target.h),phi=Math.atan2(target.h,target.w);
  const angleFor=frame=>phi-Math.asin(clamp((target.y+target.h-y+(frame.foot[1]-frame.grip[1])*scale)/radius,-.999,.999));
  const peak=angleFor(reach);
  let angle=0;
  if(q>=2.8&&q<3.12){const u=clamp((q-2.8)/.32),v=u-1;angle=peak*(1+2.70158*v*v*v+1.70158*v*v)}
  else if(q>=3.12&&q<4.7)angle=peak;
  else if(q>=4.7&&q<6.5)angle=angleFor(f);
  if(!eligible)angle=0;
  const contact=corner(target,angle);
  const baseX=target.x+target.w-(neutral.grip[0]-neutral.foot[0])*scale;
  const alignX=contact.x-(f.grip[0]-f.foot[0])*scale;
  const offscreen=W+data.canvas.w*scale;
  let x,phase;
  if(q<2.8){const u=q/2.8;x=lerp(offscreen,baseX,u+.25*Math.sin(Math.PI*u));phase='entry'}
  else if(q<3.05){x=baseX-3*Math.sin(Math.PI*clamp((q-2.8)/.25));phase='impact'}
  else if(q<3.65){x=baseX+16*smooth((q-3.05)/.45);phase='inspect'}
  else if(q<4.5){x=lerp(baseX+16,alignX,smooth((q-3.65)/.85));phase='reach'}
  else if(q<6.5){x=alignX;phase='straighten'}
  else if(q<7.25){x=baseX+20*smooth((q-6.5)/.65);phase='release'}
  else if(q<8){x=baseX+20;phase='turn'}
  else{x=lerp(baseX+20,offscreen,smooth((q-8)/2));phase='exit'}
  const grip={x:x+(f.grip[0]-f.foot[0])*scale,y:y+(f.grip[1]-f.foot[1])*scale};
  return {index,frame:f,scale,x,y,angle,contact,grip,visible:t<data.duration&&eligible,phase,eligible,actorHeight:referenceHeight*scale};
 }
 function drawFrame(ctx,t,data,images,bg,button,W,H,target){
  ctx.imageSmoothingEnabled=true;ctx.imageSmoothingQuality='high';
  ctx.clearRect(0,0,W,H);ctx.drawImage(bg,0,0,W,H);
  const a=stateAt(t,data,W,H,target),f=a.frame;
  ctx.save();ctx.translate(target.x,target.y+target.h);ctx.rotate(a.angle);
  ctx.shadowColor='#0007';ctx.shadowBlur=9;ctx.shadowOffsetY=3;
  ctx.drawImage(button,0,-target.h,target.w,target.h);ctx.restore();
  if(a.visible){
   const radius=46*a.scale*data.canvas.w/(.45*352);
   ctx.save();const shadow=ctx.createRadialGradient(a.x,a.y+1,1,a.x,a.y+1,radius);shadow.addColorStop(0,'#0007');shadow.addColorStop(1,'#0000');
   ctx.translate(0,a.y+1);ctx.scale(1,.16);ctx.translate(0,-a.y-1);ctx.fillStyle=shadow;ctx.beginPath();ctx.arc(a.x,a.y+1,radius,0,Math.PI*2);ctx.fill();ctx.restore();
   const im=images[a.index];
   if(im){ctx.imageSmoothingEnabled=true;ctx.imageSmoothingQuality='high';ctx.drawImage(im,a.x+(f.crop[0]-f.foot[0])*a.scale,a.y+(f.crop[1]-f.foot[1])*a.scale,f.crop[2]*a.scale,f.crop[3]*a.scale)}
  }
  ctx.save();ctx.font='12px Arial, sans-serif';ctx.fillStyle='#978ca5';ctx.textAlign='right';ctx.fillText(data.credit,W-20,H-14);ctx.restore();
  return a;
 }
 global.WalleScene={stateAt,drawFrame,corner,choreography};
})(typeof window!=='undefined'?window:globalThis);
