package com.photoframe.home;

import android.content.Context;
import android.net.ConnectivityManager;
import android.net.NetworkInfo;
import android.os.SystemClock;
import android.util.Log;
import android.widget.TextView;
import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStreamReader;
import java.net.InetAddress;
import java.net.ServerSocket;
import java.net.Socket;

/** Hears from the slideshow page how it is doing. Listens on 127.0.0.1 only, so nothing outside the frame can reach it, and never connects anywhere. */
class Link extends Thread {
    private static final int PORT = 8098, WAIT_MS = 240000, SILENT_MS = 12 * 60000;
    private static final int GREEN = 0xFF81C784, BLUE = 0xFF64B5F6, ORANGE = 0xFFFFB74D, GREY = 0xFFBDBDBD;
    private final Context context;
    private final Object bell = new Object();
    private int asks;
    private ServerSocket server;
    private volatile boolean closed;
    private String state = "";
    private int count, percent;
    private long heard, connected; // time since start-up, because the frame's clock is wrong until it is online

    Link(Context c) { super("link"); context = c; setDaemon(true); }

    @Override public void run() {
        while (!closed) {
            try {
                server = new ServerSocket(PORT, 8, InetAddress.getByAddress(new byte[] {127, 0, 0, 1}));
                while (!closed) {
                    final Socket s = server.accept();
                    Thread t = new Thread("link-reply") { @Override public void run() { reply(s); } };
                    t.setDaemon(true);
                    t.start();
                }
            } catch (IOException e) {
                if (closed) return;
                Log.w("PhotoFrameHome", "status link stopped, trying again", e);
                close(server);
                SystemClock.sleep(10000);
            }
        }
    }

    void close() { closed = true; close(server); ask(); }

    private static void close(java.io.Closeable c) { try { if (c != null) c.close(); } catch (IOException e) { /* already gone */ } }

    /** Ask the page to check the server now. */
    void ask() { synchronized (bell) { asks++; bell.notifyAll(); } }

    private void reply(Socket s) {
        try {
            s.setSoTimeout(5000);
            BufferedReader in = new BufferedReader(new InputStreamReader(s.getInputStream(), "US-ASCII"));
            String first = in.readLine(), line;
            for (int i = 0; i < 60 && (line = in.readLine()) != null && !line.isEmpty(); i++) { }
            String body = "ok";
            if (first != null && first.startsWith("GET /status?")) note(first.substring(12).split(" ")[0]);
            else if (first != null && first.startsWith("GET /ask")) {
                synchronized (bell) {
                    int before = asks;
                    long end = SystemClock.elapsedRealtime() + WAIT_MS, left;
                    while (asks == before && (left = end - SystemClock.elapsedRealtime()) > 0) bell.wait(left);
                    body = asks == before ? "wait" : "check";
                }
            }
            s.getOutputStream().write(("HTTP/1.1 200 OK\r\nContent-Type: text/plain\r\nContent-Length: " + body.length()
                    + "\r\nCache-Control: no-store\r\nAccess-Control-Allow-Origin: *\r\nAccess-Control-Allow-Private-Network: true\r\nConnection: close\r\n\r\n" + body).getBytes("US-ASCII"));
        } catch (IOException e) { // the page was closed or reloaded
        } catch (InterruptedException e) { // shutting down
        } finally { close(s); }
    }

    private synchronized void note(String query) {
        String newState = "";
        int n = 0, pct = 0;
        for (String part : query.split("&")) {
            String[] kv = part.split("=", 2);
            if (kv.length < 2) continue;
            if (kv[0].equals("state")) newState = kv[1];
            try {
                if (kv[0].equals("n")) n = Integer.parseInt(kv[1]);
                if (kv[0].equals("pct")) pct = Integer.parseInt(kv[1]);
            } catch (NumberFormatException e) { return; }
        }
        state = newState; count = n; percent = pct; heard = SystemClock.elapsedRealtime();
        if (!state.equals("offline")) connected = heard;
    }

    private static String ago(long then) {
        long min = (SystemClock.elapsedRealtime() - then) / 60000;
        return min < 1 ? "just now" : min < 60 ? min + " min ago" : min < 48 * 60 ? min / 60 + " h ago" : min / 1440 + " days ago";
    }

    synchronized void describe(TextView v) {
        NetworkInfo net = ((ConnectivityManager) context.getSystemService(Context.CONNECTIVITY_SERVICE)).getActiveNetworkInfo();
        String last = connected == 0 ? "" : " Last connected " + ago(connected) + ".";
        String text;
        int color = ORANGE;
        if (net == null || !net.isConnected()) text = "Offline: no Wi-Fi. Playing saved photos." + last;
        else if (heard == 0) { text = "Checking the connection\u2026"; color = GREY; }
        else if (SystemClock.elapsedRealtime() - heard > SILENT_MS) { text = "Unknown: the slideshow last checked " + ago(heard) + "."; color = GREY; }
        else if (state.equals("ok")) { text = "Connected to Immich. " + count + " photos, up to date. Checked " + ago(heard) + "."; color = GREEN; }
        else if (state.equals("busy")) { text = "Connected. Downloading " + count + (count == 1 ? " new photo" : " new photos") + ", " + percent + "%"; color = BLUE; }
        else if (state.equals("partial")) text = "Connected, but some photos didn't download. Trying again soon.";
        else if (state.equals("immich")) text = "Connected, but Immich isn't answering. Playing saved photos.";
        else text = "Offline: can't reach the photo server. Playing saved photos." + last;
        v.setText("\u25CF  " + text);
        v.setTextColor(color);
    }
}
