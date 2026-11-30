"""One original static image, suspended from its own web tip. No movie decoder."""
from dataclasses import dataclass
import math
from pathlib import Path
from PyQt6.QtCore import Qt,QPointF,QRectF
from PyQt6.QtGui import QPainter,QColor,QPen,QImageReader,QPixmap
from PyQt6.QtWidgets import QWidget

ASSET = Path(__file__).resolve().parent/'assets/spiderman-clean.png'
WEB_TIP = (259.5,0.)
SOURCE_SIZE = (476,812)
BODY_HEIGHT = 633.

@dataclass(frozen=True)
class SpiderLayout:
    x: float
    rest_y: float
    scale: float

def layout(width,height,posters=()):
    if width<40 or height<60:return None
    angle=math.radians(3)
    body_height=min(180.,max(150.,height*.30))
    scale=min(body_height/BODY_HEIGHT,(height-20)/(812+260*math.sin(angle)),
              (width-20)/(476+2*812*math.sin(angle)))
    # Keep the entire swinging image within the viewport, including its web.
    margin=(260+812*math.sin(angle))*scale+8
    xs=[]
    for left in posters:
        for right in posters:
            if left.right()<right.left() and abs(left.center().y()-right.center().y())<min(left.height(),right.height())*.25:
                gap=QRectF(left.right(),max(left.top(),right.top()),right.left()-left.right(),
                           min(left.bottom(),right.bottom())-max(left.top(),right.top()))
                if gap.height()>0 and not any(other is not left and other is not right and QRectF(other).intersects(gap) for other in posters):
                    xs.append((left.right()+right.left())/2)
    viable=[x for x in xs if margin<=x<=width-margin]
    x=min(viable,key=lambda x:abs(x-width/2)) if viable else width/2
    rest=max(8.,min(height*.18,height-8-(812+260*math.sin(angle))*scale))
    return SpiderLayout(x,rest,scale)

def pose(seconds,geometry):
    """World-space web tip and whole-image angle, or None outside the scene."""
    if geometry is None or seconds<0 or seconds>=10:return None
    start=-SOURCE_SIZE[1]*geometry.scale-2
    if seconds<2:
        u=seconds/2;y=start+(geometry.rest_y-start)*(1-(1-u)**3);angle=0.
    elif seconds<8:
        u=seconds-2
        def smooth(v):v=min(1.,max(0.,v));return v*v*(3-2*v)
        angle=3*math.sin(u*math.pi/2)*smooth(u/.6)*smooth((6-u)/.6)
        y=geometry.rest_y
    else:
        u=(seconds-8)/2;y=geometry.rest_y+(start-geometry.rest_y)*u*u;angle=0.
    return geometry.x,y,angle

class SpiderOverlay(QWidget):
    def __init__(self,parent,geometry):
        super().__init__(parent);self.scene_layout=geometry;self.seconds=0.
        # Load the cleaned static RGBA sprite once.
        self.image=QPixmap.fromImage(QImageReader(str(ASSET)).read())
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus);self.hide()
    def paintEvent(self,event):
        point=pose(self.seconds,self.scene_layout)
        if point is None or self.image.isNull():return
        x,y,angle=point;p=QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        p.setClipRect(self.rect())
        if y>0:
            pen=QPen(QColor('#b8c3c2'),max(.85,5*self.scene_layout.scale))
            pen.setCapStyle(Qt.PenCapStyle.RoundCap);p.setPen(pen)
            # Slight overlap with the source web tip prevents an antialiasing gap.
            p.drawLine(QPointF(x,0),QPointF(x,y+.5))
        p.translate(x,y);p.rotate(angle);p.scale(self.scene_layout.scale,self.scene_layout.scale)
        p.drawPixmap(QRectF(-WEB_TIP[0],-WEB_TIP[1],*SOURCE_SIZE),self.image,QRectF(self.image.rect()))
        p.end()

