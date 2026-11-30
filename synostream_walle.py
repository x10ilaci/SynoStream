"""Approved WALL·E choreography, ported from supplied scene.js; no runtime 3D."""
from dataclasses import dataclass
from pathlib import Path,PurePosixPath
from threading import Event
import json,math,weakref
from PyQt6.QtCore import QObject,QRunnable,QThreadPool,pyqtSignal,pyqtSlot,Qt,QRect,QRectF,QPoint,QSize
from PyQt6.QtGui import QImage,QImageReader,QPainter,QColor,QRadialGradient,QFont
from PyQt6.QtWidgets import QWidget,QGraphicsOpacityEffect

DIRECTORY=Path(__file__).resolve().parent/'assets/walle'
MAX_DECODED_BYTES=192*1024*1024
TIMES=((0,0),(5,2.8),(5.35,3.05),(6.3,3.65),(7.45,4.5),(7.8,4.7),(10.2,6.5),(11,7.25),(12,8),(15,10))
def clamp(x,a=0,b=1):return max(a,min(b,x))
def smooth(x):
    x=clamp(x);return x*x*(3-2*x)
def lerp(a,b,u):return a+(b-a)*u
def choreography(t):
    for (a,x),(b,y) in zip(TIMES,TIMES[1:]):
        if t<=b:return lerp(x,y,(t-a)/(b-a))
    return 10

def corner(target,angle):
    x,y,w,h=target;c=math.cos(angle);s=math.sin(angle)
    return x+w*c+h*s,y+h+w*s-h*c

def state_at(t,data,W,H,target):
    t=clamp(t,0,data['duration']);q=choreography(t);index=min(len(data['frames'])-1,math.floor(t*data['fps']))
    f=data['frames'][index];neutral=data['frames'][data.get('neutral_frame',0)];reach=data['frames'][data['reach_frame']]
    reference=data.get('reference_actor_pixels',neutral['crop'][3]);desired=clamp(data['preferred_actor_height']*H/720,data['minimum_actor_height'],data['maximum_actor_height'])
    hand_height=neutral['foot'][1]-neutral['grip'][1];tx,ty,tw,th=target
    scale=min(desired/reference,(H-8-ty)/hand_height);y=ty+hand_height*scale
    eligible=reference*scale>=data['minimum_actor_height']-.01 and y-max(neutral['crop'][3],reference)*scale>=4
    radius=math.hypot(tw,th);phi=math.atan2(th,tw)
    def angle_for(frame):return phi-math.asin(clamp((ty+th-y+(frame['foot'][1]-frame['grip'][1])*scale)/radius,-.999,.999))
    peak=angle_for(reach);angle=0
    if 2.8<=q<3.12:
        u=clamp((q-2.8)/.32);v=u-1;angle=peak*(1+2.70158*v*v*v+1.70158*v*v)
    elif 3.12<=q<4.7:angle=peak
    elif 4.7<=q<6.5:angle=angle_for(f)
    if not eligible:angle=0
    contact=corner(target,angle);base=tx+tw-(neutral['grip'][0]-neutral['foot'][0])*scale
    align=contact[0]-(f['grip'][0]-f['foot'][0])*scale;offscreen=W+data['canvas']['w']*scale
    if q<2.8:
        u=q/2.8;x=lerp(offscreen,base,u+.25*math.sin(math.pi*u));phase='entry'
    elif q<3.05:x=base-3*math.sin(math.pi*clamp((q-2.8)/.25));phase='impact'
    elif q<3.65:x=base+16*smooth((q-3.05)/.45);phase='inspect'
    elif q<4.5:x=lerp(base+16,align,smooth((q-3.65)/.85));phase='reach'
    elif q<6.5:x=align;phase='straighten'
    elif q<7.25:x=base+20*smooth((q-6.5)/.65);phase='release'
    elif q<8:x=base+20;phase='turn'
    else:x=lerp(base+20,offscreen,smooth((q-8)/2));phase='exit'
    grip=(x+(f['grip'][0]-f['foot'][0])*scale,y+(f['grip'][1]-f['foot'][1])*scale)
    return dict(index=index,frame=f,scale=scale,x=x,y=y,angle=angle,contact=contact,grip=grip,visible=t<data['duration'] and eligible,phase=phase,eligible=eligible,actorHeight=reference*scale)

@dataclass(frozen=True)
class WalleData:
    metadata:dict
    images:dict
    decoded_bytes:int

