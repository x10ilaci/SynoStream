import concurrent.futures as futures
import contextlib,json,struct,threading,time,zipfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock
import pytest
from PyQt6.QtCore import QPoint,Qt,QEvent
from PyQt6.QtGui import QImage
from synostream_sessions import NasSessionPool
from synostream_diagnostics import snapshot
from test_upgrade import bare_client


def test_slow_login_does_not_lock_other_profile_or_close():
 pool=NasSessionPool();entered=threading.Event();release=threading.Event();late=SimpleNamespace(close=Mock())
 def slow(stop):entered.set();assert release.wait(2);return late
 with futures.ThreadPoolExecutor(2) as executor:
  a=executor.submit(pool.acquire,{'nas_username':'A'},None,slow)
  try:
   assert entered.wait(1);t=time.perf_counter();b=pool.acquire({'nas_username':'B'},None,lambda stop:SimpleNamespace(close=Mock()));assert time.perf_counter()-t<.2
   b.close();t=time.perf_counter();pool.close();assert time.perf_counter()-t<.2
  finally:release.set()
  with pytest.raises(InterruptedError):a.result(timeout=1)
 assert late.close.call_count==1


def test_login_waiter_cancellation_and_failed_reservation():
 pool=NasSessionPool();entered=threading.Event();release=threading.Event();cancel=threading.Event();created=[]
 def factory(stop):created.append(1);entered.set();assert release.wait(2);return SimpleNamespace(close=Mock())
 with futures.ThreadPoolExecutor(2) as executor:
  a=executor.submit(pool.acquire,{},None,factory);assert entered.wait(1)
  b=executor.submit(pool.acquire,{},cancel.is_set,factory);cancel.set()
  try:
   with pytest.raises(InterruptedError):b.result(timeout=.2)
  finally:release.set()
  a.result(timeout=1).close()
 assert created==[1];pool.close()
 with pytest.raises(ValueError):pool.acquire({},None,Mock(side_effect=ValueError('fixture')))
 assert not pool.entries
 lease=pool.acquire({},None,lambda stop:SimpleNamespace(close=Mock()));lease.close();pool.close()


def test_leases_are_unlimited_requests_are_bounded_and_cancellable():
 pool=NasSessionPool();lock=threading.Lock();active=[0];maximum=[0];gate=threading.Event();entered=threading.Event();cancel=threading.Event()
 def read():
  with lock:
   active[0]+=1;maximum[0]=max(maximum[0],active[0])
   if active[0]==4:entered.set()
  try:assert gate.wait(2)
  finally:
   with lock:active[0]-=1
 client=SimpleNamespace(read=read,close=Mock());t=time.perf_counter();leases=[pool.acquire({},None,lambda stop:client) for _ in range(8)];assert time.perf_counter()-t<.2
 cancelled=pool.acquire({},cancel.is_set,lambda stop:client)
 with futures.ThreadPoolExecutor(9) as executor:
  jobs=[executor.submit(lease.read) for lease in leases];assert entered.wait(1)
  pending=executor.submit(cancelled.read);cancel.set()
  try:
   with pytest.raises(InterruptedError):pending.result(timeout=.2)
  finally:gate.set()
  for job in jobs:job.result(timeout=1)
 assert maximum[0]==4
 for lease in [*leases,cancelled]:lease.close()
 pool.close()


@pytest.mark.parametrize('invalid',['a/../b','a\0b'])
def test_folder_invalid_destination_falls_back_with_warning(media,app,monkeypatch,invalid):
 from synostream_download_ui import FolderDialog
 w=media.DSVideoWindow();page=w.downloads_page;page.timer.stop();page.last_directory='/old';calls=[]
 def operation(dialog,path,offset,success,failure):calls.append(path);success({'entries':[],'more':False})
 monkeypatch.setattr(page,'directory_operation',operation)
 dialog=FolderDialog(page,invalid);dialog.show();app.processEvents()
 assert calls==[''] and 'érvénytelen' in dialog.message.text() and dialog.items.isEnabled()
 dialog.reject();w.close();app.processEvents()


def test_folder_failure_reenables_retry(media,app,monkeypatch):
 from synostream_download_ui import FolderDialog
 w=media.DSVideoWindow();page=w.downloads_page;page.timer.stop();calls=[]
 def operation(dialog,path,offset,success,failure):
  calls.append(offset)
  if len(calls)==1:failure('fixture')
  else:success({'entries':[{'name':'Folder','isdir':True}],'more':False})
 monkeypatch.setattr(page,'directory_operation',operation)
 dialog=FolderDialog(page,'/video');dialog.show();app.processEvents()
 assert dialog.items.isEnabled() and dialog.more_button.isEnabled() and dialog.more_button.isVisible()
 dialog.more_button.click();assert calls==[0,0] and dialog.items.count()==1
 dialog.reject();w.close();app.processEvents()


def test_share_root_never_requests_size():
 client=bare_client();client.api_get=Mock(return_value={'shares':[]})
 client.list_folder('');assert json.loads(client.api_get.call_args.kwargs['additional'])==['time']
 client.list_for_deletion('');assert json.loads(client.api_get.call_args.kwargs['additional'])==['real_path','time']
 client.api_get.return_value={'files':[]};client.list_for_deletion('/video');assert json.loads(client.api_get.call_args.kwargs['additional'])==['real_path','size','time']


