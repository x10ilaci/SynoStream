from pathlib import Path
import json,math,hashlib
from types import SimpleNamespace
from unittest.mock import Mock
import pytest
from PyQt6.QtCore import Qt,QPoint,QEvent
from PyQt6.QtGui import QImage,QColor,QMouseEvent,QKeyEvent
from PyQt6.QtWidgets import QApplication,QDialog
from PyQt6.QtTest import QTest
from synostream_poster_worker_state import IdleGate,pose,travel

@pytest.mark.parametrize('blocked',['background','minimized','locked','playback','dialog','loading','non_movie_view','no_target'])
def test_idle_blocking_restarts_full_wait(blocked):
 now=[0.];g=IdleGate(lambda:now[0]);g.environment(True);now[0]=599.99;assert not g.start();now[0]=600.;assert g.start()
 g.environment(False);assert not g.running;now[0]=9999.;assert not g.start();g.environment(True);assert g.deadline==10599.;now[0]=10598.;assert not g.start();now[0]=10599.;assert g.start()

def test_activity_completion_repetition_and_disposal():
 now=[0.];g=IdleGate(lambda:now[0]);assert g.DELAY==600;assert g.DURATION==10
 g.environment(True);now[0]=600;assert g.start();now[0]=602;g.activity();assert not g.running and g.deadline==1202
 now[0]=1202;assert g.start();now[0]=1212;g.finish();assert g.deadline==1812 and not g.running
 now[0]=1812;assert g.start();g.dispose();now[0]=99999;g.environment(True);assert not g.start() and not g.preview()

def test_shared_3d_art_and_real_frames():
 root=Path(__file__).resolve().parents[1];a=(root/'assets/poster_worker.json').read_bytes();assert a==(root/'android/app/src/main/res/raw/poster_worker.json').read_bytes();art=json.loads(a)
 assert art['kind']=='prerendered_3d' and art['rig']['elbow_joints']==0 and art['rig']['root_scale']==[1,1,1]
 for clip,count in art['clips'].items():
  for i in range(count):
   name=f'{clip}/{i:03}.png';data=(root/'assets/worker3d'/name).read_bytes();assert data==(root/'android/app/src/main/assets/worker3d'/name).read_bytes()
   image=QImage(str(root/'assets/worker3d'/name));assert image.width()==art["size"][0] and image.height()==art["size"][1] and image.hasAlphaChannel() and image.pixelColor(0,0).alpha()==0
   # The larger smoothing tool must fit every pose, including left-side work.
   assert all(image.pixelColor(x,y).alpha()==0 for y in (0,image.height()-1) for x in range(image.width())),name
   assert all(image.pixelColor(x,y).alpha()==0 for x in (0,image.width()-1) for y in range(image.height())),name

@pytest.fixture
def gallery(media,app,tmp_path,monkeypatch):
 import synostream_poster_worker as worker
 monkeypatch.setattr(media,'_RemoteNASClient',Mock(side_effect=AssertionError('No live NAS allowed')))
 poster=tmp_path/'poster.png';image=QImage(200,300,QImage.Format.Format_ARGB32);image.fill(QColor('#586c87'));assert image.save(str(poster))
 w=media.DSVideoWindow();w.resize(1200,820);page=w.movies_page
 page.replace_items([dict(file_path='/fixture/movie'+str(i)+'.mkv',title='Fixture '+str(i),is_movie=True,poster=str(poster),id=i+1) for i in range(40)])
 w.show();app.processEvents();page.reflow();app.processEvents()
 c=w.poster_worker
 # Offscreen CI has no OS foreground desktop; only replace that external input.
 actual=QApplication.instance()
 class Foreground:
  def __getattr__(self,name):return getattr(actual,name)
  def applicationState(self):return Qt.ApplicationState.ApplicationActive
  def activeWindow(self):return w
  def activeModalWidget(self):return None
  def activePopupWidget(self):return None
  def topLevelWidgets(self):return [w]+[v for v in actual.topLevelWidgets() if isinstance(v,QDialog) and v.isVisible()]
  def platformName(self):return 'offscreen'
 monkeypatch.setattr(worker,'QApplication',SimpleNamespace(instance=lambda:Foreground()))
 c.sync();assert c.gate.allowed;assert c.candidates()
 yield w,page,c
 c.dispose();w.close();app.processEvents()