def load_animation(directory,cancel=None,dpr=1.):
    directory=Path(directory);cancel=cancel or Event();d=json.loads((directory/'animation.json').read_text(encoding='utf-8-sig'))
    if (d.get('duration'),d.get('fps'),d.get('canvas'),len(d.get('frames',[])))!=(15,24,{'w':704,'h':704},360):raise ValueError('Invalid WALL·E metadata')
    if not isinstance(d.get('credit'),str) or not 0<len(d['credit'])<1000:raise ValueError('Invalid WALL·E credit')
    for key in ('neutral_frame','reach_frame'):
        if type(d.get(key)) is not int or not 0<=d[key]<360:raise ValueError('Invalid reference frame')
    if not 0<d['minimum_actor_height']<=d['preferred_actor_height']<=d['maximum_actor_height']<=300:raise ValueError('Invalid actor height')
    unique={}
    for f in d['frames']:
        name=f['file'];path=PurePosixPath(name)
        if path.is_absolute() or path.parts[:1]!=('frames',) or '..' in path.parts or '\\' in name or path.suffix!='.png':raise ValueError('Invalid frame path')
        crop=f['crop']
        if len(crop)!=4 or any(type(v) is not int for v in crop) or min(crop)<0 or min(crop[2:])<=0 or crop[0]+crop[2]>704 or crop[1]+crop[3]>704:raise ValueError('Invalid crop')
        for key in ('foot','grip'):
            if len(f[key])!=2 or any(not isinstance(v,(int,float)) or not math.isfinite(v) or not 0<=v<=704 for v in f[key]):raise ValueError('Invalid anchor')
        if name in unique and unique[name]['crop']!=crop:raise ValueError('Inconsistent frame crop')
        unique[name]=f
    total=sum(f['crop'][2]*f['crop'][3]*4 for f in unique.values())
    factor=min(1.,260*max(1.,min(3.,dpr))/d['reference_actor_pixels'],math.sqrt(MAX_DECODED_BYTES/(total*1.02)))
    images={};decoded=0
    for name,f in unique.items():
        if cancel.is_set():return None
        reader=QImageReader(str(directory/name));size=reader.size()
        if (size.width(),size.height())!=tuple(f['crop'][2:]):raise ValueError('Frame dimensions differ')
        image=reader.read()
        if image.isNull() or not image.hasAlphaChannel():raise ValueError('Invalid transparent PNG')
        if factor<1:image=image.scaled(QSize(max(1,round(size.width()*factor)),max(1,round(size.height()*factor))),Qt.AspectRatioMode.IgnoreAspectRatio,Qt.TransformationMode.SmoothTransformation)
        image=image.convertToFormat(QImage.Format.Format_ARGB32_Premultiplied);image.setDevicePixelRatio(1.)
        decoded+=image.sizeInBytes()
        if decoded>MAX_DECODED_BYTES:raise ValueError('WALL·E cache budget exceeded')
        images[name]=image
    return None if cancel.is_set() else WalleData(d,images,decoded)

class _Signals(QObject):done=pyqtSignal(object,str)
class _Prepare(QRunnable):
    def __init__(self,directory,cancel,dpr):super().__init__();self.directory=directory;self.cancel=cancel;self.dpr=dpr;self.signals=_Signals()
    def run(self):
        try:
            data=load_animation(self.directory,self.cancel,self.dpr)
            if data is not None and not self.cancel.is_set():self.signals.done.emit(data,'')
        except Exception as error:
            if not self.cancel.is_set():self.signals.done.emit(None,str(error))
class WalleStore(QObject):
    changed=pyqtSignal()
    def __init__(self,parent=None,directory=DIRECTORY,dpr=1.):
        super().__init__(parent);self.directory=directory;self.dpr=dpr;self.data=None;self.error='';self.loading=False;self.closed=False;self.cancel=Event();self.job=None
    def prepare(self):
        if self.closed or self.loading or self.data is not None or self.error:return
        self.loading=True;self.job=_Prepare(self.directory,self.cancel,self.dpr);self.job.signals.done.connect(self._prepared);QThreadPool.globalInstance().start(self.job)
    @pyqtSlot(object,str)
    def _prepared(self,data,error):
        if self.closed or self.job is None or self.sender() is not self.job.signals:return
        self.loading=False;self.job=None;self.data=data;self.error=error;self.changed.emit()
    def release(self):
        self.cancel.set();self.data=None;self.loading=False
        if self.job is not None:
            try:self.job.signals.done.disconnect(self._prepared)
            except (TypeError,RuntimeError):pass
        self.job=None;self.cancel=Event()
    def close(self):
        self.release();self.closed=True;self.cancel.set()


