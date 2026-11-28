"""Decorative, input-transparent poster overlay. No media or playback writes."""
import ctypes
import json
import math
import os
from pathlib import Path
import random
import time
import weakref
from PyQt6.QtCore import QObject,QEvent,QTimer,Qt,QRect,QPoint,QAbstractNativeEventFilter
from PyQt6.QtGui import QPainter,QColor,QPen,QPolygonF,QPixmap,QKeyEvent
from PyQt6.QtCore import QPointF,QRectF
from PyQt6.QtWidgets import QApplication,QWidget,QDialog,QLineEdit,QTextEdit,QPlainTextEdit,QToolTip
from synostream_poster_worker_state import IdleGate,pose,travel

class LetterChord:
    """Recognize simultaneous letters without typing the chord into focused editors."""
    KEYS=frozenset((Qt.Key.Key_L,Qt.Key.Key_E,Qt.Key.Key_G,Qt.Key.Key_O))
    def __init__(self,activate):
        self.activate=activate;self.held=set();self.pending=[];self.fired=False;self.blocked=False;self.replaying=False
    def flush(self):
        pending,self.pending=self.pending,[];self.replaying=True
        try:
            for target,event in pending:
                widget=target()
                if widget is not None:
                    try:QApplication.instance().sendEvent(widget,event)
                    except RuntimeError:pass # The original receiver may already be destroyed.
        finally:self.replaying=False
    def reset(self,replay=True):
        if replay:self.flush()
        else:self.pending.clear()
        self.held.clear();self.fired=False;self.blocked=False
    def filter(self,watched,event,eligible):
        kind=event.type();key=event.key()
        if kind==QEvent.Type.ShortcutOverride:
            if key in self.KEYS and (self.fired or eligible and event.modifiers()==Qt.KeyboardModifier.NoModifier):event.accept();return True
            return False
        if key not in self.KEYS or event.modifiers()!=Qt.KeyboardModifier.NoModifier and not self.fired or not eligible:
            self.reset();return False
        if kind==QEvent.Type.KeyRelease:
            consumed=self.fired
            if not consumed and self.pending:self.flush();self.blocked=True
            if not event.isAutoRepeat():self.held.discard(key)
            if not self.held:self.fired=False;self.blocked=False
            return consumed
        self.held.add(key)
        if self.fired:return True
        if event.isAutoRepeat():self.flush();self.blocked=True;return False
        if self.blocked:return False
        self.pending.append((weakref.ref(watched),QKeyEvent(kind,key,event.modifiers(),event.text(),False,event.count())))
        if self.held==self.KEYS:
            self.pending.clear();self.fired=True;self.activate()
        return True

def windows_input():
    """Read global idle age only at the deadline / during the scene, never poll idle."""
    if os.name!='nt' or QApplication.instance().platformName()=='offscreen':return None
    from ctypes import wintypes
    class LastInput(ctypes.Structure):_fields_=[('cbSize',wintypes.UINT),('dwTime',wintypes.DWORD)]
    value=LastInput();value.cbSize=ctypes.sizeof(value)
    if not ctypes.windll.user32.GetLastInputInfo(ctypes.byref(value)):return None
    tick=ctypes.windll.kernel32.GetTickCount;tick.restype=wintypes.DWORD
    return ((tick()-value.dwTime)&0xffffffff)/1000.,value.dwTime