def test_overlay_uses_real_visible_poster_and_never_edits_it(gallery,app):
 w,page,c=gallery;before=[(record.widget,record.widget.geometry(),record.widget.poster_label.pixmap().cacheKey()) for record in page._visible_records if record.widget]
 assert c.preview() and c.frames.isActive() and not c.idle.isActive()
 assert c.overlay.testAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
 assert c.overlay.focusPolicy()==Qt.FocusPolicy.NoFocus
 rect=c.target[1];assert page.scroll.viewport().rect().contains(rect)
 c.overlay.seconds=3;c.overlay.repaint();app.processEvents()
 for card,geometry,key in before:assert card.geometry()==geometry and card.poster_label.pixmap().cacheKey()==key
 c.activity();assert c.overlay is None and not c.frames.isActive() and c.idle.isActive()

def test_activity_is_forwarded_and_scroll_resize_navigation_cancel(gallery,app):
 w,page,c=gallery
 assert c.preview();QTest.keyClick(page.search_box,Qt.Key.Key_A);assert c.overlay is None and page.search_box.text()=='a'
 page.search_box.clear();page.reflow();app.processEvents();assert c.preview()
 page.scroll.verticalScrollBar().setValue(70);assert c.overlay is None
 page.scroll.verticalScrollBar().setValue(0);app.processEvents();assert c.preview()
 w.resize(1180,800);app.processEvents();assert c.overlay is None
 assert c.preview();w.show_downloads();app.processEvents();assert c.overlay is None and not c.gate.allowed

def test_target_recycling_and_completion_reset(gallery,app):
 w,page,c=gallery;now=[100.];c.clock=lambda:now[0];c.gate.clock=c.clock;c.gate.activity()
 assert c.preview();now[0]=110.;c.frame();assert c.overlay is None and c.gate.deadline==710
 assert not c.maybe_start();now[0]=710;assert c.maybe_start()
 page.clear();c.frame();assert c.overlay is None
 c.dispose();assert c.closed and c.gate.disposed and not c.frames.isActive() and not c.idle.isActive() and not c.check.isActive()

def test_read_only_playback_lock_modal_and_no_placeholder_target(gallery,app):
 w,page,c=gallery
 assert c.preview();c.playing=lambda:True;c.sync();assert c.overlay is None and not c.gate.allowed
 c.playing=lambda:False;c.sync();assert c.gate.allowed and c.gate.deadline>c.clock()+599
 c.locked=True;c.sync();assert not c.gate.allowed and not c.preview();c.locked=False;c.sync()
 for record in page._visible_records:
  if record.widget:record.item['poster']=''
 assert not c.preview() and not c.frames.isActive()

def test_mouse_move_without_button_cancels(gallery,app):
 w,page,c=gallery;assert c.preview()
 QTest.mouseMove(page.scroll.viewport(),QPoint(90,100));app.processEvents()
 assert c.overlay is None


def test_pose_matches_cross_platform_reference():
 root=Path(__file__).resolve().parents[1]
 path=root/'tests/poster_worker_pose.json'
 assert path.read_bytes()==(root/'android/app/src/test/resources/poster_worker_pose.json').read_bytes()
 for fixture in json.loads(path.read_text()):
  assert pose(fixture['t'])==fixture['pose']
  assert travel(fixture['t'],800,140,.75)==fixture['x']

def press_chord(target,order='lego'):
 for letter in order:QTest.keyPress(target,getattr(Qt.Key,'Key_'+letter.upper()))

def release_chord(target,order='lego'):
 for letter in reversed(order):QTest.keyRelease(target,getattr(Qt.Key,'Key_'+letter.upper()))

