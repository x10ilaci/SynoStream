from datetime import datetime,date
from types import SimpleNamespace
import pytest
from PyQt6.QtCore import Qt,QObject,pyqtSignal,QEvent,QPoint
from PyQt6.QtGui import QImage,QPainter,QKeyEvent
from PyQt6.QtWidgets import QWidget,QVBoxLayout,QHBoxLayout,QLabel,QPushButton,QLineEdit,QScrollArea,QStackedWidget,QDialog,QApplication
from PyQt6.QtTest import QTest
from synostream_seasonal import Season,season_for_date,next_date_check_ms,SeasonalController,SeasonalOverlay,Snow

@pytest.mark.parametrize('value,expected',[('2026-11-30',(False,False)),('2026-12-01',(True,False)),('2026-12-14',(True,False)),('2026-12-15',(True,True)),('2026-12-31',(True,True)),('2027-01-01',(False,False)),('2032-12-15',(True,True))])
def test_calendar(value,expected):assert season_for_date(date.fromisoformat(value))==Season(*expected)

def test_midnight_deadline():
 assert next_date_check_ms(datetime(2026,12,14,23,59,59,500000))==500
 assert next_date_check_ms(datetime(2026,12,14,12))==60000

def make_page():
 page=QWidget();layout=QVBoxLayout(page);layout.setContentsMargins(30,30,30,30);page.page_title=QLabel('Filmek');layout.addWidget(page.page_title);page.search_box=QLineEdit();layout.addWidget(page.search_box);page.button=QPushButton('MĂ„â€šĂ˘â‚¬ĹľÄ‚â€žĂ˘â‚¬Â¦Ă„â€šĂ˘â‚¬ĹˇÄ‚â€šĂ‚Â±sor');layout.addWidget(page.button);page.scroll=QScrollArea();body=QWidget();body.resize(700,1600);page.scroll.setWidget(body);layout.addWidget(page.scroll);return page

@pytest.fixture
def browsing(app,monkeypatch):
 import synostream_seasonal as module
 class Egg(QObject):
  scene_changed=pyqtSignal(bool)
  key_event_handler=None
  def eventFilter(self,watched,event):
   if event.type() in (QEvent.Type.KeyPress,QEvent.Type.KeyRelease,QEvent.Type.ShortcutOverride,QEvent.Type.FocusOut,QEvent.Type.WindowDeactivate) and self.key_event_handler:return self.key_event_handler(watched,event)
   return False
 w=QWidget();w.resize(1000,760);main=QHBoxLayout(w);main.setContentsMargins(0,0,0,0);main.setSpacing(0);sidebar=QWidget();sidebar.setFixedWidth(190);main.addWidget(sidebar);w.stack=QStackedWidget();main.addWidget(w.stack);page=make_page();other=make_page();downloads=QWidget();w.stack.addWidget(page);w.stack.addWidget(other);w.stack.addWidget(downloads);w.library_pages={'movies':page,'shows':other};w.settings_dialog=QDialog(w);w.poster_worker=Egg(w);w.poster_worker.overlay=None
 app.installEventFilter(w.poster_worker)
 w.show();app.processEvents();now=[datetime(2026,12,15,12)];clock=[100.];active=[w];foreground=[True]
 class Foreground:
  def __getattr__(self,k):return getattr(app,k)
  def applicationState(self):return Qt.ApplicationState.ApplicationActive if foreground[0] else Qt.ApplicationState.ApplicationInactive
  def activeWindow(self):return active[0]
 monkeypatch.setattr(module,'QApplication',SimpleNamespace(instance=lambda:Foreground()))
 c=SeasonalController(w,local_now=lambda:now[0],clock=lambda:clock[0],seed=42);c.sync();app.processEvents()
 yield SimpleNamespace(w=w,page=page,other=other,downloads=downloads,c=c,now=now,clock=clock,active=active,foreground=foreground)
 c.dispose();w.close();w.deleteLater();app.processEvents()

def test_calendar_rollover_and_no_out_of_season_frames(browsing):
 f=browsing;c=f.c;overlay=c.overlay
 for value,mode in [('2026-11-30',Season()),('2026-12-01',Season(True)),('2026-12-14',Season(True)),('2026-12-15',Season(True,True)),('2026-12-31',Season(True,True)),('2027-01-01',Season())]:
  f.now[0]=datetime.fromisoformat(value+'T23:59:59');c.check_date();assert c.mode()==mode;assert c.frames.isActive()==mode.snow;assert c.overlay is overlay
 assert not overlay.isVisible() and not c.frames.isActive() and c.date_timer.isActive()