def test_optional_visual_stores_remain_lazy_during_ui_inventory(media,app,monkeypatch):
 import synostream_enterprise as enterprise
 import synostream_walle as walle
 a=Mock();b=Mock();monkeypatch.setattr(enterprise.EnterpriseStore,'prepare',a);monkeypatch.setattr(walle.WalleStore,'prepare',b)
 w=media.DSVideoWindow();w.show();app.processEvents();w.movies_page.replace_items([]);w.show_downloads();app.processEvents()
 a.assert_not_called();b.assert_not_called();assert w.poster_worker.enterprise.data is None and w.poster_worker.walle.data is None
 w.poster_worker.dispose();w.close();app.processEvents()


@pytest.mark.parametrize('name',['enterprise','walle'])
def test_store_release_cancels_and_rejects_late_frames(app,name):
 if name=='enterprise':from synostream_enterprise import EnterpriseStore as Store
 else:from synostream_walle import WalleStore as Store
 store=Store();store.data=object();old=store.cancel;store.release();assert old.is_set() and store.data is None and not store.closed
 store._prepared(object(),'');assert store.data is None
 store.close();assert store.closed and store.cancel.is_set()


def test_episode_siblings_are_parallel_ordered_and_closed(media,monkeypatch):
 active=[0];peak=[0];closed=[];lock=threading.Lock()
 class Client:
  def list_folder(self,path):
   with lock:active[0]+=1;peak[0]=max(peak[0],active[0])
   try:
    time.sleep(.03)
    if path=='/show':return [{'name':'Season'+str(i),'path':'/show/S'+str(i),'isdir':True} for i in (4,2,3,1)]
    return [{'name':'S01E02.mkv','path':path+'/S01E02.mkv','isdir':False},{'name':'S01E01.mkv','path':path+'/S01E01.mkv','isdir':False}]
   finally:
    with lock:active[0]-=1
  def close(self):closed.append(1)
 monkeypatch.setattr(media,'RemoteNASClient',lambda **kwargs:Client());monkeypatch.setattr(media,'source_router',lambda:SimpleNamespace(pairs=[],canonical=lambda p:p))
 result=[];worker=media.EpisodeScanWorker('syno:///show');worker.episodes_found.connect(lambda rows,error:result.append((rows,error)));worker.run()
 assert not result[0][1] and len(result[0][0])==8 and peak[0]==4 and len(closed)==5
 labels=[row[0] for row in result[0][0]];assert labels==sorted(labels,key=media.natural_sort_key)


@pytest.mark.parametrize('mtime,has_children,force,expected',[(1,False,False,True),(2,False,False,False),(1,True,False,False),(0,False,False,False),(1,False,True,False)])
def test_prefetch_uses_same_pure_leaf_reuse_conditions(media,monkeypatch,mtime,has_children,force,expected):
 scanner=media.LibraryScannerThread([],[]);scanner.directory_scan_token='fixture';scanner.force_remote_refresh=force
 scanner._record_directory_snapshot('/video/Film',1,has_children,1);scanner.directory_snapshot_updates.clear()
 monkeypatch.setattr(scanner,'_cached_rows_for_movie_directory',lambda path:[{'file_mtime':1}]);emit=Mock();monkeypatch.setattr(scanner,'emit_cached_media_row',emit)
 assert scanner._try_skip_unchanged_remote_leaf('/video/Film',mtime,dry_run=True)==expected
 assert not scanner.directory_snapshot_updates;emit.assert_not_called()


def test_archive_size_limits_cover_expanded_and_compressed(tmp_path):
 from release_tools import check_archive_sizes
 path=tmp_path/'fixture.zip'
 with zipfile.ZipFile(path,'w') as archive:archive.writestr('payload',b'fixture')
 compressed,expanded=check_archive_sizes(path);assert expanded==7
 with pytest.raises(ValueError):check_archive_sizes(path,max_zip=compressed-1)
 data=bytearray(path.read_bytes());at=data.index(b'PK\x01\x02');struct.pack_into('<I',data,at+24,400*1024*1024+1);path.write_bytes(data)
 with pytest.raises(ValueError):check_archive_sizes(path)


def test_seasonal_bands_are_small_at_high_dpi(app,monkeypatch):
 from synostream_seasonal import SeasonalOverlay,Season
 parent=__import__('PyQt6.QtWidgets',fromlist=['QWidget']).QWidget();parent.resize(1920,1080);layer=SeasonalOverlay(parent);layer.resize(1920,1080);layer.mode=Season(True,True)
 monkeypatch.setattr(layer,'devicePixelRatioF',lambda:1.25)
 top,bottom=layer._static_image();assert top.sizeInBytes()+bottom.sizeInBytes()<1024*1024
 assert top.height()==40 and bottom.height()<100
 layer.show();parent.show();snapshot(True);layer.grab();assert ('SEASONAL','snow_paint') in snapshot()
 assert all('private' not in str(key) for key in snapshot());parent.close()


def test_seasonal_tick_metrics_and_disabled_animation(media,app,monkeypatch):
 w=media.DSVideoWindow();w.show();app.processEvents();c=w.seasonal
 c.set_date_override('2026-11-30');app.processEvents();assert not c.frames.isActive()
 assert c.date_timer.isActive()  # The permitted calendar wakeup remains.
 assert c.frames.interval()==100
 c.preview('snow');monkeypatch.setattr(c,'foreground',lambda:True);snapshot(True);c.tick()
 assert ('SEASONAL','snow_tick') in snapshot()
 c.set_date_override('2026-11-30');assert not c.frames.isActive()
 c.dispose();w.poster_worker.dispose();w.close();app.processEvents()
