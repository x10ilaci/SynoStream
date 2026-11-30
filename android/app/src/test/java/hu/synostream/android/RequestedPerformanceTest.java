package hu.synostream.android;
import java.io.*;import java.net.*;import java.nio.file.*;import java.nio.charset.StandardCharsets;import java.util.*;import java.util.concurrent.*;import java.util.concurrent.atomic.*;import org.json.*;import org.junit.Test;import static org.junit.Assert.*;
public class RequestedPerformanceTest {
 @Test public void snapshotsAreFilesBoundedAndLegacyKeysRemoved()throws Exception{
  File directory=Files.createTempDirectory("snapshots-fixture").toFile();SnapshotFiles files=new SnapshotFiles(directory);
  Map<String,String> store=new HashMap<>();store.put("folder_snapshots:profile:library","old");store.put("libraries","keep");assertEquals(1,SnapshotFiles.removeLegacy(store.keySet(),store::remove));assertFalse(store.keySet().stream().anyMatch(k->k.startsWith("folder_snapshots:")));assertEquals("keep",store.get("libraries"));
  JSONObject data=new JSONObject();String payload="x".repeat(2100);for(int i=0;i<5000;i++)data.put("/movies/Film"+i,new JSONObject().put("touched",i).put("entries",new JSONArray().put(new JSONObject().put("name",payload).put("size",123).put("modified",1))));
  files.save("profile:library",data.toString());assertTrue(files.file("profile:library").isFile());assertTrue(files.file("profile:library").length()<=SnapshotFiles.MAX_BYTES);assertTrue(files.file("profile:library").getName().matches("[a-f0-9]{64}\\.json"));
  JSONObject loaded=new JSONObject(files.load("profile:library"));assertFalse(loaded.has("/movies/Film0"));assertTrue(loaded.has("/movies/Film4999"));assertTrue(loaded.length()<5000);
  Files.write(files.file("profile:library").toPath(),"broken".getBytes(StandardCharsets.UTF_8));assertEquals("{}",files.load("profile:library"));
  for(File file:Objects.requireNonNull(directory.listFiles()))assertTrue(file.delete());assertTrue(directory.delete());
 }
 @Test public void snapshotRowsOnlyStoreNameSizeModifiedAndPreserveUnknownSizes()throws Exception{
  FolderSnapshots snapshots=new FolderSnapshots("{}");NasClient.Entry entry=new NasClient.Entry("Film.mkv","/movies/Film.mkv",false,0);entry.sizeKnown=false;entry.modified=9;Library.Card card=new Library.Card(entry.path,"Film",true);
  snapshots.put("/movies",10,List.of(entry),List.of(card));JSONObject row=new JSONObject(snapshots.toString()).getJSONObject("/movies").getJSONArray("entries").getJSONObject(0);Set<String> fields=new HashSet<>();for(Iterator<String> it=row.keys();it.hasNext();)fields.add(it.next());assertEquals(Set.of("name","size","modified"),fields);
  List<NasClient.Entry> loaded=new FolderSnapshots(snapshots.toString()).get("/movies",10,Map.of(entry.path,card));assertNotNull(loaded);assertEquals(entry.path,loaded.get(0).path);assertFalse(loaded.get(0).sizeKnown);
 }
 @Test public void frameReadsNeverLoadAndLookaheadIsByteBounded()throws Exception{
  AtomicInteger reads=new AtomicInteger();AtomicReference<Thread> loaderThread=new AtomicReference<>();CountDownLatch decoded=new CountDownLatch(9);
  FramePreloader<byte[]> frames=new FramePreloader<>(key->{loaderThread.set(Thread.currentThread());reads.incrementAndGet();decoded.countDown();return new byte[1024*1024];},v->v.length,4*1024*1024);
  try{assertNull(frames.image("0"));assertEquals(0,reads.get());List<String> keys=new ArrayList<>();for(int i=0;i<100;i++)keys.add(""+i);frames.prefetch(keys);assertTrue(decoded.await(2,TimeUnit.SECONDS));long deadline=System.nanoTime()+TimeUnit.SECONDS.toNanos(1);while(frames.bytes()==0&&System.nanoTime()<deadline)Thread.yield();assertTrue(frames.bytes()<=4*1024*1024);assertNotSame(Thread.currentThread(),loaderThread.get());int count=reads.get();for(int i=0;i<100;i++)frames.image("missing");assertEquals(count,reads.get());assertTrue(reads.get()<=9);}finally{frames.close();}assertEquals(0,frames.bytes());
 }
 @Test public void frameCloseDoesNotPublishLateDecode()throws Exception{
  CountDownLatch entered=new CountDownLatch(1),release=new CountDownLatch(1);FramePreloader<byte[]> frames=new FramePreloader<>(key->{entered.countDown();try{release.await();}catch(InterruptedException ignored){}return new byte[100];},v->v.length,1024);
  frames.prefetch(List.of("frame"));assertTrue(entered.await(1,TimeUnit.SECONDS));frames.close();release.countDown();Thread.sleep(30);assertEquals(0,frames.bytes());assertNull(frames.image("frame"));
 }
 @Test public void apkSizeWarningIsStrictlyAboveSixtyMiB(){assertEquals(60,ApkSizePolicy.MAX_MIB);assertFalse(ApkSizePolicy.warn(60L*1024*1024));assertTrue(ApkSizePolicy.warn(60L*1024*1024+1));}
 @Test public void cancelledReadDisconnectsSlowHttpAndLeavesOtherRequestUntouched()throws Exception{
  CountDownLatch entered=new CountDownLatch(1),release=new CountDownLatch(1);ExecutorService executor=Executors.newFixedThreadPool(2);ReadRequest request=new ReadRequest();AtomicBoolean disconnected=new AtomicBoolean();
  try(ServerSocket server=new ServerSocket(0,1,InetAddress.getByName("127.0.0.1"))){
   Future<?> serving=executor.submit(()->{try(Socket socket=server.accept()){BufferedReader reader=new BufferedReader(new InputStreamReader(socket.getInputStream(),StandardCharsets.UTF_8));for(String line;(line=reader.readLine())!=null&&!line.isEmpty();){}entered.countDown();release.await(3,TimeUnit.SECONDS);socket.getOutputStream().write("HTTP/1.1 200 OK\r\nContent-Length: 1\r\nConnection: close\r\n\r\nx".getBytes(StandardCharsets.UTF_8));}catch(Exception cancelled){}});
   Future<?> work=executor.submit(()->{try{request.call(()->{HttpURLConnection connection=(HttpURLConnection)new URL("http://127.0.0.1:"+server.getLocalPort()+"/slow").openConnection();connection.setReadTimeout(3000);request.register(connection);try{connection.getInputStream().close();}finally{request.unregister(connection);connection.disconnect();disconnected.set(true);}return null;});}catch(Exception expected){}});
   assertTrue(entered.await(1,TimeUnit.SECONDS));long start=System.nanoTime();request.cancel();assertTrue(TimeUnit.NANOSECONDS.toMillis(System.nanoTime()-start)<200);work.get(1,TimeUnit.SECONDS);assertTrue(disconnected.get());assertEquals("other",new ReadRequest().call(()->"other"));try{request.call(()->"unexpected");fail();}catch(InterruptedIOException expected){}release.countDown();serving.get(1,TimeUnit.SECONDS);
  }finally{release.countDown();executor.shutdownNow();}
 }
}