def test_navigation_related_dialogs_and_activity_do_not_reset(browsing,app):
 f=browsing;c=f.c;overlay=c.overlay;particles=c.overlay.snow.flakes
 assert overlay.parentWidget() is f.w.stack.parentWidget() and overlay.isVisible()
 before=c.overlay.snow.elapsed
 QTest.mouseMove(f.page,QPoint(40,100));QTest.mouseClick(f.page.button,Qt.MouseButton.LeftButton);f.page.scroll.verticalScrollBar().setValue(100);c.sync()
 assert c.frames.isActive() and c.overlay is overlay and c.overlay.snow.flakes is particles and c.overlay.snow.elapsed>=before
 dialog=QDialog(f.w);dialog.setProperty('synostream_media_dialog',True);dialog.show();f.active[0]=dialog;c.sync();assert c.frames.isActive() and overlay.isVisible() and overlay.window() is f.w
 dialog.close();f.active[0]=f.w
 for _ in range(3):
  f.w.stack.setCurrentWidget(f.downloads);assert not overlay.isVisible() and not c.frames.isActive()
  f.w.stack.setCurrentWidget(f.other);assert overlay.parentWidget() is f.w.stack.parentWidget() and overlay.isVisible()
  f.w.stack.setCurrentWidget(f.page);assert overlay.parentWidget() is f.w.stack.parentWidget()
 assert c.overlay is overlay and c.overlay.snow.flakes is particles
 f.w.settings_dialog.show();f.active[0]=f.w.settings_dialog;c.sync();assert not overlay.isVisible() and not c.frames.isActive()
 f.w.settings_dialog.hide();f.active[0]=f.w;c.sync();assert overlay.isVisible() and c.frames.isActive()

def test_pause_resume_no_jump_and_egg_exclusion(browsing):
 f=browsing;c=f.c;f.clock[0]+=.1;c.tick();before=[dict(v) for v in c.overlay.snow.flakes]
 f.foreground[0]=False;c.sync();assert not c.frames.isActive();f.clock[0]+=600;f.foreground[0]=True;c.sync();c.tick();assert c.overlay.snow.flakes==before
 f.w.poster_worker.overlay=QWidget();f.w.poster_worker.scene_changed.emit(True);assert not c.overlay.isVisible() and not c.frames.isActive()
 f.w.poster_worker.overlay=None;f.w.poster_worker.scene_changed.emit(False);assert c.overlay.isVisible() and c.frames.isActive()
 f.w.showMinimized();c.sync();assert not c.frames.isActive();f.w.showNormal();c.sync();assert c.frames.isActive()

@pytest.mark.parametrize('letters,kind',[('snw','snow'),('wns','snow'),('lght','lights'),('thgl','lights')])
def test_preview_keys_hold_once_and_editors(browsing,app,letters,kind):
 f=browsing;c=f.c;c.set_date_override(date(2026,11,30));f.w.setFocus();app.processEvents()
 for ch in letters:QTest.keyPress(f.w,getattr(Qt.Key,'Key_'+ch.upper()))
 assert getattr(c.mode(),kind)
 for ch in letters:app.sendEvent(f.w,QKeyEvent(QEvent.Type.KeyPress,getattr(Qt.Key,'Key_'+ch.upper()),Qt.KeyboardModifier.NoModifier,ch,True))
 assert getattr(c.mode(),kind)
 for ch in letters:QTest.keyRelease(f.w,getattr(Qt.Key,'Key_'+ch.upper()))
 assert getattr(c.mode(),kind)
 for ch in letters:QTest.keyPress(f.w,getattr(Qt.Key,'Key_'+ch.upper()))
 for ch in letters:QTest.keyRelease(f.w,getattr(Qt.Key,'Key_'+ch.upper()))
 assert not getattr(c.mode(),kind)
 editor=QLineEdit(f.w);editor.show();editor.setFocus();app.processEvents()
 for ch in letters:QTest.keyPress(editor,getattr(Qt.Key,'Key_'+ch.upper()))
 for ch in letters:QTest.keyRelease(editor,getattr(Qt.Key,'Key_'+ch.upper()))
 assert not getattr(c.mode(),kind) and editor.text()==letters

def test_snow_count_sizes_static_cache_geometry_and_dispose(browsing,app):
 f=browsing;c=f.c;overlay=c.overlay;assert len(overlay.snow.flakes)==18
 assert all(10<=flake['size']<=14 for flake in overlay.snow.flakes)
 assert len({round(v['y'],2) for v in overlay.snow.flakes})==18
 assert overlay.content_cap<=overlay.height()-f.page.scroll.mapTo(overlay.parentWidget(),QPoint()).y()-f.page.scroll.height()
 assert overlay.top_band<=f.page.page_title.mapTo(overlay.parentWidget(),QPoint()).y()+4
 overlay.grab();count=overlay.static_builds
 for i in range(100):overlay.advance(.067)
 overlay.grab();assert overlay.static_builds==count and len(overlay.snow.flakes)==18
 before=overlay.geometry();f.w.resize(1200,820);app.processEvents();c.sync();assert overlay.geometry()!=before and overlay.geometry()==f.w.stack.parentWidget().rect()
 assert overlay.testAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents) and overlay.focusPolicy()==Qt.FocusPolicy.NoFocus
 c.dispose();c.dispose();assert not c.frames.isActive() and not c.date_timer.isActive() and not c.refresh.isActive()

