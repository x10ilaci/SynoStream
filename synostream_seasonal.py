"""Independent local-calendar decoration for media browsing. No visual components ownership."""
from synostream_diagnostics import timed
from dataclasses import dataclass
from datetime import date,datetime,timedelta
import math,os,random,time,weakref
from PyQt6.QtCore import QObject,QEvent,QTimer,Qt,QRectF,QRect,QPoint,QPointF,pyqtSignal
from PyQt6.QtGui import QPainter,QImage,QColor,QPen,QPainterPath,QRadialGradient,QLinearGradient,QRegion
from PyQt6.QtWidgets import QApplication,QWidget,QLineEdit,QTextEdit,QPlainTextEdit

@dataclass(frozen=True)
class Season:
    snow:bool=False
    lights:bool=False

def season_for_date(value):return Season(value.month==12,value.month==12 and value.day>=15)
def next_date_check_ms(now):
    midnight=datetime.combine(now.date()+timedelta(days=1),datetime.min.time())
    return max(1,math.ceil(min(60.,max(.001,(midnight-now).total_seconds()))*1000))

def simulated_date(value):
    try:return date.fromisoformat(value) if value else None
    except ValueError:return None

class SeasonalChord:
    def __init__(self,letters,action):self.keys=frozenset(ord(c.upper()) for c in letters);self.action=action;self.reset()
    def reset(self):self.held=set();self.fired=False;self.blocked=False
    def filter(self,event,allowed):
        key=event.key();kind=event.type()
        if key not in self.keys:return False
        if event.isAutoRepeat():return self.fired
        if kind==QEvent.Type.ShortcutOverride:
            if self.fired:event.accept();return True
            return False
        if kind==QEvent.Type.KeyRelease:
            consumed=self.fired;self.held.discard(key)
            if not self.held:self.reset()
            return consumed
        if not self.held:self.blocked=not allowed
        elif not allowed and not self.fired:self.blocked=True
        self.held.add(key)
        if self.fired:return True
        if not self.blocked and self.held==self.keys:self.fired=True;self.action();return True
        return False

class Snow:
    COUNT=18
    def __init__(self,seed=None):
        rng=random.Random(seed);self.elapsed=0.
        self.flakes=[dict(x=rng.uniform(.08,.92),y=(i+rng.uniform(.05,.95))/self.COUNT,size=rng.uniform(10.,14.),opacity=rng.uniform(.66,.88),speed=rng.uniform(9.,15.),phase=rng.uniform(0,math.tau),sidebar=i in (1,6,10,15)) for i in range(self.COUNT)]
    def step(self,seconds,height,sidebar_height=None):
        seconds=max(0.,min(.15,seconds));self.elapsed+=seconds
        for f in self.flakes:
            span=sidebar_height if f['sidebar'] and sidebar_height else height
            f['y']=(f['y']+seconds*f['speed']/max(1.,span-16))%1.
    def positions(self,area,sidebar_area=None):
        result=[]
        for f in self.flakes:
            field=sidebar_area if f['sidebar'] and sidebar_area is not None and sidebar_area.width()>20 and sidebar_area.height()>20 else area
            x=field.x()+8+f['x']*max(1,field.width()-16)+3*math.sin(self.elapsed*.18+f['phase'])
            result.append((x,field.y()+8+f['y']*max(1,field.height()-16),f))
        return result

