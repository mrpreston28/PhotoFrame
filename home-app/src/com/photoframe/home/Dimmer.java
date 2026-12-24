package com.photoframe.home;

import android.app.AlarmManager;
import android.app.PendingIntent;
import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.provider.Settings;
import android.util.Log;
import java.util.Calendar;

/**
 * Dims the screen at night. Brightness is only touched when day turns to night or back. The level in use just before
 * each switch is remembered, so one set by hand in the day becomes the day level, and one set at night the night level.
 *
 * Change the schedule over USB (minutes after midnight, brightness 1-255):
 *   adb shell am broadcast -n com.photoframe.home/.Dimmer --ei from 1260 --ei to 420 --ei level 13
 */
public class Dimmer extends BroadcastReceiver {
    private static final String TAG = "PhotoFrameHome";
    private static final int DAY_LEVEL = 167;
    private static final long CLOCK_SET = 1796083200000L; // 2026-12-01. Without internet after a power cut the clock says 1969

    @Override public void onReceive(Context c, Intent i) {
        SharedPreferences p = prefs(c);
        SharedPreferences.Editor e = p.edit();
        for (String k : new String[] {"from", "to", "level"})
            if (i.hasExtra(k)) e.putInt(k, i.getIntExtra(k, 0)).remove("night");
        e.commit();
        update(c);
        SliderService.start(c);
    }

    static SharedPreferences prefs(Context c) { return c.getSharedPreferences("dimmer", 0); }

    static void update(Context c) {
        try {
            SharedPreferences p = prefs(c);
            int from = p.getInt("from", 21 * 60), to = p.getInt("to", 7 * 60), level = Math.max(1, Math.min(255, p.getInt("level", 13)));
            Calendar now = Calendar.getInstance();
            int m = now.get(Calendar.HOUR_OF_DAY) * 60 + now.get(Calendar.MINUTE);
            boolean known = now.getTimeInMillis() > CLOCK_SET; // unknown time counts as day: too bright beats stuck dark
            boolean night = known && (from <= to ? m >= from && m < to : m >= from || m < to);

            // Look again at the next switch. A clock change also brings us back here.
            Calendar next = (Calendar) now.clone();
            int at = night ? to : from;
            next.set(Calendar.HOUR_OF_DAY, at / 60); next.set(Calendar.MINUTE, at % 60); next.set(Calendar.SECOND, 0); next.set(Calendar.MILLISECOND, 0);
            if (!next.after(now)) next.add(Calendar.DATE, 1);
            PendingIntent pi = PendingIntent.getBroadcast(c, 0, new Intent(c, Dimmer.class), PendingIntent.FLAG_UPDATE_CURRENT);
            ((AlarmManager) c.getSystemService(Context.ALARM_SERVICE)).setExact(AlarmManager.RTC_WAKEUP, next.getTimeInMillis(), pi);

            if (p.contains("night") && p.getBoolean("night", false) == night) return;
            int current = Settings.System.getInt(c.getContentResolver(), Settings.System.SCREEN_BRIGHTNESS, DAY_LEVEL);
            boolean wasDimmed = p.getBoolean("dimmed", false);
            int day = wasDimmed ? p.getInt("day", DAY_LEVEL) : current;
            if (wasDimmed && !night && p.contains("night")) level = current; // a real morning, not a new schedule sent by adb
            Settings.System.putInt(c.getContentResolver(), Settings.System.SCREEN_BRIGHTNESS, night ? level : day);
            p.edit().putInt("day", day).putInt("level", level).putBoolean("dimmed", night).putBoolean("night", night).commit();
            Log.i(TAG, (night ? "night" : "day") + ", brightness " + (night ? level : day) + ", next switch " + next.getTime());
        } catch (RuntimeException e) { // e.g. permission missing: never let dimming take the home app down
            Log.w(TAG, "could not set brightness", e);
        }
    }
}
