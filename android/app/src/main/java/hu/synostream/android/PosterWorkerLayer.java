package hu.synostream.android;
import android.graphics.*;import android.graphics.drawable.Drawable;import android.content.res.AssetManager;import java.io.*;import java.util.*;import org.json.*;
/** Bitmap-only renderer: all body volume and rigid shoulder motion was baked in 3D. */
final class PosterWorkerLayer extends Drawable {
 static final class Frames {
  static final int MAX_BYTES=12*1024*1024;private final FramePreloader<Bitmap> cache;
  Frames(AssetManager assets){cache=new FramePreloader<>(name->{try(InputStream in=assets.open(name)){return BitmapFactory.decodeStream(in);}},Bitmap::getByteCount,MAX_BYTES);}
  static String key(String clip,int index){return "worker3d/"+clip+"/"+String.format(java.util.Locale.ROOT,"%03d.png",index);}
  Bitmap image(String clip,int index){return cache.image(key(clip,index));}
  void prefetch(List<String> keys){cache.prefetch(keys);}
  void clear(){cache.close();}
 }
 private final Frames frames;private final Map<String,Integer> counts=new HashMap<>();private final Paint pen=new Paint(Paint.ANTI_ALIAS_FLAG|Paint.FILTER_BITMAP_FLAG);private final float ax,ay,unit,w,h,ratio;
 final Rect poster=new Rect();double seconds;int side=1;
 PosterWorkerLayer(JSONObject art,Frames data)throws JSONException{frames=data;ratio=(float)art.optDouble("height_ratio",.34);JSONObject clips=art.getJSONObject("clips");for(Iterator<String> it=clips.keys();it.hasNext();){String name=it.next();counts.put(name,clips.getInt(name));}JSONArray anchor=art.getJSONArray("anchor"),size=art.getJSONArray("size");ax=(float)anchor.getDouble(0);ay=(float)anchor.getDouble(1);w=(float)size.getDouble(0);h=(float)size.getDouble(1);unit=(float)art.getDouble("pixels_per_unit");}
 void prepareFrames(){List<String> keys=new ArrayList<>();float scale=poster.height()*ratio/90;for(int i=0;i<=8;i++){double t=seconds+i/24.;if(t>=10)break;PosterWorkerMotion3d.Plan plan=PosterWorkerMotion3d.plan(t,poster.left,scale,poster.right,side,counts);keys.add(Frames.key(plan.clip,plan.index));}frames.prefetch(keys);}
 @Override public void draw(Canvas c){double t=seconds;float scale=poster.height()*ratio/90;c.save();
  if(t>=2.3&&t<7){float f=(float)(18*scale*Math.min(1,Math.max(0,(7-t)/.6))),corner=side==1?poster.left:poster.right;Path fold=new Path();fold.moveTo(corner,poster.bottom-f);fold.lineTo(corner+f*side,poster.bottom);fold.lineTo(corner,poster.bottom);fold.close();pen.setStyle(Paint.Style.FILL);pen.setColor(0xffeee5ca);c.drawPath(fold,pen);pen.setStyle(Paint.Style.STROKE);pen.setStrokeWidth(.7f);pen.setColor(0xffa99f8b);c.drawPath(fold,pen);}
  PosterWorkerMotion3d.Plan plan=PosterWorkerMotion3d.plan(t,poster.left,scale,poster.right,side,counts);Bitmap image=frames.image(plan.clip,plan.index);c.translate((float)PosterWorkerMotion3d.x(t,poster.left,scale,poster.right,side),poster.bottom);c.scale(scale,scale);pen.setStyle(Paint.Style.FILL);pen.setColor(0x37000000);c.drawOval(new RectF(-23,-2,23,3),pen);pen.setColor(Color.WHITE);if(image!=null)c.drawBitmap(image,null,new RectF(-ax/unit,-ay/unit,(w-ax)/unit,(h-ay)/unit),pen);c.restore();
 }
 @Override public void setAlpha(int alpha){}@Override public void setColorFilter(ColorFilter filter){}@Override public int getOpacity(){return PixelFormat.TRANSLUCENT;}
}