class SeasonalOverlay(QWidget):
    def __init__(self,parent,seed=None):
        super().__init__(parent);self.snow=Snow(seed);self.mode=Season();self.field=QRectF();self.sidebar_field=QRectF();self.sidebar_width=0.;self.top_band=32;self.bottom_band=40;self.content_cap=28.;self.sidebar_cap=16.;self._static=(QImage(),QImage());self._static_key=None;self.static_builds=0;self._flakes={};self._flake_dpr=None
        self.setObjectName('SeasonalSurface');self.setStyleSheet('#SeasonalSurface {background:transparent; border:0;}');self.setAutoFillBackground(False)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents);self.setFocusPolicy(Qt.FocusPolicy.NoFocus);self.hide()
    def configure(self,page,mode,window=None):
        # One conditional overlay on the shared browsing body, including its sidebar.
        host=window.stack.parentWidget() if window is not None else page.parentWidget()
        if self.parentWidget() is not host:self.hide();self.setParent(host)
        self.setGeometry(host.rect());self.mode=mode
        vp=page.scroll.viewport();self.field=QRectF(QRect(vp.mapTo(host,QPoint()),vp.size()))
        self.sidebar_width=max(0.,float(page.mapTo(host,QPoint()).x()))
        top=self.field.top();bottom=self.field.bottom()
        add=getattr(window,'btn_add_library',None);downloads=getattr(window,'btn_downloads',None);settings=getattr(window,'btn_settings',None)
        if add is not None:top=max(top,add.mapTo(host,QPoint()).y()+add.height()+14)
        if downloads is not None:bottom=min(bottom,downloads.mapTo(host,QPoint()).y()-18)
        self.sidebar_field=QRectF(8,top,max(0,self.sidebar_width-16),max(0,bottom-top))
        self.top_band=32
        self.content_cap=max(10.,min(34.,host.height()-self.field.bottom()-3))
        self.sidebar_cap=18.
        if settings is not None:self.sidebar_cap=max(6.,min(18.,host.height()-settings.mapTo(host,QPoint()).y()-settings.height()-4))
        self.bottom_band=max(self.content_cap,self.sidebar_cap)+3;self.update()
    def _ridge_height(self,x,layer):
        width=max(1.,self.width()-self.sidebar_width);u=(x-self.sidebar_width)/width
        centres=(-.02,.30,.62,1.01) if layer==0 else (-.14,.16,.51,.88,1.13)
        strengths=(.88,1.04,.82,.96) if layer==0 else (.65,.86,.70,.88,.56)
        ridge=sum(a*math.exp(-((u-c)/(.14 if layer==0 else .125))**2) for c,a in zip(centres,strengths))
        content=3+(self.content_cap-4)*(1. if layer==0 else .78)*ridge/1.08
        side=self.sidebar_cap*((.79 if layer==0 else .55)+.14*math.cos(math.pi*x/max(1.,self.sidebar_width)))
        t=max(0.,min(1.,(x-self.sidebar_width+25)/65));t=t*t*(3-2*t)
        return side*(1-t)+content*t
    def _static_image(self):
        key=(self.width(),self.height(),self.devicePixelRatioF(),self.mode,self.sidebar_width,self.content_cap,self.sidebar_cap)
        if key==self._static_key:return self._static
        self._static_key=key;self.static_builds+=1;dpr=self.devicePixelRatioF();images=[]
        for part,(offset,band) in enumerate(((0,self.top_band),(self.height()-self.bottom_band,self.bottom_band))):
            image=QImage(max(1,math.ceil(self.width()*dpr)),max(1,math.ceil(band*dpr)),QImage.Format.Format_ARGB32_Premultiplied);image.setDevicePixelRatio(dpr);image.fill(Qt.GlobalColor.transparent)
            p=QPainter(image);p.setRenderHint(QPainter.RenderHint.Antialiasing);p.translate(0,-offset);w=self.width();h=self.height()
            if self.mode.snow and part==1:
                p.save();p.setClipRect(QRectF(0,h-self.bottom_band,w,self.bottom_band))
                for layer in (0,1):
                    def ridge(x):return h-self._ridge_height(x,layer)
                    def slope(x):return (ridge(x+.1)-ridge(x-.1))/.2
                    path=QPainterPath(QPointF(0,ridge(0)))
                    for i in range(64):
                        x=w*i/64;y=w*(i+1)/64;dx=y-x
                        path.cubicTo(x+dx/3,ridge(x)+slope(x)*dx/3,y-dx/3,ridge(y)-slope(y)*dx/3,y,ridge(y))
                    path.lineTo(w,h);path.lineTo(0,h);path.closeSubpath()
                    gradient=QLinearGradient(0,h-self.bottom_band,0,h);gradient.setColorAt(0,QColor('#f4f8f8') if layer==0 else QColor('#ffffff'));gradient.setColorAt(.5,QColor('#e3edf2') if layer==0 else QColor('#f1f6f7'));gradient.setColorAt(1,QColor('#adbfce') if layer==0 else QColor('#d7e4ec'))
                    p.setPen(Qt.PenStyle.NoPen);p.setBrush(gradient);p.drawPath(path)
                p.restore()
            if self.mode.lights and part==0:
                p.save();p.setClipRect(QRectF(0,0,w,self.top_band));n=max(12,min(16,round(w/83)));xs=[22+(w-44)*i/(n-1) for i in range(n)]
                wire=QPainterPath(QPointF(0,7));wire.quadTo(10,8,xs[0],4)
                for left,right in zip(xs,xs[1:]):wire.quadTo((left+right)/2,16,right,4)
                wire.quadTo(w-8,8,w,6);p.setPen(QPen(QColor('#506e45'),1.15));p.setBrush(Qt.BrushStyle.NoBrush);p.drawPath(wire)
                palette=['#ffedbc','#f9d17e','#fff1cf','#f6c966','#ffedba','#da6551','#fbd37b','#fff0d2','#82b565','#f6ce78','#ffeac2','#f4d89b','#ffedbd','#d86251','#efc45c','#82ac63']
                for i,x in enumerate(xs):
                    color=QColor(palette[i%len(palette)]);p.save();p.translate(x,4)
                    glow=QRadialGradient(0,13,14);centre=QColor(color);centre.setAlpha(105);glow.setColorAt(0,centre);middle=QColor(color);middle.setAlpha(35);glow.setColorAt(.45,middle);edge=QColor(color);edge.setAlpha(0);glow.setColorAt(1,edge)
                    p.setPen(Qt.PenStyle.NoPen);p.setBrush(glow);p.drawEllipse(QPointF(0,13),14,14)
                    p.setBrush(QColor('#485440'));p.drawRoundedRect(QRectF(-2.5,1,5,5),1,1)
                    bulb=QPainterPath(QPointF(-1.8,5));bulb.lineTo(1.8,5);bulb.cubicTo(1.7,8,4.7,10,4.7,13);bulb.cubicTo(4.7,20,-4.7,20,-4.7,13);bulb.cubicTo(-4.7,10,-1.7,8,-1.8,5)
                    glass=QLinearGradient(-4,6,4,18);glass.setColorAt(0,color.lighter(140));glass.setColorAt(.5,color);glass.setColorAt(1,color.darker(120));p.setBrush(glass);p.drawPath(bulb)
                    shine=QColor('#fff9e9');shine.setAlpha(210);p.setBrush(shine);p.drawEllipse(QRectF(-1.9,8,2.2,6.3));p.restore()
                p.restore()
            p.end();images.append(image)
        self._static=tuple(images);return self._static
    def advance(self,seconds):
        positions=self.snow.positions(self.field,self.sidebar_field);self.snow.step(seconds,self.field.height(),self.sidebar_field.height());positions+=self.snow.positions(self.field,self.sidebar_field);dirty=QRegion()
        for x,y,f in positions:
            radius=f['size']/2+1;dirty|=QRegion(QRectF(x-radius,y-radius,radius*2,radius*2).toAlignedRect())
        self.update(dirty)
    def flake_image(self,flake):
        dpr=self.devicePixelRatioF()
        if self._flake_dpr!=dpr:self._flakes.clear();self._flake_dpr=dpr
        key=(flake['size'],flake['opacity'])
        if key not in self._flakes:
            radius=flake['size']/2+1;side=math.ceil(radius*2*dpr);image=QImage(side,side,QImage.Format.Format_ARGB32_Premultiplied);image.setDevicePixelRatio(dpr);image.fill(Qt.GlobalColor.transparent)
            painter=QPainter(image);painter.setRenderHint(QPainter.RenderHint.Antialiasing);gradient=QRadialGradient(radius,radius,flake['size']/2)
            core=QColor(250,253,255,round(255*flake['opacity']));gradient.setColorAt(0,core);mid=QColor(core);mid.setAlpha(round(core.alpha()*.78));gradient.setColorAt(.42,mid);edge=QColor(core);edge.setAlpha(0);gradient.setColorAt(1,edge)
            painter.setPen(Qt.PenStyle.NoPen);painter.setBrush(gradient);painter.drawEllipse(QPointF(radius,radius),flake['size']/2,flake['size']/2);painter.end();self._flakes[key]=(image,radius)
        return self._flakes[key]
    @timed('SEASONAL','snow_paint')
    def paintEvent(self,event):
        p=QPainter(self);p.setRenderHint(QPainter.RenderHint.Antialiasing);p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform);top,bottom=self._static_image();p.drawImage(QPointF(0,0),top);p.drawImage(QPointF(0,self.height()-self.bottom_band),bottom)
        if self.mode.snow and self.field.width()>16 and self.field.height()>16:
            region=QRegion(self.field.toAlignedRect())|QRegion(self.sidebar_field.toAlignedRect());p.setClipRegion(region);p.setPen(Qt.PenStyle.NoPen)
            for x,y,f in self.snow.positions(self.field,self.sidebar_field):
                image,radius=self.flake_image(f);p.drawImage(QPointF(x-radius,y-radius),image)
        p.end()

