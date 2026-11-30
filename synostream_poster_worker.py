"""Decorative, input-transparent poster overlay. No media or playback writes."""
import ctypes
import json
import math
import os
from pathlib import Path
import random
import time
import weakref
from collections import OrderedDict
from PyQt6.QtCore import QObject,QEvent,QTimer,Qt,QRect,QPoint,QAbstractNativeEventFilter,pyqtSignal
from PyQt6.QtGui import QPainter,QColor,QPen,QPolygonF,QPixmap,QKeyEvent
from PyQt6.QtCore import QPointF,QRectF
from PyQt6.QtWidgets import QApplication,QWidget,QDialog,QLineEdit,QTextEdit,QPlainTextEdit,QToolTip
from synostream_poster_worker_state import IdleGate
from synostream_worker_3d import actor_x,frame_plan
from synostream_spider import SpiderOverlay,layout as spider_layout
from synostream_enterprise import EnterpriseOverlay,EnterpriseStore
from synostream_walle import WalleStore,WalleOverlay,ButtonSnapshot,target_geometry

class LetterChord:
    """Recognize simultaneous or rolling overlapping letters without typing the chord."""
    KEYS=frozenset((Qt.Key.Key_L,Qt.Key.Key_E,Qt.Key.Key_G,Qt.Key.Key_O))
    def __init__(self,activate,keys=None,alternatives=()):
        self.activate=activate;self.actions=((frozenset(keys or self.KEYS),activate),)+tuple((frozenset(k),fn) for k,fn in alternatives);self.keys=frozenset().union(*(k for k,fn in self.actions));self.held=set();self.seen=set();self.began=0.;self.pending=[];self.fired=False;self.blocked=False;self.replaying=False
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
        self.held.clear();self.seen.clear();self.began=0.;self.fired=False;self.blocked=False
    def filter(self,watched,event,eligible):
        kind=event.type();key=event.key()
        if kind==QEvent.Type.ShortcutOverride:
            if key in self.keys and (self.fired or eligible and event.modifiers()==Qt.KeyboardModifier.NoModifier):event.accept();return True
            return False
        if key not in self.keys or event.modifiers()!=Qt.KeyboardModifier.NoModifier and not self.fired or not eligible:
            self.reset();return False
        if kind==QEvent.Type.KeyRelease:
            consumed=self.fired
            if not event.isAutoRepeat():self.held.discard(key)
            if not consumed and self.pending:
                if self.held and len(self.seen)>1 and time.monotonic()-self.began<=1.5:
                    self.pending.append((weakref.ref(watched),QKeyEvent(kind,key,event.modifiers(),event.text(),False,event.count())))
                    return True
                self.flush();self.blocked=bool(self.held)
            if not self.held:self.fired=False;self.blocked=False;self.seen.clear();self.began=0.
            return consumed
        if not self.held:self.began=time.monotonic();self.seen.clear()
        self.held.add(key)
        if self.fired:return True
        if event.isAutoRepeat():self.flush();self.blocked=True;return False
        if self.blocked:return False
        if self.pending and time.monotonic()-self.began>1.5:
            self.flush();self.blocked=True;return False
        self.seen.add(key)
        self.pending.append((weakref.ref(watched),QKeyEvent(kind,key,event.modifiers(),event.text(),False,event.count())))
        action=next((fn for keys,fn in self.actions if self.seen==keys),None)
        if action is not None:
            self.pending.clear();self.fired=True;action()
        return True

