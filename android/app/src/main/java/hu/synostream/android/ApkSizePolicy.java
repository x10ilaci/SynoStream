package hu.synostream.android;
/** Shared with the release script; exceeding the limit warns, it does not block. */
final class ApkSizePolicy {
 static final int MAX_MIB=60;
 static boolean warn(long bytes){return bytes>MAX_MIB*1024L*1024L;}
}