@pytest.mark.parametrize('dpr',[1.,1.25,1.5,2.])
def test_dpi_render_and_transparent_control_bands(browsing,app,dpr):
 f=browsing;c=f.c;layer=c.overlay;image=QImage(round(layer.width()*dpr),round(layer.height()*dpr),QImage.Format.Format_ARGB32_Premultiplied);image.setDevicePixelRatio(dpr);image.fill(Qt.GlobalColor.transparent);p=QPainter(image);layer.render(p);p.end()
 # Header controls and the centre outside the snow field have no decorative backdrop.
 assert image.pixelColor(round(50*dpr),round((layer.field.y()-10)*dpr)).alpha()==0
 assert not image.isNull()

def test_environment_date_override(browsing,monkeypatch):
 f=browsing;f.c.set_date_override('2026-12-01');assert f.c.mode()==Season(True,False);f.c.set_date_override('2026-12-15');assert f.c.mode()==Season(True,True);f.c.set_date_override(None);assert f.c.override is None

def test_approved_sidebar_snow_and_control_clearance(browsing):
 f=browsing;layer=f.c.overlay
 assert layer.parentWidget() is f.w.stack.parentWidget() and layer.sidebar_width==190
 positions=layer.snow.positions(layer.field,layer.sidebar_field)
 assert len(positions)==18 and sum(fl['sidebar'] for _,_,fl in positions)==4
 for x,y,flake in positions:
  assert (layer.sidebar_field if flake['sidebar'] else layer.field).contains(x,y)
 assert max(layer._ridge_height(x,0) for x in range(190,layer.width()))<=layer.content_cap
 assert max(layer._ridge_height(x,0) for x in range(0,180))<=layer.sidebar_cap+1


def test_typed_light_code_and_focused_search_chord(browsing,app):
 f=browsing;c=f.c;c.set_date_override('2026-11-30');f.w.setFocus();app.processEvents()
 QTest.keyClicks(f.w,'lght');assert c.mode().lights
 QTest.keyClicks(f.w,'lght');assert not c.mode().lights
 f.page.search_box.setFocus();app.processEvents()
 before=f.page.search_box.text()
 for ch in 'lght':QTest.keyPress(f.page.search_box,getattr(Qt.Key,'Key_'+ch.upper()))
 assert c.mode().lights and f.page.search_box.text()==before
 for ch in 'lght':QTest.keyRelease(f.page.search_box,getattr(Qt.Key,'Key_'+ch.upper()))
 assert c.mode().lights
 c.set_date_override('2026-11-30');f.page.search_box.clear()
 QTest.keyClicks(f.page.search_box,'lght');assert not f.page.search_box.text() and c.mode().lights
 c.set_date_override('2026-11-30')
 f.active[0]=None;f.w.setFocus();app.processEvents();QTest.keyClicks(f.w,'lght');assert not c.mode().lights

def test_buffered_optional_visual_replay_is_not_a_second_key(browsing,app):
 f=browsing;c=f.c;c.set_date_override('2026-11-30');f.w.setFocus();app.processEvents()
 f.w.poster_worker.letters=SimpleNamespace(replaying=True)
 QTest.keyClicks(f.w,'lght');assert not c.mode().lights
 f.w.poster_worker.letters.replaying=False
 QTest.keyClicks(f.w,'lght');assert c.mode().lights


def test_typed_code_from_focused_button_propagates_once(browsing,app):
 f=browsing;c=f.c;c.set_date_override('2026-11-30');f.page.button.setFocus();app.processEvents()
 QTest.keyClicks(f.page.button,'lght');assert c.mode().lights


def test_search_codes_are_scoped_to_active_library_and_disconnected(browsing,app):
 f=browsing;c=f.c;c.set_date_override('2026-11-30');f.page.search_box.setFocus();app.processEvents()
 QTest.keyClicks(f.page.search_box,'ordinary title');assert f.page.search_box.text()=='ordinary title' and not c.mode().lights
 f.page.search_box.clear();QTest.keyClicks(f.page.search_box,'LGHT');assert c.mode().lights and not f.page.search_box.text()
 QTest.keyClicks(f.page.search_box,'lght');assert not c.mode().lights and not f.page.search_box.text()
 for i in range(3):c.sync()
 QTest.keyClicks(f.page.search_box,'lght');assert c.mode().lights
 c.set_date_override('2026-11-30');f.active[0]=None;QTest.keyClicks(f.page.search_box,'lght');assert not c.mode().lights
 f.page.search_box.clear();f.active[0]=f.w;c.dispose();QTest.keyClicks(f.page.search_box,'lght');assert not c.mode().lights and f.page.search_box.text()=='lght'