class ButtonSnapshot:
    """Opacity affects paint only: widget geometry, layout and enabled state stay intact."""
    def __init__(self,button,window):
        self.button=weakref.ref(button);self.effect=None;self.restored=False
        self.rect=QRectF(QRect(button.mapTo(window,QPoint()),button.size()));self.image=button.grab()
        if self.image.isNull():raise ValueError('Empty settings snapshot')
        if button.graphicsEffect() is not None:raise ValueError('Settings button already has an effect')
    def hide_original(self):
        button=self.button()
        if button is None:return False
        effect=QGraphicsOpacityEffect(button);effect.setOpacity(0.);button.setGraphicsEffect(effect);self.effect=effect;return True
    def restore(self):
        if self.restored:return
        self.restored=True
        button=self.button()
        try:
            if button is not None and button.graphicsEffect() is self.effect:button.setGraphicsEffect(None)
        except RuntimeError:pass # Its owning window may already be destroyed.
        self.effect=None

def target_geometry(button,window,data):
    if button is None or not button.isVisibleTo(window) or not button.isEnabled() or button.graphicsEffect() is not None:return None
    rect=QRectF(QRect(button.mapTo(window,QPoint()),button.size()));limits=data['target_constraints']
    if rect.width()<limits['min_width'] or not limits['min_height']<=rect.height()<=limits['max_height'] or not QRectF(window.rect()).contains(rect):return None
    target=(rect.x(),rect.y(),rect.width(),rect.height())
    if not state_at(0,data,window.width(),window.height(),target)['eligible']:return None
    # Check the full work envelope, not the intentionally offscreen entry/exit.
    for i in range(120,289):
        a=state_at(i/24,data,window.width(),window.height(),target);f=a['frame'];s=a['scale']
        r=QRectF(a['x']+(f['crop'][0]-f['foot'][0])*s,a['y']+(f['crop'][1]-f['foot'][1])*s,f['crop'][2]*s,f['crop'][3]*s)
        if not QRectF(window.rect()).contains(r):return None
    return rect

class WalleOverlay(QWidget):
    def __init__(self,parent,data,snapshot):
        super().__init__(parent);self.data=data;self.snapshot=snapshot;self.seconds=0.;r=snapshot.rect;self.target=(r.x(),r.y(),r.width(),r.height())
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents);self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground);self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground);self.setFocusPolicy(Qt.FocusPolicy.NoFocus);self.hide()
    def cleanup(self):self.snapshot.restore()
    def paintEvent(self,event):
        if not 0<=self.seconds<15:return
        d=self.data.metadata;a=state_at(self.seconds,d,self.width(),self.height(),self.target)
        p=QPainter(self);p.setRenderHint(QPainter.RenderHint.Antialiasing);p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        x,y,w,h=self.target;p.save();p.translate(x,y+h);p.rotate(math.degrees(a['angle']))
        p.drawPixmap(QRectF(0,-h,w,h),self.snapshot.image,QRectF(self.snapshot.image.rect()));p.restore()
        if a['visible']:
            f=a['frame'];s=a['scale'];radius=46*s*d['canvas']['w']/(.45*352)
            p.save();p.translate(0,a['y']+1);p.scale(1,.16);p.translate(0,-a['y']-1)
            gradient=QRadialGradient(a['x'],a['y']+1,radius);gradient.setColorAt(0,QColor(0,0,0,119));gradient.setColorAt(1,QColor(0,0,0,0));p.setPen(Qt.PenStyle.NoPen);p.setBrush(gradient);p.drawEllipse(QRectF(a['x']-radius,a['y']+1-radius,radius*2,radius*2));p.restore()
            p.drawImage(QRectF(a['x']+(f['crop'][0]-f['foot'][0])*s,a['y']+(f['crop'][1]-f['foot'][1])*s,f['crop'][2]*s,f['crop'][3]*s),self.data.images[f['file']])
        p.setFont(QFont('Arial',12));p.setPen(QColor('#b3a9c3'));p.drawText(self.rect().adjusted(12,0,-20,-14),int(Qt.AlignmentFlag.AlignRight|Qt.AlignmentFlag.AlignBottom), 'WALL·E model: Juliestrator (CC BY 4.0)');p.end()
