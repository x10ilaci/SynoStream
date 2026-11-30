import hashlib
import math
from pathlib import Path
import pytest
from PyQt6.QtCore import QRectF,Qt
from PyQt6.QtGui import QImage,QImageReader,QTransform
from PyQt6.QtWidgets import QWidget
from synostream_spider import ASSET,WEB_TIP,SOURCE_SIZE,BODY_HEIGHT,SpiderOverlay,layout,pose
from synostream_poster_worker_state import IdleGate

@pytest.mark.parametrize('size',[(80,80),(160,120),(320,200),(600,400),(960,600),(1600,900)])
def test_static_figure_fits_small_and_large_viewports(size):
    w,h=size;g=layout(w,h);assert g and g.scale>0
    if h>=400 and w>=600:assert 150<=g.scale*BODY_HEIGHT<=180
    for t in [2+i*.025 for i in range(240)]:
        x,y,a=pose(t,g);assert abs(a)<=3
        tr=QTransform();tr.translate(x,y);tr.rotate(a);tr.scale(g.scale,g.scale);tr.translate(-WEB_TIP[0],0)
        bounds=tr.mapRect(QRectF(0,0,*SOURCE_SIZE))
        assert QRectF(0,0,w,h).contains(bounds)
        tip=tr.map(*WEB_TIP)
        assert abs(tip[0]-x)<1e-8 and abs(tip[1]-y)<1e-8
        assert tr.determinant()>0 # No mirroring or flattening.

def test_exact_timeline_eases_in_and_accelerates_out():
    g=layout(960,600)
    assert pose(-.001,g) is None and pose(10,g) is None and pose(100,g) is None
    descent=[pose(i*.01,g)[1] for i in range(201)]
    assert all(b>=a for a,b in zip(descent,descent[1:]))
    steps=[b-a for a,b in zip(descent,descent[1:])]
    assert all(a>=b-1e-8 for a,b in zip(steps,steps[1:]))
    assert abs(pose(2,g)[1]-g.rest_y)<1e-8
    assert all(pose(2+i*.01,g)[1]==g.rest_y for i in range(600))
    ascent=[pose(8+i*.01,g)[1] for i in range(200)]
    speeds=[a-b for a,b in zip(ascent,ascent[1:])]
    assert all(b>=a-1e-8 for a,b in zip(speeds,speeds[1:]))

def test_prefers_a_gap_between_visible_posters():
    posters=[QRectF(50,20,180,270),QRectF(270,20,180,270)]
    assert layout(500,400,posters).x==250
    posters=[QRectF(55,35,240,360),QRectF(335,35,240,360),QRectF(615,35,240,360)]
    assert layout(960,600,posters).x in (315,595)

def test_first_frame_only_web_continuity_and_empty_end(app):
    parent=QWidget();parent.resize(960,600);g=layout(960,600);overlay=SpiderOverlay(parent,g);overlay.setGeometry(parent.rect())
    reader=QImageReader(str(ASSET));first=reader.read()
    assert not first.isNull() and overlay.image.toImage().convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)==first.convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)
    assert overlay.testAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
    parent.show();overlay.show();app.processEvents()
    for t in [2.,3.,4.,5.,7.5]:
        overlay.seconds=t;image=overlay.grab().toImage();x,y,_=pose(t,g)
        for iy in range(max(0,int(y)-3),int(y)+4):
            assert max(image.pixelColor(ix,iy).alpha() for ix in range(int(x)-2,int(x)+3))>20
    for t in [0.,10.]:
        overlay.seconds=t;image=overlay.grab().toImage()
        assert all(image.pixelColor(x,y).alpha()==0 for y in range(image.height()) for x in range(image.width()))
    parent.close()

def test_windows_idle_episode_requires_real_activity_after_completion():
    now=[0.];g=IdleGate(lambda:now[0],repeat=False);g.environment(True)
    now[0]=299.9;assert not g.start();now[0]=300;assert g.start()
    now[0]=310;g.finish();assert not g.waiting
    now[0]=10000;assert not g.start()
    g.environment(False);g.environment(True);now[0]+=300;assert not g.start()
    g.activity();assert g.waiting;now[0]+=299.9;assert not g.start();now[0]+=.1;assert g.start()
    g.dispose();assert not g.waiting and not g.preview()

def test_clean_rgba_preserves_interior_eyes_and_web_and_has_no_islands():
    original=QImageReader(str(ASSET.with_name('spiderman-colgado-02.gif'))).read().convertToFormat(QImage.Format.Format_RGBA8888)
    reader=QImageReader(str(ASSET));clean=reader.read().convertToFormat(QImage.Format.Format_RGBA8888)
    assert ASSET.suffix=='.png' and not reader.supportsAnimation() and clean.hasAlphaChannel()
    assert original.size()==clean.size() and (clean.width(),clean.height())==SOURCE_SIZE
    src=original.constBits().asstring(original.sizeInBytes());dst=clean.constBits().asstring(clean.sizeInBytes())
    w,h=SOURCE_SIZE;foreground={i for i in range(w*h) if dst[4*i+3]}
    assert len(foreground)==108424
    assert sum(bool(src[4*i+3]) for i in range(w*h))-len(foreground)==257
    assert sum(0<dst[4*i+3]<255 for i in foreground)>1500
    for i in range(w*h):
        if not dst[4*i+3]:assert dst[4*i:4*i+4]==b'\0\0\0\0'
    interior=web=0
    for i in foreground:
        x,y=i%w,i//w;pixel=src[4*i:4*i+4]
        assert pixel[3] # No new outline geometry or added foreground pixels.
        if 2<=x<w-2 and 2<=y<h-2 and all(src[4*((y+dy)*w+x+dx)+3] for dy in range(-2,3) for dx in range(-2,3)):
            assert pixel==dst[4*i:4*i+4];interior+=1
        if ((y<225 and 250<=x<=270) or (245<=y<=315 and 255<=x<=340)) and 85<=min(pixel[:3])<=210 and max(pixel[:3])-min(pixel[:3])<40:
            assert pixel==dst[4*i:4*i+4];web+=1
    assert interior>100000 and web>500
    for left,top,right,bottom in [(220,720,258,752),(289,717,303,746)]:
        for y in range(top,bottom+1):
            for x in range(left,right+1):
                i=y*w+x;assert src[4*i:4*i+4]==dst[4*i:4*i+4]
    # Every retained pixel belongs to the body/web, rather than detached debris.
    queue=[foreground.pop()]
    while queue:
        i=queue.pop();x,y=i%w,i//w
        for ny in range(max(0,y-1),min(h,y+2)):
            for nx in range(max(0,x-1),min(w,x+2)):
                j=ny*w+nx
                if j in foreground:foreground.remove(j);queue.append(j)
    assert not foreground

