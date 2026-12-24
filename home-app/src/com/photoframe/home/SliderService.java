package com.photoframe.home;

import android.app.Notification;
import android.app.Service;
import android.content.Context;
import android.content.Intent;
import android.content.res.Configuration;
import android.graphics.Color;
import android.graphics.PixelFormat;
import android.graphics.drawable.GradientDrawable;
import android.os.Handler;
import android.os.IBinder;
import android.provider.Settings;
import android.util.Log;
import android.view.Gravity;
import android.view.MotionEvent;
import android.view.View;
import android.view.WindowManager;
import android.widget.LinearLayout;
import android.widget.SeekBar;
import android.widget.TextView;

/** Swipe down from the top edge of the screen to get a brightness slider, a Wi-Fi button and the connection status. Hides 8 s after the last touch, or on a tap elsewhere. */
public class SliderService extends Service implements Runnable {
    private static final int STRIP = 36, PULL = 30, STEPS = 1000, LOWEST = 4; // pixels, slider steps, brightness
    private static final long HIDE_MS = 8000;
    private final Handler handler = new Handler();
    private WindowManager wm;
    private View strip;
    private LinearLayout panel;
    private SeekBar bar;
    private TextView status;
    private Link link;
    private float downY;

    static void start(Context c) {
        try { c.startService(new Intent(c, SliderService.class)); }
        catch (RuntimeException e) { Log.w("PhotoFrameHome", "could not start the slider", e); }
    }

    @Override public IBinder onBind(Intent i) { return null; }

    @Override public int onStartCommand(Intent intent, int flags, int id) {
        if (strip != null || !Settings.canDrawOverlays(this)) return START_STICKY;
        startForeground(1, new Notification.Builder(this).setSmallIcon(android.R.drawable.ic_menu_view)
                .setContentTitle("Brightness slider").setPriority(Notification.PRIORITY_MIN).build()); // keeps Android from closing it
        try {
            wm = (WindowManager) getSystemService(WINDOW_SERVICE);
            strip = new View(this);
            strip.setOnTouchListener(new View.OnTouchListener() {
                @Override public boolean onTouch(View v, MotionEvent e) {
                    if (e.getAction() == MotionEvent.ACTION_DOWN) downY = e.getRawY();
                    else if (e.getAction() == MotionEvent.ACTION_MOVE && e.getRawY() - downY > PULL) show();
                    return true;
                }
            });
            wm.addView(strip, params(STRIP, WindowManager.LayoutParams.MATCH_PARENT, 0));
        } catch (RuntimeException e) {
            Log.w("PhotoFrameHome", "could not add the slider", e);
            strip = null;
        }
        if (link == null) { link = new Link(this); link.start(); }
        return START_STICKY;
    }

    private static WindowManager.LayoutParams params(int height, int width, int y) {
        WindowManager.LayoutParams p = new WindowManager.LayoutParams(width, height, WindowManager.LayoutParams.TYPE_PHONE,
                WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE | WindowManager.LayoutParams.FLAG_WATCH_OUTSIDE_TOUCH, PixelFormat.TRANSLUCENT);
        p.gravity = Gravity.TOP | Gravity.CENTER_HORIZONTAL;
        p.y = y;
        return p;
    }

    private void show() {
        if (panel != null) return;
        final LinearLayout box = new LinearLayout(this);
        final LinearLayout both = new LinearLayout(this) {
            @Override public boolean dispatchTouchEvent(MotionEvent e) {
                if (e.getAction() == MotionEvent.ACTION_OUTSIDE) { hide(); return true; }
                keep();
                return super.dispatchTouchEvent(e);
            }
        };
        GradientDrawable back = new GradientDrawable();
        back.setColor(0xE6202020);
        back.setCornerRadius(28);
        both.setBackground(back);
        both.setOrientation(LinearLayout.VERTICAL);
        box.setGravity(Gravity.CENTER_VERTICAL);
        box.setPadding(36, 0, 28, 0);
        TextView label = new TextView(this);
        label.setText("Brightness");
        label.setTextColor(Color.WHITE);
        label.setTextSize(24);
        box.addView(label);
        bar = new SeekBar(this);
        bar.setMax(STEPS);
        int now = Settings.System.getInt(getContentResolver(), Settings.System.SCREEN_BRIGHTNESS, 167);
        bar.setProgress((int) Math.round(STEPS * Math.sqrt(Math.max(0, now - LOWEST) / (double) (255 - LOWEST))));
        bar.setOnSeekBarChangeListener(new SeekBar.OnSeekBarChangeListener() {
            @Override public void onProgressChanged(SeekBar s, int at, boolean byUser) {
                if (!byUser) return;
                double x = at / (double) STEPS; // squared, because eyes notice small changes more when it is dark
                try { Settings.System.putInt(getContentResolver(), Settings.System.SCREEN_BRIGHTNESS, LOWEST + (int) Math.round(x * x * (255 - LOWEST))); }
                catch (RuntimeException e) { Log.w("PhotoFrameHome", "could not set brightness", e); }
            }
            @Override public void onStartTrackingTouch(SeekBar s) { }
            @Override public void onStopTrackingTouch(SeekBar s) { }
        });
        bar.setPadding(40, 30, 40, 30);
        box.addView(bar, new LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1));
        TextView wifi = new TextView(this);
        wifi.setText("Wi-Fi");
        wifi.setTextColor(Color.WHITE);
        wifi.setTextSize(24);
        wifi.setGravity(Gravity.CENTER);
        GradientDrawable button = new GradientDrawable();
        button.setColor(0xFF455A64);
        button.setCornerRadius(20);
        wifi.setBackground(button);
        wifi.setOnClickListener(new View.OnClickListener() {
            @Override public void onClick(View v) {
                try { startActivity(new Intent(Settings.ACTION_WIFI_SETTINGS).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)); }
                catch (RuntimeException e) { Log.w("PhotoFrameHome", "could not open Wi-Fi settings", e); }
                hide();
            }
        });
        box.addView(wifi, new LinearLayout.LayoutParams(130, 70));
        both.addView(box, new LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, 100));
        status = new TextView(this);
        status.setTextSize(20);
        status.setGravity(Gravity.CENTER_VERTICAL);
        status.setPadding(36, 0, 28, 14);
        both.addView(status, new LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, 76));
        if (link != null) link.ask(); // have the slideshow check now
        try { wm.addView(both, params(176, Math.min(1000, getResources().getDisplayMetrics().widthPixels - 40), 24)); panel = both; refresh.run(); keep(); }
        catch (RuntimeException e) { Log.w("PhotoFrameHome", "could not show the slider", e); }
    }

    @Override public void onConfigurationChanged(Configuration c) { hide(); } // the frame was turned; the next pull makes one that fits

    private final Runnable refresh = new Runnable() {
        @Override public void run() {
            if (panel == null || link == null) return;
            link.describe(status);
            handler.postDelayed(this, 500);
        }
    };

    private void keep() { handler.removeCallbacks(this); handler.postDelayed(this, HIDE_MS); }

    @Override public void run() { hide(); }

    private void hide() {
        handler.removeCallbacks(this);
        handler.removeCallbacks(refresh);
        if (panel == null) return;
        final View old = panel;
        panel = null;
        handler.post(new Runnable() { @Override public void run() { wm.removeView(old); } }); // not while it is handling a touch
    }

    @Override public void onDestroy() {
        hide();
        if (link != null) link.close();
        link = null;
        if (strip != null) wm.removeView(strip);
        strip = null;
        super.onDestroy();
    }
}