@pytest.mark.parametrize('order',['lego','ogle','gloe'])
def test_letter_chord_starts_once_and_releases_without_cancelling(gallery,app,order):
 w,page,c=gallery;target=page.search_box;target.setFocus();press_chord(target,order)
 assert c.overlay is not None and target.text()==''
 overlay=c.overlay;started=c.started
 repeat=QKeyEvent(QEvent.Type.KeyPress,Qt.Key.Key_O,Qt.KeyboardModifier.NoModifier,'o',True)
 QApplication.instance().sendEvent(target,repeat)
 assert c.overlay is overlay and c.started==started
 release_chord(target,order);assert c.overlay is overlay and target.text()==''
 press_chord(target,order);assert c.overlay is not None and c.started>=started
 release_chord(target,order);QTest.keyClick(target,Qt.Key.Key_Escape);assert c.overlay is None

@pytest.mark.parametrize('value',['lego','hello','google','leg','go'])
def test_sequential_typing_is_preserved_and_never_activates(gallery,app,value):
 w,page,c=gallery;target=page.search_box;QTest.keyClicks(target,value)
 assert target.text()==value and c.overlay is None

def test_old_shortcut_no_longer_activates(gallery,app):
 w,page,c=gallery;mods=Qt.KeyboardModifier.ControlModifier|Qt.KeyboardModifier.AltModifier|Qt.KeyboardModifier.ShiftModifier
 QTest.keyClick(w,Qt.Key.Key_L,mods);assert c.overlay is None

def test_playback_blocks_letter_chord(gallery,app):
 w,page,c=gallery;c.playing=lambda:True;press_chord(w);release_chord(w);assert c.overlay is None

def test_sequential_lego_on_gallery_starts_and_survives_release(gallery,app):
 w,page,c=gallery;w.setFocus();assert QApplication.instance().focusWidget() is w
 QTest.keyClicks(w,'lego');assert c.overlay is not None
 c.frame();assert c.overlay is not None

def test_sequential_code_times_out_and_does_not_trigger_in_editor(gallery,app):
 w,page,c=gallery;w.setFocus();QTest.keyClicks(w,'le');c.code_at=c.clock()-2
 QTest.keyClicks(w,'go');assert c.overlay is None
 page.search_box.setFocus();QTest.keyClicks(page.search_box,'lego')
 assert page.search_box.text()=='lego' and c.overlay is None

def test_os_keyup_stamp_precedes_qt_dispatch_without_cancelling_chord(gallery,app,monkeypatch):
 import synostream_poster_worker as worker
 w,page,c=gallery;stamp=[100];now=[10.]
 c.clock=lambda:now[0];c.gate.clock=c.clock
 monkeypatch.setattr(worker,'windows_input',lambda:(0.,stamp[0]))
 press_chord(page.search_box);overlay=c.overlay;assert overlay is not None
 stamp[0]=101;c.frame();assert c.overlay is overlay and c.pending_input is not None
 release_chord(page.search_box);now[0]+=.2;c.frame()
 assert c.overlay is overlay and c.pending_input is None
 stamp[0]=102;c.frame();now[0]+=.1;c.frame();assert c.overlay is None

def test_right_side_scene_reaches_leftmost_poster_and_exits_left():
 assert travel(2,400,2,1,202,-1)==218
 assert travel(7.4,400,2,1,202,-1)==232
 assert travel(10,400,2,1,202,-1)<0


def test_windows_global_input_outside_client_is_also_observed(gallery,monkeypatch):
 import synostream_poster_worker as worker
 w,page,c=gallery;c.gate.deadline=c.clock()-1
 monkeypatch.setattr(worker,'windows_input',lambda:(20.,123))
 assert not c.maybe_start() and c.gate.deadline>c.clock()+579
 monkeypatch.setattr(worker,'windows_input',lambda:(600.,123));c.gate.deadline=c.clock()-1;assert c.maybe_start()
 monkeypatch.setattr(worker,'windows_input',lambda:(0.,124));c.frame();assert c.overlay is not None
 c.pending_input=c.clock()-.1;c.frame();assert c.overlay is None


