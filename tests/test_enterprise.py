import json
import hashlib
import math
from pathlib import Path
from threading import Event
import pytest
from PyQt6.QtCore import Qt,QRectF,QThread
from PyQt6.QtGui import QImage,QPainter
from PyQt6.QtWidgets import QWidget
from PyQt6.QtTest import QTest
from synostream_enterprise import DIRECTORY,MAX_DECODED_BYTES,EnterpriseStore,EnterpriseOverlay,load_animation,frame_index,frame_rect,canvas_rect

@pytest.fixture(scope='module')
def enterprise_data():return load_animation(DIRECTORY)

def test_resources_are_the_approved_package_and_exclude_demo_material():
    digest=hashlib.sha256();files=sorted(p for p in DIRECTORY.rglob('*') if p.is_file())
    assert len(files)==213
    for path in files:
        name=path.relative_to(DIRECTORY).as_posix()
        assert path.suffix in ('.json','.png','.md')
        payload=path.read_bytes()
        if path.suffix=='.md':payload=payload.replace(b'\r\n',b'\n')
        digest.update(name.encode()+b'\0'+payload)
    assert digest.hexdigest()=='c2c65bec06b1848d50feedcdd69338fc8d8f52861f0870ec8490135983e7d11c'

def test_approved_entries_and_bounded_cache(enterprise_data):
    source=json.loads((DIRECTORY/'animation.json').read_text(encoding='utf-8'))
    assert list(enterprise_data.frames)==source['frames'] and len(enterprise_data.frames)==240
    assert enterprise_data.credit==source['credit']
    assert len(enterprise_data.images)==211 and sum(f is None for f in enterprise_data.frames)==29
    assert 0<enterprise_data.decoded_bytes<=MAX_DECODED_BYTES
    for frame in enterprise_data.frames:
        if frame:
            im=enterprise_data.images[frame['file']]
            assert im.hasAlphaChannel() and (im.width(),im.height())==(frame['w'],frame['h'])

@pytest.mark.parametrize('size',[(960,540),(1280,720),(320,180),(320,600),(1000,1000),(1900,700)])
def test_json_crop_positions_match_html_formula(enterprise_data,size):
    width,height=size;s=min(width/960,height/540);ox=(width-960*s)/2;oy=(height-540*s)/2
    for frame in enterprise_data.frames:
        if frame:
            actual=frame_rect(frame,width,height)
            assert (actual.x(),actual.y(),actual.width(),actual.height())==pytest.approx((ox+frame['x']*s,oy+frame['y']*s,frame['w']*s,frame['h']*s))
            assert canvas_rect(width,height).adjusted(-1e-8,-1e-8,1e-8,1e-8).contains(actual)

def test_monotonic_time_skips_late_frames_without_lengthening():
    assert [frame_index(t) for t in [0,.04,1/24,2.,4.91,9.999]]==[0,0,1,48,117,239]
    assert frame_index(10) is None and frame_index(-.1) is None and frame_index(float('nan')) is None

def test_async_preparation_cancel_and_close(app,tmp_path):
    store=EnterpriseStore();completed=[];store.changed.connect(lambda:completed.append(QThread.currentThread()))
    store.prepare();store.prepare()
    for _ in range(400):
        if store.data is not None or store.error:break
        QTest.qWait(10)
    assert store.data is not None and not store.error and not store.loading
    assert completed==[app.thread()]
    store.close();assert store.data is None and not store.loading and store.closed
    missing=EnterpriseStore(directory=tmp_path);missing.prepare()
    for _ in range(100):
        if missing.error:break
        QTest.qWait(10)
    assert missing.error and missing.data is None;missing.close()
    cancelled=EnterpriseStore();cancelled.prepare();cancelled.close();QTest.qWait(20)
    assert cancelled.data is None and cancelled.job is None
    event=Event();event.set();assert load_animation(DIRECTORY,event) is None

@pytest.mark.parametrize('dpr',[1.,1.25,1.5,2.])
def test_transparent_overlay_respects_device_pixel_ratio(app,enterprise_data,dpr):
    parent=QWidget();parent.resize(960,540);layer=EnterpriseOverlay(parent,enterprise_data);layer.setGeometry(parent.rect());layer.seconds=4.
    assert layer.testAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents) and layer.focusPolicy()==Qt.FocusPolicy.NoFocus
    parent.show();layer.show();app.processEvents()
    image=QImage(math.ceil(960*dpr),math.ceil(540*dpr),QImage.Format.Format_ARGB32_Premultiplied);image.setDevicePixelRatio(dpr);image.fill(Qt.GlobalColor.transparent)
    painter=QPainter(image);layer.render(painter);painter.end()
    target=frame_rect(enterprise_data.frames[96],960,540)
    # Content remains in the prescribed logical rectangle at every device scale.
    points=[(x,y) for y in range(int(target.top()*dpr),math.ceil(target.bottom()*dpr)) for x in range(int(target.left()*dpr),math.ceil(target.right()*dpr)) if image.pixelColor(x,y).alpha()]
    assert points
    layer.seconds=10;assert frame_index(layer.seconds) is None
    parent.close()
