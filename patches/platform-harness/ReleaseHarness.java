package com.earthunlock.releaseharness;

import android.app.Activity;
import android.app.Instrumentation;
import android.content.Context;
import android.content.pm.PackageManager;
import android.content.SharedPreferences;
import android.database.Cursor;
import android.database.sqlite.SQLiteDatabase;
import android.database.sqlite.SQLiteOpenHelper;
import android.database.sqlite.SQLiteException;
import android.os.Bundle;
import java.lang.reflect.*;
import java.security.MessageDigest;
import java.nio.charset.StandardCharsets;
import java.util.*;

public final class ReleaseHarness extends Instrumentation {
    private Bundle args;
    private Context ctx;
    private Class<?> storeClass, pointClass;
    private Constructor<?> pointConstructor;
    private Method recordMethod;
    private SharedPreferences fixture;
    private static final double[][] POINTS = {
        {36.12,128.34,5,1700000000000L},
        {36.12009,128.34,5,1700000008000L},
        {36.12018,128.34008,5,1700000016000L},
        {36.12618,128.34008,6,1700000056000L},
        {36.12018,128.34008,5,1700000096000L},
        {0.001,179.9998,5,1700000400000L},
        {0.001,-179.9998,5,1700000410000L},
        {80.0000,10.0000,5,1700000700000L},
        {80.00005,10.0002,5,1700000710000L}
    };
    @Override public void onCreate(Bundle arguments) {
        super.onCreate(arguments); args = arguments; start();
    }
    @Override public void onStart() {
        Bundle result = new Bundle();
        try {
            ctx=getTargetContext();
            storeClass=type("TrackStore"); pointClass=type("TrackPoint");
            pointConstructor=pointClass.getDeclaredConstructor(double.class,double.class,float.class,long.class);
            pointConstructor.setAccessible(true);
            recordMethod=storeClass.getDeclaredMethod("recordAndReveal",pointClass,double.class);
            recordMethod.setAccessible(true);
            fixture=ctx.getSharedPreferences("platform_release_fixture",Context.MODE_PRIVATE);
            String mode=args.getString("mode");
            String version=ctx.getPackageManager().getPackageInfo(ctx.getPackageName(),0).versionName;
            if ("seed".equals(mode)) {
                require("0.10.53".equals(version),"seed version mismatch");
                seed();
                // Synthetic existing-user preferences; production data is never involved.
                require(ctx.getSharedPreferences("my_earth_recording_resume",Context.MODE_PRIVATE).edit()
                    .putBoolean("boot_resume_opt_in_v1",true).putBoolean("recording_requested",false).commit(),
                    "seed resume prefs failed");
                result.putString("stream","\nPASS: old app baseline seeded and golden records saved\n");
            } else if ("seed58".equals(mode) || "seed65".equals(mode) || "seed66".equals(mode)) {
                require(("seed66".equals(mode)?"0.10.66":"seed65".equals(mode)?"0.10.65":"0.10.58").equals(version),"direct seed version mismatch");
                try(SQLiteOpenHelper st=open()){
                    require(stat(st,"count").intValue()==0,"seed must start empty");
                    for(double[] p:POINTS) record(st,p);
                    st.getWritableDatabase().execSQL("UPDATE points SET new_area_m2=NULL WHERE _id<=3");
                }
                verifyNewSegment();
                verifyTimelineStorage();
                try(SQLiteOpenHelper st=open()){
                    save(st,"polish");
                    require(st.getReadableDatabase().getVersion()==(("seed65".equals(mode)||"seed66".equals(mode))?8:7),"prior schema mismatch");
                    require(fixture.edit().putString("polish_daily",dailyFingerprint(st)).commit(),"Snapshot failed");
                }
                require(ctx.getSharedPreferences("my_earth_recording_resume",Context.MODE_PRIVATE).edit()
                    .putBoolean("boot_resume_opt_in_v1",true).putBoolean("recording_requested",false).commit(),
                    "seed preferences failed");
                result.putString("stream","\nPASS: signed prior release baseline old history, zero and unknown daily area, and stopped intent saved\n");
            } else if ("verify".equals(mode)) {
                require("0.10.54".equals(version),"update version mismatch");
                verifyUpgrade();
                require("complete".equals(ctx.getSharedPreferences("my_earth_first_run",Context.MODE_PRIVATE)
                    .getString("setup_state_v1","")), "Existing install must not receive onboarding");
                require(ctx.getSharedPreferences("my_earth_recording_resume",Context.MODE_PRIVATE)
                    .getBoolean("boot_resume_opt_in_v1",false),"Existing auto-resume setting changed");
                require("SmokeTest".equals(ctx.getSharedPreferences("earth_unlock_profile",Context.MODE_PRIVATE)
                    .getString("nickname","")), "Existing nickname changed");
                require("en".equals(ctx.getSharedPreferences("app_settings",Context.MODE_PRIVATE)
                    .getString("app_language","")), "Existing language changed");
                require(!ctx.getSharedPreferences("my_earth_cloud_backup",Context.MODE_PRIVATE)
                    .getBoolean("enabled",false),"Backup enabled without consent");
                verifyResources();
                verifyContours();
                verifyNewSegment();
                verifyTimelineStorage();
                result.putString("stream","\nPASS: existing GPS records, explored cells, area/distance, transaction rollback, OAuth resources, contour topology no artificial gap after reboot, and timeline migration/first reveal area\n");
            } else if ("snapshot1054".equals(mode)) {
                require("0.10.54".equals(version),"snapshot version mismatch");
                try(SQLiteOpenHelper st=open()){
                    save(st,"polish");
                    require(st.getReadableDatabase().getVersion()==7,"Unexpected timeline schema");
                    require(fixture.edit().putString("polish_daily",dailyFingerprint(st)).commit(),"Snapshot save failed");
                }
                result.putString("stream","\nPASS: actual 0.10.54 historical and newly recorded daily area snapshot saved\n");
            } else if ("verifyPolish".equals(mode)) {
                require("0.10.55".equals(version) || "0.10.56".equals(version) || "0.10.57".equals(version) || "0.10.58".equals(version) || "0.10.59".equals(version) || "0.10.67".equals(version),"direct upgrade version mismatch");
                try(SQLiteOpenHelper st=open()){
                    check(st,"polish");
                    require(st.getReadableDatabase().getVersion()==(("0.10.59".equals(version)||"0.10.67".equals(version))?8:7),"Unexpected additive timeline schema");
                    require(dailyFingerprint(st).equals(fixture.getString("polish_daily","")),"Daily area/null/segment history changed");
                }
                require("complete".equals(ctx.getSharedPreferences("my_earth_first_run",Context.MODE_PRIVATE)
                    .getString("setup_state_v1","")),"Existing install must not receive onboarding");
                require("SmokeTest".equals(ctx.getSharedPreferences("earth_unlock_profile",Context.MODE_PRIVATE)
                    .getString("nickname","")),"Existing nickname changed");
                require("en".equals(ctx.getSharedPreferences("app_settings",Context.MODE_PRIVATE)
                    .getString("app_language","")),"Existing language changed");
                require(ctx.getSharedPreferences("my_earth_recording_resume",Context.MODE_PRIVATE)
                    .getBoolean("boot_resume_opt_in_v1",false),"Existing auto-resume setting changed");
                require(!ctx.getSharedPreferences("my_earth_cloud_backup",Context.MODE_PRIVATE)
                    .getBoolean("enabled",false),"Backup enabled without consent");
                verifyResources();
                result.putString("stream","\nPASS: actual signed upgrade history, distance, area, all daily contributions and segment boundaries, account settings and schema preserved\n");
            } else if ("verifyTimelineRestore".equals(mode)) {
                require("0.10.67".equals(version),"restore fixture version mismatch");
                verifyTimelineRestore();
                result.putString("stream","\nPASS: restored real synthetic history into independent SQLite, duplicate retry preserved distance, map and live baseline unchanged\n");
            } else if ("previewKo".equals(mode) || "previewEn".equals(mode)) {
                require("0.10.67".equals(version),"preview version mismatch");
                require(ctx.getSharedPreferences("app_settings",Context.MODE_PRIVATE).edit()
                    .putString("app_language","previewKo".equals(mode)?"ko":"en").commit(),"Test language switch failed");
                result.putString("stream","\nPASS: isolated preview language preference set\n");
            } else if ("verifyFreshSkip".equals(mode)) {
                require("0.10.67".equals(version),"fresh version mismatch");
                require("complete".equals(ctx.getSharedPreferences("my_earth_first_run",Context.MODE_PRIVATE)
                    .getString("setup_state_v1","")), "Skipped setup must be persisted");
                require(!ctx.getSharedPreferences("my_earth_recording_resume",Context.MODE_PRIVATE)
                    .getBoolean("boot_resume_opt_in_v1",false), "Skipped auto-resume was enabled");
                require(!ctx.getSharedPreferences("my_earth_recording_resume",Context.MODE_PRIVATE)
                    .getBoolean("recording_requested",false), "Skipped setup requested recording");
                require(!ctx.getSharedPreferences("my_earth_cloud_backup",Context.MODE_PRIVATE)
                    .getBoolean("enabled",false), "Skipped backup was enabled");
                require(!ctx.getSharedPreferences("my_earth_privacy",Context.MODE_PRIVATE)
                    .getBoolean("location_disclosure_accepted_v1",false), "Skipped location was consented");
                result.putString("stream","\nPASS: all skipped setup options remain off; setup completion persists\n");
            } else if ("verifyDenied".equals(mode)) {
                require("0.10.67".equals(version),"denied version mismatch");
                require(!ctx.getSharedPreferences("my_earth_recording_resume",Context.MODE_PRIVATE)
                    .getBoolean("boot_resume_opt_in_v1",false),"Denied permission enabled auto-resume without consent");
                require(!ctx.getSharedPreferences("my_earth_recording_resume",Context.MODE_PRIVATE)
                    .getBoolean("recording_requested",false),"Denied permission requested recording");
                require(ctx.checkSelfPermission(android.Manifest.permission.ACCESS_FINE_LOCATION)!=PackageManager.PERMISSION_GRANTED,
                    "Denied location was unexpectedly granted");
                result.putString("stream","\nPASS: denied location leaves reboot opt-in and recording off\n");
            } else if ("verifyFreshSetup".equals(mode)) {
                require("0.10.67".equals(version),"fresh setup version mismatch");
                require("complete".equals(ctx.getSharedPreferences("my_earth_first_run",Context.MODE_PRIVATE)
                    .getString("setup_state_v1","")), "Setup completion missing");
                require(ctx.getSharedPreferences("my_earth_recording_resume",Context.MODE_PRIVATE)
                    .getBoolean("boot_resume_opt_in_v1",false), "Explicit auto-resume consent missing");
                require(!ctx.getSharedPreferences("my_earth_recording_resume",Context.MODE_PRIVATE)
                    .getBoolean("recording_requested",false), "Setup started recording without user action");
                require(!ctx.getSharedPreferences("my_earth_cloud_backup",Context.MODE_PRIVATE)
                    .getBoolean("enabled",false), "Google cancellation enabled backup");
                require(ctx.getSharedPreferences("my_earth_privacy",Context.MODE_PRIVATE)
                    .getBoolean("location_disclosure_accepted_v1",false), "Location consent missing");
                require(ctx.checkSelfPermission(android.Manifest.permission.ACCESS_FINE_LOCATION)
                    == PackageManager.PERMISSION_GRANTED,"Precise permission missing");
                require(ctx.checkSelfPermission(android.Manifest.permission.ACCESS_BACKGROUND_LOCATION)
                    == PackageManager.PERMISSION_GRANTED,"Background permission missing");
                result.putString("stream","\nPASS: actual onboarding permissions and explicit consent persisted without starting recording\n");
            } else if ("verifyDepartureAnchor".equals(mode)) {
                require("0.10.67".equals(version),"anchor storage version mismatch");
                verifyDepartureAnchor();
                result.putString("stream","\nPASS: actual SQLite measured parking anchor adds zero distance/area; departure adds only observed new leg\n");
            } else if ("verifyParkingRoute".equals(mode)) {
                require("0.10.67".equals(version),"parking route version mismatch");
                verifyParkingRoute();
                result.putString("stream","\nPASS: actual five-minute parking departure anchor persisted with zero area and first new leg\n");
            } else if ("verifyUpdateFix".equals(mode)) {
                require("0.10.67".equals(version),"live update test version mismatch");
                try (SQLiteOpenHelper st = open()) {
                    try (Cursor c=st.getReadableDatabase().rawQuery("SELECT COUNT(*) FROM points WHERE lat BETWEEN 36.25019 AND 36.25081 AND lon BETWEEN 128.47019 AND 128.47081",null)) {
                        require(c.moveToFirst() && c.getInt(0)>=2,"Fewer than two fresh fixes persisted after package replacement");
                    }
                }
                SharedPreferences pref=ctx.getSharedPreferences("my_earth_recording_resume",Context.MODE_PRIVATE);
                require(!pref.getBoolean("recording_requested",true),"Explicit stop not persisted");
                require(pref.getBoolean("boot_resume_opt_in_v1",false),"Opt-in lost");
                result.putString("stream","\nPASS: real upgrade persisted new GPS fix and explicit stop\n");
            } else if ("verifyRebootFix".equals(mode)) {
                require("0.10.67".equals(version),"reboot test version mismatch");
                verifyRebootFix();
                result.putString("stream","\nPASS: fresh GPS fix persisted after real reboot; stopped recording intent is false\n");
            } else throw new IllegalArgumentException("Unknown mode "+mode);
            finish(Activity.RESULT_OK,result);
        } catch (Throwable e) {
            result.putString("stream","\nFAIL: "+android.util.Log.getStackTraceString(e)+"\n");
            finish(Activity.RESULT_CANCELED,result);
        }
    }
    private Class<?> type(String name) throws Exception {
        return Class.forName("com.earthunlock.app."+name,true,ctx.getClassLoader());
    }
    private void require(boolean b,String msg) { if(!b) throw new AssertionError(msg); }
    private SQLiteOpenHelper open() throws Exception {
        Constructor<?> c=storeClass.getDeclaredConstructor(Context.class); c.setAccessible(true);
        return (SQLiteOpenHelper)c.newInstance(ctx);
    }
    private void record(SQLiteOpenHelper s,double[] p) throws Exception {
        recordMethod.invoke(s,pointConstructor.newInstance(p[0],p[1],(float)p[2],(long)p[3]),12.0);
    }
    private Number stat(SQLiteOpenHelper s,String method) throws Exception {
        Method m=storeClass.getDeclaredMethod(method);m.setAccessible(true);return (Number)m.invoke(s);
    }
    private String fingerprint(SQLiteOpenHelper s) throws Exception {
        MessageDigest md=MessageDigest.getInstance("SHA-256");
        SQLiteDatabase db=s.getReadableDatabase();
        try(Cursor c=db.rawQuery("SELECT cell_x,cell_y FROM explored_cells ORDER BY cell_x,cell_y",null)){
            while(c.moveToNext()) md.update((c.getLong(0)+":"+c.getLong(1)+"\n").getBytes(StandardCharsets.UTF_8));
        }
        try(Cursor c=db.rawQuery("SELECT lat,lon,accuracy,time FROM points ORDER BY time,_id",null)){
            while(c.moveToNext()) md.update((Double.doubleToLongBits(c.getDouble(0))+":"+Double.doubleToLongBits(c.getDouble(1))+":"+Float.floatToIntBits(c.getFloat(2))+":"+c.getLong(3)+"\n").getBytes(StandardCharsets.UTF_8));
        }
        StringBuilder b=new StringBuilder();for(byte v:md.digest()) b.append(String.format(Locale.US,"%02x",v&255));return b.toString();
    }
    private String dailyFingerprint(SQLiteOpenHelper st) throws Exception {
        MessageDigest md=MessageDigest.getInstance("SHA-256");
        try(Cursor c=st.getReadableDatabase().rawQuery(
            "SELECT _id,starts_segment,new_area_m2 FROM points ORDER BY _id",null)){
            while(c.moveToNext()) md.update((c.getLong(0)+":"+c.getInt(1)+":"+
                (c.isNull(2)?"null":Long.toString(Double.doubleToLongBits(c.getDouble(2))))+"\n")
                .getBytes(StandardCharsets.UTF_8));
        }
        return Arrays.toString(md.digest());
    }
    private void save(SQLiteOpenHelper s,String prefix) throws Exception {
        long cells=stat(s,"exploredCellCount").longValue();require(cells>0,"No explored cells");
        require(fixture.edit().putInt(prefix+"points",stat(s,"count").intValue())
            .putLong(prefix+"cells",cells).putString(prefix+"hash",fingerprint(s))
            .putLong(prefix+"area",Double.doubleToLongBits(stat(s,"exploredAreaSquareMeters").doubleValue()))
            .putLong(prefix+"distance",Double.doubleToLongBits(stat(s,"distanceMeters").doubleValue())).commit(),"Fixture commit failed");
    }
    private void check(SQLiteOpenHelper s,String prefix) throws Exception {
        require(stat(s,"count").intValue()==fixture.getInt(prefix+"points",-1),"point count changed");
        require(stat(s,"exploredCellCount").longValue()==fixture.getLong(prefix+"cells",-1),"cell count changed");
        require(fingerprint(s).equals(fixture.getString(prefix+"hash","")),"record or cell coordinate fingerprint changed");
        require(Math.abs(stat(s,"exploredAreaSquareMeters").doubleValue()-Double.longBitsToDouble(fixture.getLong(prefix+"area",0)))<0.00001,"area changed");
        require(Math.abs(stat(s,"distanceMeters").doubleValue()-Double.longBitsToDouble(fixture.getLong(prefix+"distance",0)))<0.000001,"distance changed");
    }
    private void seed() throws Exception {
        try(SQLiteOpenHelper s=open()){
            require(stat(s,"count").intValue()==0,"seed requires isolated empty history");
            for(double[] p:POINTS) record(s,p);save(s,"full");
        }
        require(ctx.deleteDatabase("earth_explorer.db"),"failed to reset synthetic database");
        try(SQLiteOpenHelper s=open()){
            for(int i=0;i<3;i++) record(s,POINTS[i]);save(s,"initial");
        }
    }
    private void verifyUpgrade() throws Exception {
        try(SQLiteOpenHelper s=open()){
            check(s,"initial");
            try(Cursor c=s.getReadableDatabase().rawQuery("SELECT COUNT(*) FROM points WHERE new_area_m2 IS NULL",null)){
                require(c.moveToFirst()&&c.getInt(0)==3,"Historical points must retain unknown reveal area");
            }
            double initialArea=stat(s,"exploredAreaSquareMeters").doubleValue();
            for(int i=3;i<POINTS.length;i++)record(s,POINTS[i]);
            check(s,"full");
            try(Cursor c=s.getReadableDatabase().rawQuery("SELECT SUM(new_area_m2), COUNT(new_area_m2) FROM points",null)){
                require(c.moveToFirst()&&c.getInt(1)==POINTS.length-3,"New records have no exact reveal contribution");
                require(Math.abs(c.getDouble(0)-(stat(s,"exploredAreaSquareMeters").doubleValue()-initialArea))<0.0001,
                    "New daily area does not match actual first-time revealed cell area");
            }
            SQLiteDatabase db=s.getWritableDatabase();
            db.execSQL("UPDATE app_stats SET distance_meters=NULL,last_lat=NULL,last_lon=NULL,last_accuracy=NULL,last_time=NULL,explored_area_m2=NULL WHERE _id=1");
            check(s,"full");
            db.execSQL("CREATE TRIGGER platform_abort BEFORE INSERT ON explored_cells BEGIN SELECT RAISE(ABORT,'regression test'); END");
            boolean failed=false;
            try {record(s,new double[]{80.00010,10.00040,5,1700000720000L});}
            catch(InvocationTargetException e) {if(e.getCause() instanceof SQLiteException) failed=true;else throw e;}
            finally {db.execSQL("DROP TRIGGER platform_abort");}
            require(failed,"Injected SQLite failure not triggered");check(s,"full");
        }
        try(SQLiteOpenHelper s=open()){check(s,"full");}
    }
    private void verifyNewSegment() throws Exception {
        try(SQLiteOpenHelper s=open()) {
            double distance=stat(s,"distanceMeters").doubleValue();
            int count=stat(s,"count").intValue();
            Method newSegment=storeClass.getDeclaredMethod("recordAndRevealNewSegment",pointClass,double.class);
            newSegment.setAccessible(true);
            // About 111 m from the old last point, within ordinary interpolation limits.
            newSegment.invoke(s,pointConstructor.newInstance(80.00105,10.0002,5f,1700000730000L),12.0);
            require(stat(s,"count").intValue()==count+1,"New segment point must persist");
            require(Math.abs(stat(s,"distanceMeters").doubleValue()-distance)<0.000001,"Distance across interrupted segment was counted");
            SQLiteDatabase db=s.getWritableDatabase();
            long middleY=Math.round(6371000.0*Math.toRadians(80.00055)/5.0);
            long x=Math.round(6371000.0*Math.toRadians(10.0002)/5.0);
            try(Cursor c=db.rawQuery("SELECT COUNT(*) FROM explored_cells WHERE cell_x=? AND cell_y=?",new String[]{Long.toString(x),Long.toString(middleY)})){
                require(c.moveToFirst()&&c.getInt(0)==0,"Unobserved gap was falsely revealed");
            }
            try(Cursor c=db.rawQuery("SELECT starts_segment FROM points ORDER BY time DESC,_id DESC LIMIT 1",null)){
                require(c.moveToFirst()&&c.getInt(0)==1,"Segment marker was not persisted");
            }
            db.execSQL("UPDATE app_stats SET distance_meters=NULL,last_lat=NULL,last_lon=NULL,last_accuracy=NULL,last_time=NULL WHERE _id=1");
            require(Math.abs(stat(s,"distanceMeters").doubleValue()-distance)<0.000001,"Distance rebuild ignored segment boundary");
        }
    }
    private void verifyTimelineStorage() throws Exception {
        try(SQLiteOpenHelper s=open()) {
            long now=System.currentTimeMillis();
            Method start=storeClass.getDeclaredMethod("recordAndRevealNewSegment",pointClass,double.class);
            start.setAccessible(true);
            double initialArea=stat(s,"exploredAreaSquareMeters").doubleValue();
            start.invoke(s,pointConstructor.newInstance(36.141,128.361,5f,now-20000),12.0);
            record(s,new double[]{36.1411,128.361,5,now-10000});
            // Another visit to the same location must NOT count already revealed cells.
            record(s,new double[]{36.1411,128.361,5,now});
            SQLiteDatabase db=s.getReadableDatabase();
            try(Cursor c=db.rawQuery("SELECT new_area_m2 FROM points ORDER BY time DESC,_id DESC LIMIT 1",null)){
                require(c.moveToFirst()&&!c.isNull(0)&&c.getDouble(0)==0.0,"Revisit must report exact zero new area");
            }
            try(Cursor c=db.rawQuery("SELECT SUM(new_area_m2) FROM points WHERE time>=?",new String[]{Long.toString(now-20000)})){
                require(c.moveToFirst()&&Math.abs(c.getDouble(0)-(stat(s,"exploredAreaSquareMeters").doubleValue()-initialArea))<0.0001,
                    "New area must equal exact unique cell contribution");
            }
        }
    }
    private Method methodStarting(String name,Class<?>... params) throws Exception {
        for(Method m:storeClass.getDeclaredMethods()) if((m.getName().equals(name)||m.getName().startsWith(name+"$"))&&!m.isSynthetic()&&!m.isBridge()&&!m.getName().contains("$lambda")&&java.util.Arrays.equals(m.getParameterTypes(),params)) {
            m.setAccessible(true);return m;
        }
        throw new NoSuchMethodException(name);
    }
    private void verifyTimelineRestore() throws Exception {
        Context isolated=ctx.createDeviceProtectedStorageContext();
        isolated.deleteDatabase("earth_explorer.db");
        Constructor<?> constructor=storeClass.getDeclaredConstructor(Context.class);
        constructor.setAccessible(true);
        Method upper=methodStarting("timelineBackupUpper");
        Method page=methodStarting("timelineBackupPage",long.class,long.class);
        Method merge=methodStarting("mergeTimelineBackup",List.class);
        Method day=methodStarting("timelineDay",java.time.LocalDate.class,java.time.ZoneId.class);
        Method last=storeClass.getMethod("lastPoint");
        java.time.ZoneId zone=java.time.ZoneId.of("UTC");
        try(SQLiteOpenHelper source=open();SQLiteOpenHelper restore=(SQLiteOpenHelper)constructor.newInstance(isolated)) {
            long end=((Number)upper.invoke(source)).longValue();
            List<?> records=(List<?>)page.invoke(source,0L,end);
            require(records.size()==stat(source,"count").intValue(),"Incomplete backup fixture");
            require(((Number)merge.invoke(restore,records)).intValue()==records.size(),"Missing restored rows");
            require(((Number)merge.invoke(restore,records)).intValue()==0,"Duplicate restore");
            require(((Number)merge.invoke(source,records)).intValue()==0,"Local source duplicated");
            require(stat(restore,"count").intValue()==0 && last.invoke(restore)==null,"Restore modified live GPS baseline");
            require(stat(restore,"exploredCellCount").longValue()==0,"Timeline restore modified fog cells");
            require(Math.abs(stat(restore,"distanceMeters").doubleValue()-stat(source,"distanceMeters").doubleValue())<0.00001,
                "Restored cumulative distance differs");
            try(Cursor c=source.getReadableDatabase().rawQuery("SELECT DISTINCT time/86400000 FROM points",null)) {
                while(c.moveToNext()) {
                    java.time.LocalDate date=java.time.LocalDate.ofEpochDay(c.getLong(0));
                    require(day.invoke(source,date,zone).equals(day.invoke(restore,date,zone)),"Daily restored route or statistics differs");
                }
            }
            require(((List<?>)page.invoke(restore,0L,100000L)).isEmpty(),"Imported tracks exposed for re-upload");
            record(restore,new double[]{36.1,128.1,5,System.currentTimeMillis()});
            require(stat(restore,"count").intValue()==1,"Recording after restore failed");
        } finally {isolated.deleteDatabase("earth_explorer.db");}
    }
    private void verifyDepartureAnchor() throws Exception {
        // Independent test database; do not change the user's seeded baseline.
        Context isolated=ctx.createDeviceProtectedStorageContext();
        isolated.deleteDatabase("earth_explorer.db");
        Constructor<?> ctor=storeClass.getDeclaredConstructor(Context.class);
        ctor.setAccessible(true);
        try(SQLiteOpenHelper st=(SQLiteOpenHelper)ctor.newInstance(isolated)) {
            long ts=1700000000000L;
            record(st,new double[]{36.15,128.35,5,ts});
            double area=stat(st,"exploredAreaSquareMeters").doubleValue();
            double before=stat(st,"distanceMeters").doubleValue();
            Method anchor=storeClass.getDeclaredMethod("recordDepartureAnchor",pointClass);
            anchor.setAccessible(true);
            // A 9m offset is outside the new bounded tolerance; reject without mutation.
            try {
                anchor.invoke(st,pointConstructor.newInstance(36.15009,128.35,5f,ts+295000));
                throw new AssertionError("Far anchor was accepted");
            } catch (java.lang.reflect.InvocationTargetException e) {
                require(e.getCause() instanceof IllegalArgumentException,"Wrong rejection for far anchor");
            }
            // Measured ~5.6m GPS offset with 5m reported uncertainty; zero distance/area.
            anchor.invoke(st,pointConstructor.newInstance(36.15005,128.35,5f,ts+300000));
            require(stat(st,"distanceMeters").doubleValue()==before,"Stationary anchor counted movement");
            require(stat(st,"exploredAreaSquareMeters").doubleValue()==area,"Stationary anchor revealed map");
            try(Cursor c=st.getReadableDatabase().rawQuery("SELECT starts_segment,new_area_m2 FROM points ORDER BY time DESC LIMIT 1",null)) {
                require(c.moveToFirst()&&c.getInt(0)==1&&c.getDouble(1)==0.0,"Anchor missing zero-area segment mark");
            }
            record(st,new double[]{36.15024,128.35,5,ts+307000});
            double delta=stat(st,"distanceMeters").doubleValue()-before;
            require(delta>20 && delta<22,"Wrong distance for observed departure: "+delta);
            Method day=methodStarting("timelineDay",java.time.LocalDate.class,java.time.ZoneId.class);
            Object detail=day.invoke(st,java.time.Instant.ofEpochMilli(ts).atZone(java.time.ZoneOffset.UTC).toLocalDate(),java.time.ZoneOffset.UTC);
            require(detail!=null,"No daily detail");
        } finally { isolated.deleteDatabase("earth_explorer.db"); }
    }