def test_nonblocking_background_refresh_does_not_prevent_idle_scene(gallery):
 w,page,c=gallery;deadline=c.gate.deadline;page.begin_bulk_update();c.sync()
 assert c.gate.allowed and c.gate.deadline==deadline and c.preview()
 c.activity();page.end_bulk_update();page.setEnabled(False);c.sync();assert not c.gate.allowed


def test_unknown_media_type_does_not_probe_filesystem(gallery,monkeypatch):
 w,page,c=gallery;predicate=c.is_movie
 assert predicate({'is_movie':True}) and predicate({'is_movie':1})
 assert not predicate({'is_movie':False}) and not predicate({'file_path':r'\\fixture.invalid\share\unknown.mkv'})


def test_stale_poster_path_with_fallback_is_not_a_real_poster(gallery):
 w,page,c=gallery
 page.replace_items([dict(file_path='/fixture/missing.mkv',title='Missing',is_movie=True,poster='/fixture/does-not-exist.png',id=99)])
 page.reflow();QApplication.instance().processEvents();assert not c.candidates() and not c.preview()


def test_actual_modeless_dialog_blocks_and_resets(gallery,app):
 w,page,c=gallery;assert c.preview();dialog=QDialog(w);dialog.setModal(False);dialog.show();app.processEvents();c.sync()
 assert c.overlay is None and not c.gate.allowed and not c.preview()
 dialog.close();app.processEvents();c.sync();assert c.gate.allowed and c.gate.deadline>=c.clock()+599


def test_partial_chord_flushes_on_other_key_and_focus_change(gallery,app):
 w,page,c=gallery;target=page.search_box;target.setFocus()
 QTest.keyPress(target,Qt.Key.Key_L);QTest.keyClick(target,Qt.Key.Key_A);QTest.keyRelease(target,Qt.Key.Key_L)
 assert target.text()=='la' and c.overlay is None
 target.clear();QTest.keyPress(target,Qt.Key.Key_E);c.letters.reset();QTest.keyRelease(target,Qt.Key.Key_E)
 assert target.text()=='e' and c.overlay is None

def test_3d_turns_are_monotone_and_keep_head_volume():
 root=Path(__file__).resolve().parents[1];art=json.loads((root/'assets/poster_worker.json').read_text())
 for clip,angles in art['turn_angles'].items():
  assert angles[-1]==-90 and all(a>=b for a,b in zip(angles,angles[1:]))
  widths=[]
  for i in range(art['clips'][clip]):
   image=QImage(str(root/'assets/worker3d'/clip/f'{i:03}.png'))
   xs=[x for y in range(int(image.height()*.0375),int(image.height()*.390625)) for x in range(image.width()) if image.pixelColor(x,y).alpha()>100]
   assert xs; widths.append(max(xs)-min(xs)+1)
  assert min(widths)>max(widths)*.7

@pytest.mark.parametrize('side',[-1,1])
def test_3d_actor_faces_travel_and_only_turns_while_stopped(side):
 from synostream_worker_3d import actor_x,frame_plan
 for i in range(1,1000):
  t=i/100;clip,index=frame_plan(t,200,1,400,side);v=actor_x(t+.00001,200,1,400,side)-actor_x(t,200,1,400,side)
  if t<2:assert clip=='walk_right' and v>0
  elif t>=8:assert clip=='walk_left' and v<0
  else:assert abs(v)<.00001
  if 7<=t<8:assert clip.startswith('turn_')

def test_3d_walk_phase_follows_distance_and_turn_does_not_restart():
 from synostream_worker_3d import frame_plan
 assert frame_plan(1,200,1,400,1)!=frame_plan(1,350,1,550,1)
 for side in [-1,1]:
  indexes=[frame_plan(7+i/100,200,1,400,side)[1] for i in range(100)]
  assert indexes==sorted(indexes) and indexes[0]==0 and indexes[-1]==31