class HeldWalleChord:
    KEYS=frozenset((Qt.Key.Key_W,Qt.Key.Key_L,Qt.Key.Key_E))
    def __init__(self,activate):self.activate=activate;self.reset()
    def reset(self):self.held=set();self.fired=False;self.blocked=False
    def filter(self,event,eligible):
        key=event.key();kind=event.type()
        if key not in self.KEYS:return False
        if kind==QEvent.Type.ShortcutOverride:
            if not eligible and not self.held:self.blocked=True
            if self.fired:event.accept();return True
            return False
        if event.isAutoRepeat():return self.fired
        if kind==QEvent.Type.KeyRelease:
            consumed=self.fired;self.held.discard(key)
            if not self.held:self.reset()
            return consumed
        if not self.held:self.blocked=self.blocked or not eligible
        elif not eligible and not self.fired:self.blocked=True
        self.held.add(key)
        if self.fired:return True
        if not self.blocked and self.held==self.KEYS:
            self.fired=True;self.activate();return True
        return False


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
        super().__init__(parent);self.art=art;self.seconds=0.;self.poster=QRect();self.side=1;self.manual=False;self.cache=OrderedDict()
        self.directory=Path(__file__).resolve().parent/'assets/worker3d'
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus);self.hide()
    def image(self,clip,index):
        key=(clip,index)
        if key not in self.cache:
            self.cache[key]=QPixmap(str(self.directory/clip/f'{index:03}.png'))
            if len(self.cache)>16:self.cache.popitem(last=False)
        self.cache.move_to_end(key);return self.cache[key]
    def paintEvent(self,event):
        p=QPainter(self);p.setRenderHint(QPainter.RenderHint.Antialiasing);p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        r=self.poster;t=self.seconds;scale=r.height()*self.art.get('height_ratio',.34)/90
        if 2.3<=t<7:
            fold=18*scale*min(1.,max(0.,(7-t)/.6));corner=r.left() if self.side==1 else r.right()
            p.setPen(QPen(QColor('#a99f8b'),.7));p.setBrush(QColor('#eee5ca'))
            p.drawPolygon(QPolygonF([QPointF(corner,r.bottom()-fold),QPointF(corner+fold*self.side,r.bottom()),QPointF(corner,r.bottom())]))
        entry=20 if self.manual else -70
        x=actor_x(t,r.left(),scale,r.right(),self.side,entry)
        clip,index=frame_plan(t,r.left(),scale,r.right(),self.side,self.art['clips'],entry);image=self.image(clip,index)
        p.translate(x,r.bottom());p.scale(scale,scale)
        p.setPen(Qt.PenStyle.NoPen);p.setBrush(QColor(0,0,0,55));p.drawEllipse(QRectF(-23,-2,46,5))
        unit=self.art['pixels_per_unit'];ax,ay=self.art['anchor'];w,h=self.art['size']
        p.drawPixmap(QRectF(-ax/unit,-ay/unit,w/unit,h/unit),image,QRectF(image.rect()))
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
                owner.locked=msg.wParam==7;owner.state_changed()
        return False,0
    def close(self):
        if self.hwnd:
            from ctypes import wintypes
            api=ctypes.windll.wtsapi32;api.WTSUnRegisterSessionNotification.argtypes=[wintypes.HWND]
            api.WTSUnRegisterSessionNotification(self.hwnd);self.hwnd=None

