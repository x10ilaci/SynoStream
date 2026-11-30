package hu.synostream.android;
import java.net.HttpURLConnection;import java.io.InterruptedIOException;import java.util.*;import java.util.concurrent.Callable;
/** One folder-navigation generation; never attached to write requests. */
final class ReadRequest {
 private static final ThreadLocal<ReadRequest> CURRENT=new ThreadLocal<>();private final Set<HttpURLConnection> connections=new HashSet<>();private boolean cancelled;
 static ReadRequest current(){return CURRENT.get();}
 <T>T call(Callable<T> work)throws Exception{ReadRequest previous=CURRENT.get();CURRENT.set(this);try{synchronized(this){if(cancelled)throw new InterruptedIOException("Request cancelled");}return work.call();}finally{if(previous==null)CURRENT.remove();else CURRENT.set(previous);}}
 void register(HttpURLConnection connection)throws InterruptedIOException{synchronized(this){if(!cancelled){connections.add(connection);return;}}connection.disconnect();throw new InterruptedIOException("Request cancelled");}
 synchronized void unregister(HttpURLConnection connection){connections.remove(connection);}
 void cancel(){List<HttpURLConnection> active;synchronized(this){cancelled=true;active=new ArrayList<>(connections);connections.clear();}for(HttpURLConnection connection:active)connection.disconnect();}
}
