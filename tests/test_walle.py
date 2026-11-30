import itertools,json,math,subprocess
from pathlib import Path
import pytest
from PyQt6.QtCore import Qt,QEvent,QRectF
from PyQt6.QtGui import QKeyEvent
from PyQt6.QtWidgets import QApplication,QWidget,QPushButton
from PyQt6.QtTest import QTest
from synostream_walle import state_at,load_animation,DIRECTORY,ButtonSnapshot,target_geometry,WalleOverlay,MAX_DECODED_BYTES
from synostream_poster_worker import HeldWalleChord
from test_poster_worker import gallery,press_chord,release_chord

@pytest.fixture(scope='module')
def data():return load_animation(DIRECTORY)

def test_all_frames_and_cache(data):
 assert len(data.images)==229 and len(data.metadata['frames'])==360
 assert 0<data.decoded_bytes<MAX_DECODED_BYTES
 assert all(im.hasAlphaChannel() for im in data.images.values())

def test_reference_js_all_frames_and_sizes(data,tmp_path):
 # Execute only the supplied pure scene calculations; no browser or external IO.
 js=(DIRECTORY/'scene.js').read_text(encoding='utf-8')
 script=js+'\nconst d='+json.dumps(data.metadata)+';let out=[];for(const [W,H,target] of [[1280,720,{x:16,y:620,w:169,h:48}],[1920,1080,{x:12,y:1014,w:166,h:46}],[960,640,{x:12,y:574,w:166,h:46}]]){for(let i=0;i<=360;i++)out.push(WalleScene.stateAt(i/24,d,W,H,target))}process.stdout.write(JSON.stringify(out));'
 path=tmp_path/'reference.cjs';path.write_text(script,encoding='utf-8');result=subprocess.run(['node',str(path)],capture_output=True,text=True,encoding='utf-8',check=True)
 reference=json.loads(result.stdout);n=0
 for W,H,target in [(1280,720,(16,620,169,48)),(1920,1080,(12,1014,166,46)),(960,640,(12,574,166,46))]:
  for i in range(361):
   actual=state_at(i/24,data.metadata,W,H,target);expected=reference[n];n+=1
   for key in ('index','phase','eligible','visible'):assert actual[key]==expected[key]
   for key in ('scale','x','y','angle','actorHeight'):assert actual[key]==pytest.approx(expected[key],abs=1e-9)
   for key in ('contact','grip'):assert actual[key]==pytest.approx([expected[key]['x'],expected[key]['y']],abs=1e-9)

def test_contact_during_straightening(data):
 for i in range(188,245):
  a=state_at(i/24,data.metadata,1280,720,(16,620,169,48))
  assert a['grip']==pytest.approx(a['contact'],abs=1e-8)

@pytest.mark.parametrize('order',list(itertools.permutations('wle')))
def test_strict_chord_order_and_all_releases(order):
 fired=[];c=HeldWalleChord(lambda:fired.append(1))
 def event(kind,ch,repeat=False):return QKeyEvent(kind,getattr(Qt.Key,'Key_'+ch.upper()),Qt.KeyboardModifier.NoModifier,ch,repeat)
 for ch in order:c.filter(event(QEvent.Type.KeyPress,ch),True)
 assert len(fired)==1
 for ch in order:assert c.filter(event(QEvent.Type.KeyPress,ch,True),True)
 c.filter(event(QEvent.Type.KeyRelease,order[0]),True);c.filter(event(QEvent.Type.KeyPress,order[0]),True);assert len(fired)==1
 for ch in order:c.filter(event(QEvent.Type.KeyRelease,ch),True)
 for ch in order:c.filter(event(QEvent.Type.KeyPress,ch),True)
 assert len(fired)==2
 c.reset();assert not c.held

def test_sequential_letters_do_not_activate():
 fired=[];c=HeldWalleChord(lambda:fired.append(1))
 for ch in 'wle':
  for kind in (QEvent.Type.KeyPress,QEvent.Type.KeyRelease):c.filter(QKeyEvent(kind,getattr(Qt.Key,'Key_'+ch.upper()),Qt.KeyboardModifier.NoModifier,ch),True)
 assert not fired

def test_button_snapshot_keeps_layout_and_restore(data,app):
 window=QWidget();window.resize(1280,720);button=QPushButton('Beállítások',window);button.setGeometry(16,620,169,48);window.show();app.processEvents()
 assert target_geometry(button,window,data.metadata) is not None
 before=button.geometry();snapshot=ButtonSnapshot(button,window);snapshot.hide_original()
 assert button.isVisible() and button.isEnabled() and button.geometry()==before and button.graphicsEffect().opacity()==0
 layer=WalleOverlay(window,data,snapshot);layer.setGeometry(window.rect());layer.show();layer.seconds=8;assert not layer.grab().isNull()
 snapshot.restore();snapshot.restore();assert button.graphicsEffect() is None and button.geometry()==before
 button.move(16,690);assert target_geometry(button,window,data.metadata) is None
 window.close()

