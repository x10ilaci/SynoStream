package hu.synostream.android;
import android.app.KeyguardManager;import android.os.*;import android.view.*;import android.graphics.*;import android.graphics.drawable.*;import android.widget.ImageView;import java.lang.ref.WeakReference;import java.util.*;import java.io.*;import java.nio.charset.StandardCharsets;import org.json.*;
/** UI-only observer. Idle work is one delayed callback, frames exist only for 10 s. */
final class PosterWorkerController implements Choreographer.FrameCallback {
 static final String PREVIEW="synostream.posterWorkerPreview";
 static final class Target {final ImageView view;final String key;final Drawable drawable;final Rect rect;final int side;
  Target(ImageView v,String k,Rect r,int s){view=v;key=k;drawable=v.getDrawable();rect=new Rect(r);side=s;}}
 private final WeakReference<MainActivity> activity;private final Handler handler=new Handler(Looper.getMainLooper());
 final PosterWorkerState state=new PosterWorkerState(SystemClock::elapsedRealtime);
 private final JSONObject art;private PosterWorkerLayer.Frames sheet;private View root;private Target target;private PosterWorkerLayer layer;private boolean resumed,disposed,previewRequested;private long started;private String viewKey="";
 private final Runnable idle=()->tryStart(false);private final Runnable update=this::environment;
 private final View.OnLayoutChangeListener layout=(v,l,t,r,b,ol,ot,or,ob)->{if(l!=ol||t!=ot||r!=or||b!=ob){if(state.running)activity();else defer();}};
 private final ViewTreeObserver.OnGlobalLayoutListener global=()->{if(state.running){if(!validTarget())activity();}else defer();};
 PosterWorkerController(MainActivity a){activity=new WeakReference<>(a);try(InputStream in=a.getResources().openRawResource(R.raw.poster_worker);ByteArrayOutputStream out=new ByteArrayOutputStream()){byte[] data=new byte[4096];for(int n;(n=in.read(data))!=-1;)out.write(data,0,n);art=new JSONObject(out.toString(StandardCharsets.UTF_8.name()));}catch(IOException|JSONException invalid){throw new IllegalStateException("Invalid local poster worker art",invalid);}}
 void bind(View view){if(disposed)return;MainActivity a=activity.get();String key=a==null?"":a.posterWorkerViewKey();boolean changed=!key.equals(viewKey)||state.running;unbind();viewKey=key;root=view;root.addOnLayoutChangeListener(layout);root.getViewTreeObserver().addOnGlobalLayoutListener(global);if(changed)activity();defer();}
 void resumed(boolean value){resumed=value;activity();if(value)defer();else{previewRequested=false;state.environment(false);handler.removeCallbacks(idle);handler.removeCallbacks(update);}}
 void focus(boolean focused){if(!focused)previewRequested=false;activity();defer();}
 float heightRatio(){return(float)art.optDouble("height_ratio",.34);}
 void input(){previewRequested=false;activity();}
 void activity(){if(disposed)return;state.activity();stopScene();arm();}
 void defer(){if(!disposed){handler.removeCallbacks(update);handler.post(update);}}
 private boolean allowed(){MainActivity a=activity.get();if(disposed||!resumed||a==null||root==null||!root.isAttachedToWindow()||!a.hasWindowFocus()||a.isDestroyed()||a.isFinishing())return false;android.os.PowerManager power=a.getSystemService(android.os.PowerManager.class);KeyguardManager keyguard=a.getSystemService(KeyguardManager.class);return power!=null&&power.isInteractive()&&keyguard!=null&&!keyguard.isKeyguardLocked()&&a.posterWorkerAllowed();}
 void environment(){if(disposed)return;boolean allowed=allowed();state.environment(allowed);if(!allowed)stopScene();if(previewRequested&&allowed&&tryStart(true)){previewRequested=false;return;}arm();
  // A quiet playback lease can expire without an Activity callback. No frame/poll loop:
  // schedule the existing read-only quiet deadline, never a frame/poll loop.
  MainActivity a=activity.get();if(!allowed&&resumed&&a!=null&&a.hasWindowFocus()&&StreamService.playbackActive()){handler.removeCallbacks(update);long quiet=StreamService.playbackQuietAt();handler.postDelayed(update,quiet==Long.MAX_VALUE?StreamActivity.GRACE:Math.max(1,quiet-SystemClock.elapsedRealtime()));}}
 private void arm(){handler.removeCallbacks(idle);if(state.allowed&&!state.running&&!disposed)handler.postDelayed(idle,Math.max(1,state.deadline-SystemClock.elapsedRealtime()));}
 void requestPreview(){if(BuildConfig.DEBUG&&!disposed){if(state.running)activity();previewRequested=true;defer();}}
 private List<Target> targets(){MainActivity a=activity.get();return a==null||root==null?List.of():a.posterWorkerTargets(root);}
 private boolean tryStart(boolean preview){if(!allowed()){state.environment(false);stopScene();return false;}state.environment(true);List<Target> choices=targets();if(choices.isEmpty()){state.activity();arm();return false;}if(!(preview?state.preview():state.start())){arm();return false;}
  if(sheet==null){MainActivity a=activity.get();if(a==null)return false;sheet=new PosterWorkerLayer.Frames(a.getAssets());}
  target=choices.get(new Random().nextInt(choices.size()));try{layer=new PosterWorkerLayer(art,sheet);}catch(JSONException invalid){state.dispose();sheet.clear();sheet=null;return false;}layer.poster.set(target.rect);layer.side=target.side;layer.setBounds(0,0,root.getWidth(),root.getHeight());layer.prepareFrames();root.getOverlay().add(layer);started=SystemClock.elapsedRealtime();handler.removeCallbacks(idle);Choreographer.getInstance().postFrameCallback(this);return true;}
 private boolean validTarget(){if(allowed()&&target!=null)for(Target current:targets())if(current.view==target.view&&current.key.equals(target.key)&&current.drawable==target.drawable&&current.rect.equals(target.rect))return true;return false;}
 @Override public void doFrame(long frameTimeNanos){if(disposed||!state.running)return;boolean valid=validTarget();
  long elapsed=SystemClock.elapsedRealtime()-started;if(!valid||elapsed>=PosterWorkerState.DURATION){state.finish();stopScene();environment();return;}layer.seconds=elapsed/1000.;layer.prepareFrames();layer.invalidateSelf();Choreographer.getInstance().postFrameCallback(this);}
 private void stopScene(){Choreographer.getInstance().removeFrameCallback(this);if(root!=null&&layer!=null)root.getOverlay().remove(layer);layer=null;target=null;if(sheet!=null)sheet.clear();sheet=null;}
 private void unbind(){stopScene();if(root!=null){root.removeOnLayoutChangeListener(layout);ViewTreeObserver observer=root.getViewTreeObserver();if(observer.isAlive())observer.removeOnGlobalLayoutListener(global);}root=null;}
 void dispose(){if(disposed)return;disposed=true;state.dispose();handler.removeCallbacksAndMessages(null);unbind();if(sheet!=null)sheet.clear();sheet=null;activity.clear();}
}