    private void verifyParkingRoute() throws Exception {
        // Real injected GPS trip, parking, and restart on the signed APK.
        try(SQLiteOpenHelper st=open()) {
            SQLiteDatabase db=st.getReadableDatabase();
            try(Cursor c=db.rawQuery("SELECT count(*) FROM points WHERE lat BETWEEN 36.20019 AND 36.20081 AND lon BETWEEN 128.40019 AND 128.40081",null)) {
                require(c.moveToFirst()&&c.getInt(0)>=3,"Initial real drive did not persist");
            }
            // The one-minute signal stop was at .2004/.4004. Require a real
            // connected outgoing fix, not a new segment or only later points.
            try(Cursor c=db.rawQuery("SELECT count(*) FROM points WHERE lat BETWEEN 36.20046 AND 36.20061 AND lon BETWEEN 128.40046 AND 128.40061 AND starts_segment=0",null)) {
                require(c.moveToFirst()&&c.getInt(0)>0,"Signal departure did not persist a connected fix");
            }
            // Require a measured parking endpoint, followed by a connected
            // outgoing GPS row; a missing marker or synthetic long connector fails.
            boolean found=false;
            try(Cursor c=db.rawQuery("SELECT lat,lon,time,starts_segment,new_area_m2 FROM points WHERE lat BETWEEN 36.20019 AND 36.20151 AND lon BETWEEN 128.40019 AND 128.40151 ORDER BY time,_id",null)) {
                long prior=0, markTime=0;
                while(c.moveToNext()){
                    double lat=c.getDouble(0),lon=c.getDouble(1);
                    long t=c.getLong(2);
                    boolean atPark=Math.abs(lat-36.2008)<0.000035&&Math.abs(lon-128.4008)<0.000035;
                    if(atPark&&c.getInt(3)==1&&!c.isNull(4)&&c.getDouble(4)==0.0&&prior>0&&t-prior>120000) markTime=t;
                    if(markTime>0&&lat>36.20083&&lon>128.40083&&c.getInt(3)==0&&t-markTime<=20000) found=true;
                    prior=t;
                }
            }
            require(found,"No measured zero-area parking anchor followed by a connected departure point");
            try(Cursor c=db.rawQuery("SELECT count(*) FROM points WHERE lat BETWEEN 36.20109 AND 36.20151 AND lon BETWEEN 128.40109 AND 128.40151",null)){
                require(c.moveToFirst()&&c.getInt(0)>=2,"Departure did not persist multiple GPS fixes");
            }
        }
    }