class SeasonalController(QObject):
    def __init__(self,window,local_now=datetime.now,clock=time.monotonic,seed=None):
        super().__init__(window);self.owner=weakref.ref(window);self.local_now=local_now;self.clock=clock;self.closed=False;self.page=None;self.last_tick=None;self.last_date=None;self.override=simulated_date(os.environ.get('SYNOSTREAM_SEASON_DATE',''));self.preview_snow=None;self.preview_lights=None;self.code='';self.code_at=0.;self.search_fields=weakref.WeakSet();self.filter_installed=False
        self.overlay=SeasonalOverlay(window,seed);self.frames=QTimer(self);self.frames.setInterval(100);self.frames.timeout.connect(self.tick)
        self.date_timer=QTimer(self);self.date_timer.setSingleShot(True);self.date_timer.timeout.connect(self.check_date)
        self.refresh=QTimer(self);self.refresh.setSingleShot(True);self.refresh.timeout.connect(self.sync)
        self.chords=(SeasonalChord('snw',lambda:self.preview('snow')),SeasonalChord('lght',lambda:self.preview('lights')))
        window.poster_worker.key_event_handler=self.keyboard_event
        app=QApplication.instance();app.applicationStateChanged.connect(self.defer);app.aboutToQuit.connect(self.dispose);window.stack.currentChanged.connect(self.sync);window.destroyed.connect(self.dispose);window.poster_worker.scene_changed.connect(self.sync)
        self.check_date()
    def keyboard_event(self,watched,event):
        # The already-installed visual components observer supplies keys outside the
        # season. The seasonal app-wide filter exists only while a mode is on.
        return False if self.filter_installed or self.closed else self.eventFilter(watched,event)
    def effective_date(self):return self.override or self.local_now().date()
    def mode(self):
        mode=season_for_date(self.effective_date())
        return Season(mode.snow if self.preview_snow is None else self.preview_snow,mode.lights if self.preview_lights is None else self.preview_lights)
    def set_date_override(self,value=None):
        self.override=simulated_date(value) if isinstance(value,str) else value;self.preview_snow=None;self.preview_lights=None;self.check_date()
    def check_date(self):
        if self.closed:return
        now=self.local_now();today=self.effective_date()
        if today!=self.last_date:self.preview_snow=None;self.preview_lights=None;self.last_date=today
        self.sync();self.date_timer.start(next_date_check_ms(now))
    def preview(self,kind):
        mode=self.mode()
        if kind=='snow':self.preview_snow=not mode.snow
        else:self.preview_lights=not mode.lights
        self.sync()
    def search_code(self,text):
        # Startup focus belongs to the library search. Accept an exact developer
        # code there as well, after Qt/LEGO have delivered the ordinary text.
        page=self.browsing();w=self.owner();field=self.sender()
        if page is None or field is not getattr(page,'search_box',None) or QApplication.instance().activeWindow() is not w:return
        code=text.casefold()
        if code not in ('lght','snw'):return
        field.clear();self.code=''
        self.preview('lights' if code=='lght' else 'snow')
    def browsing(self):
        w=self.owner()
        if w is None:return None
        page=w.stack.currentWidget()
        if page not in w.library_pages.values() or not page.isVisible():return None
        if w.settings_dialog.isVisible():return None
        # Visibility belongs to the browsing page, not to the currently focused
        # dialog. Owned dialogs remain above this child overlay automatically.
        # Settings descendants are excluded even when their parent is hidden.
        active=QApplication.instance().activeWindow()
        node=active if active is not None and active.isVisible() else None
        while node is not None:
            if node is w.settings_dialog:return None
            node=node.parentWidget()
        return page
    def foreground(self):
        w=self.owner();app=QApplication.instance()
        if not w or not w.isVisible() or w.isMinimized() or app.applicationState()!=Qt.ApplicationState.ApplicationActive:return False
        active=app.activeWindow()
        if active is w:return True
        node=active
        while node is not None:
            if node is w:return True
            node=node.parentWidget()
        return False
    def defer(self,*args):
        if not self.closed and not self.refresh.isActive():self.refresh.start(0)
    def sync(self,*args):
        if self.closed:return
        w=self.owner();page=self.browsing();mode=self.mode();egg=bool(w and w.poster_worker.overlay is not None)
        active=mode.snow or mode.lights
        if active!=self.filter_installed:
            app=QApplication.instance()
            if active:app.installEventFilter(self)
            else:app.removeEventFilter(self)
            self.filter_installed=active
        field=getattr(page,'search_box',None)
        if field is not None and field not in self.search_fields:
            self.search_fields.add(field);field.textEdited.connect(self.search_code)
        visible=page is not None and (mode.snow or mode.lights) and not egg and w.isVisible() and not w.isMinimized()
        if visible:
            self.page=page;self.overlay.configure(page,mode,w);self.overlay.show();self.overlay.raise_()
        else:self.overlay.hide()
        running=visible and mode.snow and self.foreground()
        if running:
            if not self.frames.isActive():self.last_tick=self.clock();self.frames.start()
        else:self.frames.stop();self.last_tick=None
    @timed('SEASONAL','snow_tick')
    def tick(self):
        if self.closed:return
        if not self.foreground():self.sync();return
        now=self.clock();previous=self.last_tick;self.last_tick=now
        if previous is not None:self.overlay.advance(now-previous)
    def eventFilter(self,watched,event):
        if self.closed:return False
        kind=event.type();w=self.owner()
        worker=getattr(w,'poster_worker',None)
        # LEGO replays buffered ordinary keys; do not count those a second time.
        if any(getattr(getattr(worker,name,None),'replaying',False) for name in ('letters','spider_letters')):return False
        if kind in (QEvent.Type.KeyPress,QEvent.Type.KeyRelease,QEvent.Type.ShortcutOverride):
            app=QApplication.instance();editing=isinstance(watched,(QLineEdit,QTextEdit,QPlainTextEdit)) or isinstance(app.focusWidget(),(QLineEdit,QTextEdit,QPlainTextEdit))
            page=self.browsing();focus=app.focusWidget()
            active=app.activeWindow() is w and page is not None and event.modifiers()==Qt.KeyboardModifier.NoModifier
            # Text fields own all their key events. Exact developer codes in the
            # library search are handled only after normal text editing (search_code).
            if editing:
                self.code=''
                for chord in self.chords:chord.reset()
                return False
            allowed=active
            if kind==QEvent.Type.KeyPress and not event.isAutoRepeat():
                if active and not editing and (watched is focus or focus is None and watched is w):
                    if self.clock()-self.code_at>1.5:self.code=''
                    letter=chr(event.key()) if 65<=event.key()<=90 else ''
                    value=self.code+letter
                    self.code=value if letter and any(word.startswith(value) for word in ('SNW','LGHT')) else (letter if letter in ('S','L') else '')
                    self.code_at=self.clock()
                    if self.code in ('SNW','LGHT'):
                        chord=self.chords[0 if self.code=='SNW' else 1]
                        if not chord.fired:
                            chord.held.add(event.key());chord.fired=True;chord.action()
                        self.code='';event.accept();return True
                elif not active or editing:self.code=''

            consumed=False
            for chord in self.chords:consumed=chord.filter(event,allowed) or consumed
            if consumed:event.accept();return True
        elif kind in (QEvent.Type.FocusOut,QEvent.Type.WindowDeactivate):
            for chord in self.chords:chord.reset()
            self.code=''
            self.defer()
        if kind in (QEvent.Type.Show,QEvent.Type.Hide,QEvent.Type.WindowActivate,QEvent.Type.WindowStateChange,QEvent.Type.ApplicationStateChange,QEvent.Type.DevicePixelRatioChange):self.defer()
        elif kind in (QEvent.Type.Resize,QEvent.Type.Move):
            if watched is w or watched is self.page or self.page is not None and watched is self.page.scroll.viewport():self.defer()
        elif kind==QEvent.Type.DeferredDelete and watched is self.page:
            self.overlay.hide();self.page=None;self.frames.stop();self.defer()
        return False
    def dispose(self,*args):
        if self.closed:return
        self.closed=True;self.frames.stop();self.date_timer.stop();self.refresh.stop()
        for field in self.search_fields:
            try:field.textEdited.disconnect(self.search_code)
            except (TypeError,RuntimeError):pass
        self.search_fields.clear()
        for chord in self.chords:chord.reset()
        try:self.overlay.hide();self.overlay._static=(QImage(),QImage());self.overlay._flakes.clear()
        except RuntimeError:pass
        app=QApplication.instance()
        if app:
            if self.filter_installed:app.removeEventFilter(self)
            self.filter_installed=False
            for signal,slot in ((app.applicationStateChanged,self.defer),(app.aboutToQuit,self.dispose)):
                try:signal.disconnect(slot)
                except (TypeError,RuntimeError):pass
        w=self.owner()
        if w:
            if getattr(w.poster_worker,'key_event_handler',None)==self.keyboard_event:w.poster_worker.key_event_handler=None
            for getter in (lambda:w.stack.currentChanged,lambda:w.poster_worker.scene_changed):
                try:getter().disconnect(self.sync)
                except (TypeError,RuntimeError):pass