@pytest.mark.parametrize('modal',[False,True])
def test_untagged_media_dialog_and_nested_dialog_keep_snow_running(browsing,app,modal):
 f=browsing;c=f.c;surface=c.overlay;particles=surface.snow.flakes;timer=c.frames.timerId()
 dialog=QDialog(f.w);dialog.setModal(modal);button=QPushButton('Media action',dialog);clicked=[];button.clicked.connect(lambda:clicked.append(True));dialog.show();f.active[0]=dialog;app.processEvents();c.sync()
 assert surface.isVisible() and c.frames.isActive() and c.frames.timerId()==timer
 assert surface.window() is f.w and surface.parentWidget() is f.w.stack.parentWidget()
 assert not surface.isAncestorOf(dialog) and dialog.window() is dialog
 before=surface.snow.elapsed;f.clock[0]+=.1;c.tick();assert surface.snow.elapsed>before
 QTest.mouseClick(button,Qt.MouseButton.LeftButton);assert clicked==[True]
 nested=QDialog(dialog);nested.show();f.active[0]=nested;app.processEvents();c.sync()
 assert surface.isVisible() and c.frames.isActive() and surface.snow.flakes is particles and c.frames.timerId()==timer
 nested.close();dialog.close();f.active[0]=f.w;app.processEvents();c.sync()
 assert surface.isVisible() and c.frames.timerId()==timer


def test_settings_descendant_stays_excluded_even_if_settings_parent_hidden(browsing,app):
 f=browsing;c=f.c;dialog=QDialog(f.w.settings_dialog);dialog.show();f.active[0]=dialog;app.processEvents();c.sync()
 assert not c.overlay.isVisible() and not c.frames.isActive()
 dialog.close();f.active[0]=f.w;app.processEvents();c.sync();assert c.overlay.isVisible() and c.frames.isActive()


def test_browsing_activity_and_library_switches_keep_timer_and_particles(browsing,app):
 f=browsing;c=f.c;surface=c.overlay;particles=surface.snow.flakes;timer=c.frames.timerId();elapsed=surface.snow.elapsed
 f.page.search_box.setFocus();QTest.keyClicks(f.page.search_box,'ordinary title');QTest.mouseMove(f.page,QPoint(40,100));QTest.mouseClick(f.page.button,Qt.MouseButton.LeftButton)
 f.page.scroll.verticalScrollBar().setValue(100);app.processEvents();c.sync()
 assert c.frames.timerId()==timer and surface.snow.flakes is particles and surface.snow.elapsed>=elapsed
 for page in (f.other,f.page,f.other,f.page):
  f.w.stack.setCurrentWidget(page);app.processEvents();c.sync()
  assert c.overlay is surface and surface.snow.flakes is particles and c.frames.timerId()==timer
  before=surface.snow.elapsed;f.clock[0]+=.1;c.tick();assert surface.snow.elapsed>before


def test_offseason_has_no_second_filter_but_keeps_all_shortcuts(browsing,app):
 f=browsing;c=f.c;c.set_date_override('2026-11-30');f.w.setFocus();app.processEvents()
 assert not c.filter_installed and not c.frames.isActive() and c.date_timer.isActive()
 QTest.keyClicks(f.w,'lght');assert c.mode().lights and c.filter_installed
 QTest.keyClicks(f.w,'lght');assert not c.mode().lights and not c.filter_installed
 f.page.search_box.setFocus();QTest.keyClicks(f.page.search_box,'snw');assert c.mode().snow and c.filter_installed and c.frames.isActive()
 c.dispose();assert not c.filter_installed and f.w.poster_worker.key_event_handler is None


def test_offseason_forwarded_focus_loss_clears_partial_shortcut(browsing,app):
 f=browsing;c=f.c;c.set_date_override('2026-11-30');f.w.setFocus();app.processEvents()
 QTest.keyPress(f.w,Qt.Key.Key_S);app.sendEvent(f.w,QEvent(QEvent.Type.FocusOut))
 QTest.keyPress(f.w,Qt.Key.Key_N);QTest.keyPress(f.w,Qt.Key.Key_W)
 assert not c.mode().snow and not c.filter_installed
 for key in (Qt.Key.Key_S,Qt.Key.Key_N,Qt.Key.Key_W):QTest.keyRelease(f.w,key)