def test_walle_true_button_completion_and_interrupt(gallery,app):
 w,page,c=gallery;w.setFocus();app.processEvents();c.sync()
 assert target_geometry(w.btn_settings,w,c.walle.data.metadata) is not None
 now=[0.];c.clock=lambda:now[0];c.gate.clock=c.clock
 before=w.btn_settings.geometry();press_chord(w,'wle');assert c.scene=='walle';layer=c.overlay
 release_chord(w,'wle');assert c.overlay is layer
 now[0]=10.1;c.frame();assert c.overlay is layer and w.btn_settings.graphicsEffect() is not None
 now[0]=15.;c.frame();assert c.overlay is None and w.btn_settings.graphicsEffect() is None and w.btn_settings.geometry()==before
 press_chord(w,'elw');release_chord(w,'elw');assert c.scene=='walle'
 QTest.keyClick(w,Qt.Key.Key_A);assert c.overlay is None and w.btn_settings.graphicsEffect() is None
 assert not c.frames.isActive()

def test_walle_editor_and_other_scene_guards(gallery,app):
 w,page,c=gallery;page.search_box.setFocus();press_chord(page.search_box,'wle');release_chord(page.search_box,'wle');assert c.scene is None and page.search_box.text()=='wle'
 page.search_box.clear();w.setFocus();app.processEvents();c.sync();assert c.preview('enterprise')
 press_chord(w,'wle');release_chord(w,'wle');assert c.scene!='walle' and w.btn_settings.graphicsEffect() is None

def test_walle_resize_restore_and_full_window_layers(gallery,app):
 w,page,c=gallery;w.setFocus();app.processEvents();c.sync();assert c.preview('walle');w.resize(1180,800);app.processEvents();assert c.overlay is None and w.btn_settings.graphicsEffect() is None
 for kind in ('spider','enterprise','worker'):
  assert c.preview(kind);assert c.overlay.parentWidget() is w and c.overlay.geometry()==w.rect()
  c.activity()

@pytest.mark.parametrize('reason',['background','playback','navigation','dispose'])
def test_walle_restores_on_lifecycle(gallery,app,reason):
 w,page,c=gallery;w.setFocus();app.processEvents();c.sync();assert c.preview('walle')
 if reason=='background':w.hide();app.processEvents();c.sync()
 elif reason=='playback':c.playing=lambda:True;c.frame()
 elif reason=='navigation':w.show_downloads();app.processEvents()
 else:c.dispose()
 assert c.overlay is None and w.btn_settings.graphicsEffect() is None and not c.frames.isActive()

def test_fourth_auto_scene_remains_fifteen_seconds(gallery,monkeypatch):
 import synostream_poster_worker as module
 w,page,c=gallery;now=[0.];c.clock=lambda:now[0];c.gate.clock=c.clock;c.activity()
 monkeypatch.setattr(module.random,'choice',lambda options:'walle')
 now[0]=300.;assert c.maybe_start() and c.scene=='walle'
 now[0]=310.1;c.frame();assert c.scene=='walle'
 now[0]=315.;c.frame();assert c.overlay is None and w.btn_settings.graphicsEffect() is None
 now[0]=10000.;assert not c.maybe_start()

@pytest.mark.parametrize('dpr',[1.,1.25,1.5,2.])
def test_dpi_render_keeps_logical_anchors(data,app,dpr):
 from PyQt6.QtGui import QImage,QPainter
 window=QWidget();window.resize(1280,720);button=QPushButton('Settings',window);button.setGeometry(16,620,169,48);window.show();app.processEvents()
 snapshot=ButtonSnapshot(button,window);overlay=WalleOverlay(window,data,snapshot);overlay.setGeometry(window.rect());overlay.seconds=9.
 output=QImage(round(1280*dpr),round(720*dpr),QImage.Format.Format_ARGB32_Premultiplied);output.setDevicePixelRatio(dpr);output.fill(Qt.GlobalColor.transparent)
 painter=QPainter(output);overlay.render(painter);painter.end();assert not output.isNull()
 a=state_at(9.,data.metadata,1280,720,overlay.target);assert a['grip']==pytest.approx(a['contact'],abs=1e-8)
 snapshot.restore();window.close()