    private void verifyRebootFix() throws Exception {
        try(SQLiteOpenHelper s=open()) {
            SQLiteDatabase db=s.getReadableDatabase();
            try(Cursor c=db.rawQuery("SELECT COUNT(*) FROM points WHERE lat BETWEEN 36.1404 AND 36.1408 AND lon BETWEEN 128.3604 AND 128.3608",null)){
                require(c.moveToFirst()&&c.getInt(0)>0,"No fresh GPS point at the post-reboot location");
            }
        }
        SharedPreferences prefs=ctx.getSharedPreferences("my_earth_recording_resume",Context.MODE_PRIVATE);
        require(!prefs.getBoolean("recording_requested",true),"Explicit stop did not persist");
        require(prefs.getBoolean("boot_resume_opt_in_v1",false),"Opt-in did not persist");
    }

    private void verifyResources() {
        int id=ctx.getResources().getIdentifier("default_web_client_id","string",ctx.getPackageName());
        require(id!=0 && ctx.getString(id).endsWith(".apps.googleusercontent.com"),"OAuth resource removed");
        id=ctx.getResources().getIdentifier("project_id","string",ctx.getPackageName());
        require(id!=0 && "my-earth-a73cb".equals(ctx.getString(id)),"Firebase project resource changed");
    }
    private void verifyContours() throws Exception {
        Class<?> cell=type("ExploredCell"), contours=type("FogContours"),shapeClass=type("FogContours$Shape");
        Constructor<?> c=cell.getDeclaredConstructor(double.class,double.class,int.class);c.setAccessible(true);
        List<Object> cells=new ArrayList<>();
        long gx=Math.round(6371000.0*Math.toRadians(128.34)/5),gy=Math.round(6371000.0*Math.toRadians(36.12)/5);
        for(int dx=-5;dx<=5;dx++)for(int dy=-5;dy<=5;dy++)if(Math.abs(dx)>1||Math.abs(dy)>1) cells.add(c.newInstance((double)(gx+dx),(double)(gy+dy),1));
        cells.add(c.newInstance((double)(gx+9),(double)gy,1));
        Method build=null;for(Method m:contours.getDeclaredMethods())if(m.getName().startsWith("build")&&m.getParameterCount()==1&&m.getReturnType()==shapeClass){build=m;break;}
        require(build!=null,"Contour build method absent");build.setAccessible(true);
        Object instance=null;if(!Modifier.isStatic(build.getModifiers())){Field field=contours.getDeclaredField("INSTANCE");field.setAccessible(true);instance=field.get(null);}
        Object shape=build.invoke(instance,cells);Method getRings=shapeClass.getDeclaredMethod("getRings");getRings.setAccessible(true);
        List<?> rings=(List<?>)getRings.invoke(shape);
        require(rings!=null&&rings.size()==3,"Expected exterior, hole and standalone cell, got "+(rings==null?"null":rings.size()));
    }
}



