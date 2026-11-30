import os,sys,importlib.util,time,json
from pathlib import Path
import tempfile
repo=Path(__file__).resolve().parents[1];area=Path(tempfile.mkdtemp(prefix='synostream-seasonal-benchmark-'))
os.environ.update(QT_QPA_PLATFORM='offscreen',SYNOSTREAM_DATA_DIR=str(area/'data'),LOCALAPPDATA=str(area/'localappdata'))
sys.path.insert(0,str(repo));spec=importlib.util.spec_from_file_location('bench_app',repo/('SynoStream_'+(repo/'release_version.txt').read_text().strip()+'.py'));m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
# An optional trusted, previously committed module enables a controlled A/B run.
baseline=os.environ.get('SYNOSTREAM_BENCH_BASELINE','')
if baseline:
 old_spec=importlib.util.spec_from_file_location('synostream_seasonal',baseline);old=importlib.util.module_from_spec(old_spec);sys.modules['synostream_seasonal']=old;old_spec.loader.exec_module(old)
 from synostream_diagnostics import timed
 old.SeasonalOverlay.paintEvent=timed('SEASONAL','snow_paint')(old.SeasonalOverlay.paintEvent)
 old.SeasonalController.tick=timed('SEASONAL','snow_tick')(old.SeasonalController.tick)
m.config.update(startup_scan_mode='none',library_refresh_minutes=0,check_updates=False,auto_update=False,inventory_startup_v103=False,movies_paths=[],shows_paths=[]);m.init_db()
from PyQt6.QtGui import QImage,QColor
from synostream_diagnostics import measure,snapshot
app=m.QApplication([]);app.setStyleSheet(m.DS_VIDEO_PURPLE_FIXED_QSS);w=m.DSVideoWindow();items=[]
poster=area/'poster.png';im=QImage(200,300,QImage.Format.Format_RGB32);im.fill(QColor('#354553'));im.save(str(poster))
for i in range(120):items.append(dict(file_path='/offline/'+str(i)+'.mkv',title='Fixture '+str(i),poster=str(poster),is_movie=True,id=0))
w.movies_page.replace_items(items);w.show();app.processEvents();c=w.seasonal;c.foreground=lambda:True;c.set_date_override('2026-12-15');now=[time.monotonic()];c.clock=lambda:now[0]
results=[]
for width,height in [(1920,1080),(3840,2160)]:
 w.resize(width,height);app.processEvents();w.movies_page.reflow();app.processEvents();c.sync();c.frames.stop()
 c.overlay.snow=c.overlay.snow.__class__(42)
 for i in range(5):now[0]+=.067;c.tick();app.processEvents()
 snapshot(True);cpu=time.process_time();started=time.perf_counter()
 interval=c.frames.interval()/1000
 for i in range(round(4.5/interval)):
  before=time.perf_counter();now[0]+=interval
  with measure('SEASONAL','tick_and_paint'):c.tick();app.processEvents()
  time.sleep(max(0,interval-(time.perf_counter()-before)))
 elapsed=time.perf_counter()-started;cpu=time.process_time()-cpu
 timings=snapshot();count,total=timings[('SEASONAL','tick_and_paint')]
 results.append(dict(width=w.width(),height=w.height(),dpr=w.devicePixelRatioF(),interval_ms=c.frames.interval(),average_ms=1000*total/count,one_core_cpu_percent=100*cpu/elapsed,timings={a+'.'+b:[n,t] for (a,b),(n,t) in timings.items()}))
print(json.dumps(results,indent=2),flush=True)
from PyQt6.QtCore import QTimer
QTimer.singleShot(0,lambda:(c.dispose(),w.poster_worker.dispose(),w.close(),app.quit()));app.exec()
