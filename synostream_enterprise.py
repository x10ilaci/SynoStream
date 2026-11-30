"""Approved, pre-rendered Enterprise frames. No runtime 3D or added motion."""
from dataclasses import dataclass
import json
import math
from pathlib import Path,PurePosixPath
from threading import Event
from PyQt6.QtCore import QObject,QRunnable,QThreadPool,pyqtSignal,pyqtSlot,Qt,QRectF
from PyQt6.QtGui import QImage,QImageReader,QPainter,QColor,QFontDatabase,QFontMetrics
from PyQt6.QtWidgets import QWidget

DIRECTORY=Path(__file__).resolve().parent/'assets/enterprise'
MAX_DECODED_BYTES=32*1024*1024

@dataclass(frozen=True)
class EnterpriseData:
    frames: tuple
    images: dict
    credit: str
    decoded_bytes: int

def load_animation(directory,cancel=None):
    directory=Path(directory);cancel=cancel or Event()
    metadata=json.loads((directory/'animation.json').read_text(encoding='utf-8-sig'))
    if any(metadata.get(k)!=v for k,v in [('fps',24),('duration',10),('width',960),('height',540)]):
        raise ValueError('Invalid Enterprise timing or logical canvas')
    frames=metadata.get('frames');credit=metadata.get('credit')
    if not isinstance(frames,list) or len(frames)!=240 or not isinstance(credit,str) or not credit.strip() or len(credit)>1000:
        raise ValueError('Invalid Enterprise frames or credit')
    images={};decoded=0
    for frame in frames:
        if cancel.is_set():return None
        if frame is None:continue
        if not isinstance(frame,dict):raise ValueError('Invalid Enterprise frame')
        name=frame.get('file');path=PurePosixPath(name) if isinstance(name,str) else None
        if path is None or path.is_absolute() or path.parts[:1]!=('frames',) or '..' in path.parts or '\\' in name or path.suffix!='.png':
            raise ValueError('Invalid Enterprise resource path')
        if any(type(frame.get(k)) is not int for k in ('x','y','w','h')) or not (0<=frame['x']<960 and 0<=frame['y']<540 and 0<frame['w']<=960-frame['x'] and 0<frame['h']<=540-frame['y']):
            raise ValueError('Invalid Enterprise frame bounds')
        if name not in images:
            reader=QImageReader(str(directory/name));size=reader.size()
            if (size.width(),size.height())!=(frame['w'],frame['h']):raise ValueError('Enterprise image dimensions differ')
            if decoded+size.width()*size.height()*4>MAX_DECODED_BYTES:raise ValueError('Enterprise frame cache budget exceeded')
            image=reader.read()
            if image.isNull() or not image.hasAlphaChannel():raise ValueError('Enterprise image missing or not transparent')
            image=image.convertToFormat(QImage.Format.Format_ARGB32_Premultiplied);image.setDevicePixelRatio(1.)
            decoded+=image.sizeInBytes()
            if decoded>MAX_DECODED_BYTES:raise ValueError('Enterprise frame cache budget exceeded')
            images[name]=image
        elif (images[name].width(),images[name].height())!=(frame['w'],frame['h']):
            raise ValueError('Inconsistent Enterprise image dimensions')
    if cancel.is_set():return None
    return EnterpriseData(tuple(frames),images,credit,decoded)

class _Signals(QObject):
    done=pyqtSignal(object,str)

class _Prepare(QRunnable):
    def __init__(self,directory,cancel):
        super().__init__();self.directory=directory;self.cancel=cancel;self.signals=_Signals()
    def run(self):
        try:
            data=load_animation(self.directory,self.cancel)
            if data is not None and not self.cancel.is_set():self.signals.done.emit(data,'')
        except Exception as error:
            if not self.cancel.is_set():self.signals.done.emit(None,str(error))

class EnterpriseStore(QObject):
    changed=pyqtSignal()
    def __init__(self,parent=None,directory=DIRECTORY):
        super().__init__(parent);self.directory=directory;self.data=None;self.error='';self.loading=False;self.closed=False;self.cancel=Event();self.job=None
    def prepare(self):
        if self.closed or self.loading or self.data is not None or self.error:return
        self.loading=True;self.job=_Prepare(self.directory,self.cancel);self.job.signals.done.connect(self._prepared)
        QThreadPool.globalInstance().start(self.job)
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


def frame_index(seconds):
    return math.floor(seconds*24) if math.isfinite(seconds) and 0<=seconds<10 else None

def canvas_rect(width,height):
    scale=max(0.,min(width/960,height/540))
    return QRectF((width-960*scale)/2,(height-540*scale)/2,960*scale,540*scale)

def frame_rect(frame,width,height):
    canvas=canvas_rect(width,height);scale=canvas.width()/960
    return QRectF(canvas.x()+frame['x']*scale,canvas.y()+frame['y']*scale,frame['w']*scale,frame['h']*scale)

class EnterpriseOverlay(QWidget):
    def __init__(self,parent,data):
        super().__init__(parent);self.data=data;self.seconds=0.
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus);self.hide()
    def paintEvent(self,event):
        index=frame_index(self.seconds)
        if index is None:return
        painter=QPainter(self);painter.setClipRect(self.rect())
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        frame=self.data.frames[index]
        if frame is not None:painter.drawImage(frame_rect(frame,self.width(),self.height()),self.data.images[frame['file']])
        canvas=canvas_rect(self.width(),self.height())
        font=QFontDatabase.systemFont(QFontDatabase.SystemFont.GeneralFont);font.setPixelSize(12)
        painter.setFont(font);painter.setPen(QColor('#a49bb1'))
        area=canvas.adjusted(16,0,-16,-12)
        if area.width()>0 and area.height()>0:
            flags=Qt.AlignmentFlag.AlignRight|Qt.AlignmentFlag.AlignBottom|Qt.TextFlag.TextWordWrap
            metrics=QFontMetrics(font);needed=metrics.boundingRect(area.toRect(),int(flags),self.data.credit).height()
            area.setTop(max(area.top(),area.bottom()-needed))
            bounds=QRectF(metrics.boundingRect(area.toRect(),int(flags),self.data.credit)).adjusted(-4,-2,4,2)
            painter.setPen(Qt.PenStyle.NoPen);painter.setBrush(QColor(20,19,23,215))
            painter.drawRoundedRect(bounds,3,3);painter.setPen(QColor('#a49bb1'))
            painter.drawText(area,int(flags),self.data.credit)
        painter.end()
