package com.photoframe.home;

import android.app.Activity;
import android.content.Intent;
import android.os.Handler;
import android.os.SystemClock;
import android.util.Log;

/** The frame's home screen: a black page that immediately opens the slideshow (Fully Kiosk Browser). */
public class HomeActivity extends Activity implements Runnable {
    private static final long GAP = 3000; // never relaunch faster than this, in case Fully keeps closing
    private static final long RETRY = 10000; // still in front this long after launching: try again
    private final Handler handler = new Handler();
    private long last = -GAP;

    @Override protected void onResume() {
        super.onResume();
        Dimmer.update(this);
        SliderService.start(this);
        handler.removeCallbacks(this);
        handler.postDelayed(this, Math.max(100, last + GAP - SystemClock.elapsedRealtime()));
    }

    @Override protected void onPause() {
        handler.removeCallbacks(this);
        super.onPause();
    }

    @Override public void run() {
        last = SystemClock.elapsedRealtime();
        try {
            Intent i = getPackageManager().getLaunchIntentForPackage("de.ozerov.fully");
            if (i != null) startActivity(i);
            else Log.w("PhotoFrameHome", "Fully Kiosk Browser is not installed");
        } catch (RuntimeException e) { // a crashing home app would leave the frame stuck, so only note it
            Log.w("PhotoFrameHome", "could not open the slideshow", e);
        }
        handler.postDelayed(this, RETRY);
    }

    @Override public void onBackPressed() { } // nothing behind the home screen
}