class WorkerOverlay(QWidget):
    def __init__(self,parent,art):
        super().__init__(parent);self.art=art;self.seconds=0.;self.poster=QRect();self.side=1
        self.sheet=QPixmap(str(Path(__file__).resolve().parent/'assets'/art['sheet']))
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus);self.hide()
    def paintEvent(self,event):
        p=QPainter(self);p.setRenderHint(QPainter.RenderHint.Antialiasing);p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        r=self.poster;t=self.seconds;s=r.height()*.34/90;state=pose(t)
        if 2<=t<7:
            fold=18*s*(1. if t<6.4 else max(0.,(7-t)/.6))
            corner=r.left() if self.side==1 else r.right()
            p.setPen(QPen(QColor('#a99f8b'),.7));p.setBrush(QColor('#eee5ca'))
            p.drawPolygon(QPolygonF([QPointF(corner,r.bottom()-fold),QPointF(corner+fold*self.side,r.bottom()),QPointF(corner,r.bottom())]))
            if state['roller']:
                p.setPen(QPen(QColor(255,247,213,90),3*s))
                a=math.radians(state['arm']);x=travel(t,self.width(),r.left(),s,r.right(),self.side)+(19-30*math.sin(a)+14)*s*self.side;y=r.bottom()+(-55+30*math.cos(a)-18)*s
                p.drawLine(QPointF(x,y-12*s),QPointF(x,y+12*s))
        x=travel(t,self.width(),r.left(),s,r.right(),self.side);y=r.bottom()-state['bob']*s
        p.translate(x,y);p.scale(s*(self.side if 2<=t<8 else state['direction']),s)
        p.setPen(Qt.PenStyle.NoPen);p.setBrush(QColor(0,0,0,65));p.drawEllipse(QRect(-25,-3,50,7))
        for name in ('left_leg','right_leg','left_arm','body','head','right_arm'):
            part=self.art['parts'][name];p.save();p.translate(*part['pivot'])
            angle={'left_leg':state['stride'],'right_leg':-state['stride'],'left_arm':state['other_arm'],'right_arm':state['arm'],'head':state['head']}.get(name,0)
            p.rotate(angle)
            p.drawPixmap(QRectF(*part['dest']),self.sheet,QRectF(*part['source']))
            p.restore()
        # Small flat smoothing trowel, attached to the working C-shaped hand.
        a=math.radians(state['arm'])
        hx=19-30*math.sin(a);hy=-55+30*math.cos(a)
        p.setPen(QPen(QColor('#353d46'),4));p.drawLine(QPointF(hx,hy),QPointF(hx+7,hy-10))
        p.setPen(QPen(QColor('#edf2f2'),.7));p.setBrush(QColor('#9ba9b0'));p.drawPolygon(QPolygonF([QPointF(hx+1,hy-18),QPointF(hx+17,hy-22),QPointF(hx+20,hy-12),QPointF(hx+4,hy-8)]))
        p.end()

class SessionEvents(QAbstractNativeEventFilter):
    def __init__(self,controller):super().__init__();self.owner=weakref.ref(controller);self.hwnd=None
    def register(self,window):
        if os.name!='nt':return
        from ctypes import wintypes
        api=ctypes.windll.wtsapi32;api.WTSRegisterSessionNotification.argtypes=[wintypes.HWND,wintypes.DWORD]
        self.hwnd=int(window.winId())
        if not api.WTSRegisterSessionNotification(self.hwnd,0):self.hwnd=None
    def nativeEventFilter(self,kind,message):
        if os.name=='nt' and self.hwnd:
            from ctypes import wintypes
            msg=ctypes.cast(int(message),ctypes.POINTER(wintypes.MSG)).contents
            owner=self.owner()
            if owner and msg.message==0x02b1 and msg.wParam in (7,8):
                owner.locked=msg.wParam==7;owner.activity();owner.defer()
        return False,0
    def close(self):
        if self.hwnd:
            from ctypes import wintypes
            api=ctypes.windll.wtsapi32;api.WTSUnRegisterSessionNotification.argtypes=[wintypes.HWND]
            api.WTSUnRegisterSessionNotification(self.hwnd);self.hwnd=None