class PosterWorkerController(QObject):
    scene_changed=pyqtSignal(bool)
    def __init__(self,window,is_movie,playing,clock=time.monotonic):
        super().__init__(window);self.owner=weakref.ref(window);self.is_movie=is_movie;self.playing=playing
        self.last_mouse=None;self.clock=clock;self.gate=IdleGate(clock,repeat=False);self.locked=False;self.target=None;self.overlay=None;self.page=None;self.closed=False;self.scene=None;self.pending_scene=None;self.pending_page=None
        self.letters=LetterChord(self.preview)
        self.spider_letters=LetterChord(lambda:self.preview("spider"),{Qt.Key.Key_S,Qt.Key.Key_P,Qt.Key.Key_D,Qt.Key.Key_R},
            [({Qt.Key.Key_S,Qt.Key.Key_T,Qt.Key.Key_R},lambda:self.preview("enterprise"))])
        self.walle_letters=HeldWalleChord(lambda:self.preview('walle'));self.walle=None
        self.code='';self.code_at=0.;self.manual_scene=False;self.key_event_handler=None
        self.idle=QTimer(self);self.idle.setSingleShot(True);self.idle.timeout.connect(self.maybe_start)
        self.check=QTimer(self);self.check.setSingleShot(True);self.check.timeout.connect(self.sync)
        self.frames=QTimer(self);self.frames.setInterval(33);self.frames.timeout.connect(self.frame)
        self.art=json.loads((Path(__file__).resolve().parent/'assets/poster_worker.json').read_text(encoding='utf-8'))
        self.native=SessionEvents(self);app=QApplication.instance();app.installEventFilter(self);app.installNativeEventFilter(self.native)
        self.native.register(window);app.applicationStateChanged.connect(self.state_changed)
        window.stack.currentChanged.connect(self.activity);window.destroyed.connect(self.dispose)
        self.enterprise=EnterpriseStore(self);self.enterprise.changed.connect(self.enterprise_ready)
        self.walle=WalleStore(self,dpr=window.devicePixelRatioF());self.walle.changed.connect(self.walle_ready)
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
    def state_changed(self,*args):
        self.code='';self.letters.reset();self.spider_letters.reset();self.walle_letters.reset();self.gate.environment(False);self.stop_scene();self.defer()
    def defer(self):
        if not self.closed and not self.check.isActive():self.check.start(0)
    def activity(self,*args):
        if self.closed:return
        self.gate.activity();self.stop_scene();self.arm()
    def arm(self):
        self.idle.stop()
        if self.gate.waiting and not self.closed and self.pending_scene is None:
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
            if card is None or not vp.isAncestorOf(card) or not card.isVisibleTo(vp) or not self.is_movie(record.item) or not record.item.get('poster'):continue
            label=card.poster_label
            if label.property("synostream_real_poster") is not True or label.pixmap() is None or label.pixmap().isNull():continue
            rect=QRect(label.mapTo(vp,QPoint()),label.size())
            if partial:rect=rect.intersected(vp.rect())
            if rect.width()<70 or rect.height()<100 or not vp.rect().contains(rect):continue
            margin=40*rect.height()*self.art.get('height_ratio',.34)/90
            if rect.left()<margin and vp.width()-rect.right()<margin:continue
            hit=vp.childAt(rect.center())
            if hit is None or (hit is not label and not label.isAncestorOf(hit)):continue
            result.append((label,rect,str(card.item.get('file_path','')),label.pixmap().cacheKey()))
        return result
    def movie_rects(self):
        if self.page is None:return []
        vp=self.page.scroll.viewport();result=[]
        for record in tuple(self.page._visible_records):
            card=record.widget
            if card is None or not vp.isAncestorOf(card) or not card.isVisibleTo(vp) or not self.is_movie(record.item):continue
            label=card.poster_label;rect=QRect(label.mapTo(vp,QPoint()),label.size())
            if rect.intersects(vp.rect()):result.append(rect)
        return result
    def prepare_enterprise(self,request):
        self.pending_scene=request;self.pending_page=weakref.ref(self.page);self.idle.stop();self.enterprise.prepare()
    def enterprise_ready(self):
        if self.closed or self.pending_scene not in ('enterprise','auto_enterprise'):return
        request=self.pending_scene;page=self.pending_page() if self.pending_page else None
        self.pending_scene=None;self.pending_page=None
        if not self.eligible() or self.owner().stack.currentWidget() is not page:self.enterprise.release();return
        if self.enterprise.error:
            self.gate.activity();self.arm();return
        if request=='auto_enterprise':self.maybe_start(False,'enterprise')
        else:self.preview('enterprise')
    def walle_ready(self):
        if self.closed or self.pending_scene not in ('walle','auto_walle'):return
        request=self.pending_scene;page=self.pending_page() if self.pending_page else None
        self.pending_scene=None;self.pending_page=None
        if not self.eligible() or self.owner().stack.currentWidget() is not page:self.walle.release();return
        if self.walle.error:self.gate.activity();self.arm();return
        if request=='auto_walle':self.maybe_start(False,'walle')
        else:self.preview('walle')
    def maybe_start(self,preview=False,scene=None):
        self.sync()
        if not self.gate.allowed or not preview and not self.gate.waiting:return False
        os_input=windows_input()
        if not preview and os_input is not None and os_input[0]<self.gate.DELAY:
            self.gate.deadline=self.clock()+self.gate.DELAY-os_input[0];self.arm();return False
        choices=self.candidates()
        if preview and not choices:choices=self.candidates(True)
        rectangles=self.movie_rects()
        vp=self.page.scroll.viewport();window=self.owner()
        mapped=[QRect(vp.mapTo(window,r.topLeft()),r.size()) for r in rectangles]
        geometry=spider_layout(window.width(),window.height(),mapped) if rectangles else None
        options=['worker','spider','enterprise','walle'] if rectangles else []
        selected=(scene or 'worker') if preview or scene else random.choice(options) if options else None
        if selected=='enterprise' and rectangles and self.enterprise.data is None and not self.enterprise.error:
            self.prepare_enterprise('enterprise' if preview else 'auto_enterprise');return False
        if selected=='walle' and rectangles and self.walle.data is None and not self.walle.error:
            self.pending_scene='walle' if preview else 'auto_walle';self.pending_page=weakref.ref(self.page);self.idle.stop();self.walle.prepare();return False
        button=getattr(window,'btn_settings',None)
        target=target_geometry(button,window,self.walle.data.metadata) if selected=='walle' and self.walle.data else None
        available={'worker':bool(choices),'spider':geometry is not None,'enterprise':bool(rectangles and self.enterprise.data is not None),'walle':target is not None}
        if selected not in options or not available.get(selected,False):
            self.gate.activity();self.arm()
            if preview:
                w=self.owner();QToolTip.showText(w.mapToGlobal(w.rect().center()),'A próbához nyiss meg egy filmes plakátnézetet, ahol látszik legalább egy borító.',w)
            return False
        if not (self.gate.preview() if preview else self.gate.start()):self.arm();return False
        self.manual_scene=bool(preview);self.scene=selected
        if selected=='walle':
            snapshot=None
            try:
                snapshot=ButtonSnapshot(button,window);self.overlay=WalleOverlay(window,self.walle.data,snapshot)
                if not snapshot.hide_original():raise ValueError('Settings button disappeared')
            except Exception:
                if snapshot is not None:snapshot.restore()
                self.gate.finish();self.stop_scene();return False
        elif selected=='enterprise':
            self.overlay=EnterpriseOverlay(window,self.enterprise.data)
        elif selected=='spider':
            self.overlay=SpiderOverlay(window,geometry)
            if self.overlay.image.isNull():self.gate.finish();self.stop_scene();return False
        else:
            if preview:
                center=vp.rect().center()
                chosen=min(choices,key=lambda v:(v[1].center().x()-center.x())**2+(v[1].center().y()-center.y())**2)
            else:chosen=random.choice(choices)
            label,rect,identity,key=chosen;self.target=(weakref.ref(label),QRect(rect),identity,key)
            self.overlay=WorkerOverlay(window,self.art);self.overlay.manual=bool(preview);self.overlay.poster=QRect(vp.mapTo(window,rect.topLeft()),rect.size());self.overlay.side=1 if rect.left()>=40*rect.height()*self.art.get('height_ratio',.34)/90 else -1
        self.overlay.setGeometry(window.rect())
        self.scene_input=os_input[1] if os_input else None;self.pending_input=None;self.started=self.clock();self.scene_changed.emit(True);self.overlay.show();self.overlay.raise_();self.idle.stop();self.frames.start();self.frame();return True
    def preview(self,scene='worker'):
        if not self.eligible() or scene=='walle' and self.gate.running:return False
        if self.gate.running and self.overlay is not None and self.scene==scene:
            self.started=self.clock();self.overlay.seconds=0
            current=windows_input();self.scene_input=current[1] if current else None;self.pending_input=None
            self.frame();return self.overlay is not None
        self.gate.activity();self.stop_scene()
        return self.maybe_start(True,scene)
    def frame(self):
        if self.closed:return
        valid=False
        if self.eligible() and self.page and self.scene in ('spider','enterprise','walle'):
            w=self.owner();vp=self.page.scroll.viewport()
            valid=self.page is w.stack.currentWidget() and self.overlay.size()==w.size() and bool(self.movie_rects())
            if valid and self.scene=='walle':
                button=getattr(w,'btn_settings',None);snapshot=self.overlay.snapshot
                valid=button is snapshot.button() and button.isVisibleTo(w) and button.isEnabled() and button.graphicsEffect() is snapshot.effect and QRectF(QRect(button.mapTo(w,QPoint()),button.size()))==snapshot.rect
        elif self.eligible() and self.target and self.page:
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
        if not valid or t>=(15 if self.scene=='walle' else self.gate.DURATION):
            self.gate.finish();self.stop_scene();self.sync();return
        self.overlay.seconds=t;self.overlay.update()
    def stop_scene(self):
        had_scene=self.overlay is not None
        previous=self.scene;pending=self.pending_scene
        self.frames.stop()
        if self.overlay is not None:
            if isinstance(self.overlay,WalleOverlay):self.overlay.cleanup()
            self.overlay.hide();self.overlay.deleteLater();self.overlay=None
        self.target=None;self.scene=None;self.pending_scene=None;self.pending_page=None
        if previous=='enterprise' or pending in ('enterprise','auto_enterprise'):self.enterprise.release()
        if previous=='walle' or pending in ('walle','auto_walle'):self.walle.release()
        if had_scene:self.scene_changed.emit(False)
    def eventFilter(self,watched,event):
        if self.closed:return False
        chords=(self.letters,self.spider_letters)
        if any(chord.replaying for chord in chords):return False
        kind=event.type();w=self.owner()
        if kind in (QEvent.Type.KeyPress,QEvent.Type.KeyRelease,QEvent.Type.ShortcutOverride,QEvent.Type.FocusOut,QEvent.Type.WindowDeactivate) and self.key_event_handler is not None:
            if self.key_event_handler(watched,event):return True
        if kind in (QEvent.Type.KeyPress,QEvent.Type.KeyRelease,QEvent.Type.ShortcutOverride):
            editing=isinstance(watched,(QLineEdit,QTextEdit,QPlainTextEdit)) or isinstance(QApplication.instance().focusWidget(),(QLineEdit,QTextEdit,QPlainTextEdit))
            if editing:
                # Never buffer/replay editor input, including ShortcutOverride and
                # native key presses whose text may be supplied separately by Windows.
                self.code='';self.walle_letters.reset()
                for chord in chords:chord.reset(False)
                if kind==QEvent.Type.KeyPress:self.activity();self.defer()
                return False
            allowed=self.eligible() and not editing and self.scene is None and event.modifiers()==Qt.KeyboardModifier.NoModifier
            if self.walle_letters.filter(event,allowed):
                self.code='';self.letters.reset(False);self.spider_letters.reset(False)
                current=windows_input()
                if current is not None:self.scene_input=current[1]
                self.pending_input=None;event.accept();return True
        if kind==QEvent.Type.KeyPress and not event.isAutoRepeat() and self.eligible() and event.modifiers()==Qt.KeyboardModifier.NoModifier:
            editors=(QLineEdit,QTextEdit,QPlainTextEdit)
            editing=isinstance(watched,editors) or isinstance(QApplication.instance().focusWidget(),editors)
            if not editing and not any(chord.fired for chord in chords):
                value=chr(event.key()) if event.key() in self.letters.keys|self.spider_letters.keys else ''
                if self.clock()-self.code_at>1.5:self.code=''
                combined=self.code+value
                self.code=combined if value and any(word.startswith(combined) for word in ('LEGO','SPDR','STR')) else (value if value in ('L','S') else '')
                self.code_at=self.clock()
                if self.code in ('LEGO','SPDR','STR'):
                    scene={'LEGO':'worker','SPDR':'spider','STR':'enterprise'}[self.code];chord=self.letters if scene=='worker' else self.spider_letters
                    self.code='';chord.pending.clear();chord.held.add(event.key());chord.fired=True
                    self.preview(scene);event.accept();return True
            elif editing:self.code=''
        if kind in (QEvent.Type.KeyPress,QEvent.Type.KeyRelease,QEvent.Type.ShortcutOverride):
            chord=next((chord for chord in chords if event.key() in chord.keys),None)
            if kind==QEvent.Type.KeyPress and not event.isAutoRepeat() and not (chord and chord.fired):self.activity()
            for other in chords:
                if other is not chord:other.reset()
            if chord and chord.filter(watched,event,self.eligible()):
                current=windows_input()
                if current is not None:self.scene_input=current[1]
                self.pending_input=None
                event.accept();return True
        elif kind==QEvent.Type.FocusOut:
            self.walle_letters.reset();self.code=''
            for chord in chords:chord.reset()
        if kind in (QEvent.Type.MouseMove,QEvent.Type.MouseButtonPress,QEvent.Type.MouseButtonRelease,QEvent.Type.Wheel,QEvent.Type.KeyPress,QEvent.Type.KeyRelease,QEvent.Type.Shortcut,QEvent.Type.ShortcutOverride,QEvent.Type.TouchBegin,QEvent.Type.TouchUpdate,QEvent.Type.TouchEnd):
            if kind!=QEvent.Type.MouseMove or event.globalPosition().toPoint()!=self.last_mouse:
                if kind==QEvent.Type.MouseMove:self.last_mouse=event.globalPosition().toPoint()
                if kind not in (QEvent.Type.KeyPress,QEvent.Type.KeyRelease,QEvent.Type.ShortcutOverride):self.code=''
                for chord in chords:chord.reset()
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
        self.closed=True;self.key_event_handler=None;self.letters.reset(False);self.spider_letters.reset(False);self.gate.dispose();self.idle.stop();self.check.stop();self.stop_scene();self.native.close();self.enterprise.close();self.walle.close()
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
