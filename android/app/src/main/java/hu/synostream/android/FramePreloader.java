package hu.synostream.android;
import java.util.*;import java.util.concurrent.*;import java.util.function.ToIntFunction;
/** UI reads never perform IO. One daemon decodes only the latest bounded lookahead. */
final class FramePreloader<T> implements AutoCloseable {
 interface Loader<T>{T load(String key)throws Exception;}
 private final Loader<T> loader;private final ToIntFunction<T> sizeOf;private final long limit;
 private final ExecutorService worker=Executors.newSingleThreadExecutor(r->{Thread t=new Thread(r,"SynoStream-frame-loader");t.setDaemon(true);return t;});
 private final LinkedHashMap<String,T> cache=new LinkedHashMap<>(16,.75f,true);private List<String> pending;private boolean running,closed;private long bytes;private T last;
 FramePreloader(Loader<T> loader,ToIntFunction<T> sizeOf,long limit){this.loader=loader;this.sizeOf=sizeOf;this.limit=limit;}
 synchronized T image(String key){T image=cache.get(key);if(image!=null)last=image;return image==null?last:image;}
 synchronized long bytes(){return bytes;}
 synchronized void prefetch(List<String> keys){if(closed)return;pending=new ArrayList<>(keys.subList(0,Math.min(9,keys.size())));if(!running){running=true;worker.execute(this::drain);}}
 private void drain(){while(true){List<String> keys;synchronized(this){if(closed||pending==null){running=false;return;}keys=pending;pending=null;}
  for(String key:keys){synchronized(this){if(closed)return;if(cache.containsKey(key))continue;}
   T value;try{value=loader.load(key);}catch(Exception invalid){continue;}if(value==null)continue;
   synchronized(this){if(closed)return;long size=Math.max(0,sizeOf.applyAsInt(value));if(size>limit)continue;T old=cache.put(key,value);if(old!=null)bytes-=sizeOf.applyAsInt(old);bytes+=size;
    Iterator<Map.Entry<String,T>> it=cache.entrySet().iterator();while(bytes>limit&&it.hasNext()){T removed=it.next().getValue();bytes-=sizeOf.applyAsInt(removed);if(last==removed)last=null;it.remove();}}
  }
 }}
 public synchronized void close(){closed=true;pending=null;cache.clear();last=null;bytes=0;worker.shutdownNow();}
}