class PosterWorkerController(QObject):
    def __init__(self,window,is_movie,playing,clock=time.monotonic):
        super().__init__(window);self.owner=weakref.ref(window);self.is_movie=is_movie;self.playing=playing
        self.last_mouse=None;self.clock=clock;self.gate=IdleGate(clock);self.locked=False;self.target=None;self.overlay=None;self.page=None;self.closed=False
        self.letters=LetterChord(self.preview)
        self.code='';self.code_at=0.;self.manual_scene=False
        self.idle=QTimer(self);self.idle.setSingleShot(True);self.idle.timeout.connect(self.maybe_start)
        self.check=QTimer(self);self.check.setSingleShot(True);self.check.timeout.connect(self.sync)
        self.frames=QTimer(self);self.frames.setInterval(33);self.frames.timeout.connect(self.frame)
        self.art=json.loads((Path(__file__).resolve().parent/'assets/poster_worker.json').read_text(encoding='utf-8'))
        self.native=SessionEvents(self);app=QApplication.instance();app.installEventFilter(self);app.installNativeEventFilter(self.native)
        self.native.register(window);app.applicationStateChanged.connect(self.state_changed)
        window.stack.currentChanged.connect(self.activity);window.destroyed.connect(self.dispose)
        self.defer()
    def eligible(self):
        w=self.owner();app=QApplication.instance()
        if not w or self.closed or self.locked or not w.isVisible() or w.isMinimized() or getattr(w,'is_closing',False):return False
        if app.applicationState()!=Qt.ApplicationState.ApplicationActive or app.activeWindow() is not w:return False
        if os.name=='nt' and app.platformName()!='offscreen':
            from ctypes import wintypes
            foreground=ctypes.windll.user32.GetForegroundWindow;foreground.restype=wintypes.HWND
            if foreground()!=int(w.winId()):return False
        if app.activeModalWidget() or app.activePopupWidget() or self.playing():return False
        if any(isinstance(v,QDialog) and v.isVisible() for v in app.topLevelWidgets()):return False
        page=w.library_pages.get(w.current_library_key)
        return page is not None and w.stack.currentWidget() is page and page.isVisible() and page.isEnabled()
    def state_changed(self,*args):self.code='';self.letters.reset();self.activity();self.defer()
    def defer(self):
        if not self.closed and not self.check.isActive():self.check.start(0)
    def activity(self,*args):
        if self.closed:return
        self.gate.activity();self.stop_scene();self.arm()
    def arm(self):
        self.idle.stop()
        if self.gate.allowed and not self.gate.running and not self.closed:
            self.idle.start(max(1,int((self.gate.deadline-self.clock())*1000)))
    def sync(self):
        if self.closed:return
        allowed=self.eligible();self.gate.environment(allowed)
        w=self.owner();page=w.library_pages.get(w.current_library_key) if w else None
        if page is not self.page:
            if self.page is not None:
                for bar in (self.page.scroll.verticalScrollBar(),self.page.scroll.horizontalScrollBar()):
                    try:bar.valueChanged.disconnect(self.activity)
                    except (TypeError,RuntimeError):pass
            self.page=page
            if page is not None:
                for bar in (page.scroll.verticalScrollBar(),page.scroll.horizontalScrollBar()):bar.valueChanged.connect(self.activity)
            self.activity()
        if not allowed:self.stop_scene()
        self.arm()
    def candidates(self,partial=False):
        if self.page is None:return []
        vp=self.page.scroll.viewport();result=[]
        for record in tuple(self.page._visible_records):
            card=record.widget
            if card is None or not card.isVisible() or not self.is_movie(record.item) or not record.item.get('poster'):continue
            label=card.poster_label
            if label.property("synostream_real_poster") is not True or label.pixmap() is None or label.pixmap().isNull():continue
            rect=QRect(label.mapTo(vp,QPoint()),label.size())
            if partial:rect=rect.intersected(vp.rect())
            if rect.width()<70 or rect.height()<100 or not vp.rect().contains(rect):continue
            margin=40*rect.height()*.34/90
            if rect.left()<margin and vp.width()-rect.right()<margin:continue
            hit=vp.childAt(rect.center())
            if hit is None or (hit is not label and not label.isAncestorOf(hit)):continue
            result.append((label,rect,str(card.item.get('file_path','')),label.pixmap().cacheKey()))
        return result
    def maybe_start(self,preview=False):
        self.sync()
        if not self.gate.allowed:return False
        os_input=windows_input()
        if not preview and os_input is not None and os_input[0]<self.gate.DELAY:
            self.gate.deadline=self.clock()+self.gate.DELAY-os_input[0];self.arm();return False
        choices=self.candidates(preview)
        if not choices:
            self.gate.activity();self.arm()
            if preview:
                w=self.owner();QToolTip.showText(w.mapToGlobal(w.rect().center()),'A próbához nyiss meg egy filmes plakátnézetet, ahol látszik legalább egy borító.',w)
            return False
        if not (self.gate.preview() if preview else self.gate.start()):self.arm();return False
        self.manual_scene=bool(preview)
        label,rect,identity,key=random.choice(choices);self.target=(weakref.ref(label),QRect(rect),identity,key)
        self.overlay=WorkerOverlay(self.page.scroll.viewport(),self.art);self.overlay.setGeometry(self.page.scroll.viewport().rect());self.overlay.poster=QRect(rect);self.overlay.side=1 if rect.left()>=40*rect.height()*.34/90 else -1
        self.scene_input=os_input[1] if os_input else None;self.pending_input=None;self.started=self.clock();self.overlay.show();self.overlay.raise_();self.idle.stop();self.frames.start();self.frame();return True
    def preview(self):
        if not self.eligible():return False
        if self.gate.running and self.overlay is not None:
            self.started=self.clock();self.overlay.seconds=0
            current=windows_input();self.scene_input=current[1] if current else None;self.pending_input=None
            self.frame();return self.overlay is not None
        self.gate.activity();self.stop_scene()
        return self.maybe_start(True)
    def frame(self):
        if self.closed:return
        valid=False
        if self.eligible() and self.target and self.page:
            label=self.target[0]()
            for candidate,rect,identity,key in self.candidates(self.manual_scene):
                if candidate is label and (rect,identity,key)==self.target[1:]:valid=True;break
        os_input=windows_input()
        if os_input is not None and self.scene_input is not None and os_input[1]!=self.scene_input:
            # Windows updates LastInputInfo before Qt dispatches the matching key-up.
            # Let those queued events reconcile the shortcut stamp; outside-client
            # input still cancels after this brief event-dispatch allowance.
            if self.pending_input is None:self.pending_input=self.clock()
            elif self.clock()-self.pending_input>=.075:valid=False
        else:self.pending_input=None
        t=self.clock()-getattr(self,'started',self.clock())
        if not valid or t>=self.gate.DURATION:
            self.gate.finish();self.stop_scene();self.sync();return
        self.overlay.seconds=t;self.overlay.update()
    def stop_scene(self):
        self.frames.stop()
        if self.overlay is not None:self.overlay.hide();self.overlay.deleteLater();self.overlay=None
        self.target=None
    def eventFilter(self,watched,event):
        if self.closed:return False
        if self.letters.replaying:return False
        kind=event.type();w=self.owner()
        if kind==QEvent.Type.KeyPress and not event.isAutoRepeat() and self.eligible() and event.modifiers()==Qt.KeyboardModifier.NoModifier:
            editors=(QLineEdit,QTextEdit,QPlainTextEdit)
            editing=isinstance(watched,editors) or isinstance(QApplication.instance().focusWidget(),editors)
            if not editing and not self.letters.fired:
                value=chr(event.key()) if event.key() in LetterChord.KEYS else ''
                if self.clock()-self.code_at>1.5:self.code=''
                self.code=(self.code+value) if value and 'LEGO'.startswith(self.code+value) else ('L' if value=='L' else '')
                self.code_at=self.clock()
                if self.code=='LEGO':
                    self.code='';self.letters.pending.clear();self.letters.held.add(event.key());self.letters.fired=True
                    self.preview();event.accept();return True
            elif editing:self.code=''
        if kind in (QEvent.Type.KeyPress,QEvent.Type.KeyRelease,QEvent.Type.ShortcutOverride):
            if kind==QEvent.Type.KeyPress and not event.isAutoRepeat() and not self.letters.fired:self.activity()
            if self.letters.filter(watched,event,self.eligible()):
                current=windows_input()
                if current is not None:self.scene_input=current[1]
                self.pending_input=None
                event.accept();return True
        elif kind==QEvent.Type.FocusOut:self.code='';self.letters.reset()
        if kind in (QEvent.Type.MouseMove,QEvent.Type.MouseButtonPress,QEvent.Type.MouseButtonRelease,QEvent.Type.Wheel,QEvent.Type.KeyPress,QEvent.Type.KeyRelease,QEvent.Type.Shortcut,QEvent.Type.ShortcutOverride,QEvent.Type.TouchBegin,QEvent.Type.TouchUpdate,QEvent.Type.TouchEnd):
            if kind!=QEvent.Type.MouseMove or event.globalPosition().toPoint()!=self.last_mouse:
                if kind==QEvent.Type.MouseMove:self.last_mouse=event.globalPosition().toPoint()
                if kind not in (QEvent.Type.KeyPress,QEvent.Type.KeyRelease,QEvent.Type.ShortcutOverride):self.code=''
                self.letters.reset()
                self.activity()
                self.defer()
        elif kind in (QEvent.Type.Close,QEvent.Type.DeferredDelete) and watched is w:self.dispose()
        elif kind in (QEvent.Type.Show,QEvent.Type.Hide,QEvent.Type.WindowActivate,QEvent.Type.WindowDeactivate,QEvent.Type.WindowStateChange,QEvent.Type.ApplicationStateChange):
            if watched is w or isinstance(watched,QDialog):self.state_changed()
        elif kind in (QEvent.Type.Resize,QEvent.Type.Move) and (watched is w or self.page is not None and watched is self.page.scroll.viewport()):
            if watched is w or self.gate.running:self.activity()
            self.defer()
        elif kind==QEvent.Type.MetaCall:self.defer() # Observe queued UI/worker transitions without a polling timer.
        return False
    def dispose(self,*args):
        if self.closed:return
        self.closed=True;self.letters.reset(False);self.gate.dispose();self.idle.stop();self.check.stop();self.stop_scene();self.native.close()
        app=QApplication.instance()
        if app:
            app.removeEventFilter(self);app.removeNativeEventFilter(self.native)
            try:app.applicationStateChanged.disconnect(self.state_changed)
            except (TypeError,RuntimeError):pass
        if self.page is not None:
            for bar in (self.page.scroll.verticalScrollBar(),self.page.scroll.horizontalScrollBar()):
                try:bar.valueChanged.disconnect(self.activity)
                except (TypeError,RuntimeError):pass
        w=self.owner()
        if w:
            try:w.stack.currentChanged.disconnect(self.activity)
            except (TypeError,RuntimeError):pass
        self.page=None
