#!/bin/bash
# Build photo-frame-home.apk. Usage: ./build.sh JDK_FOLDER ANDROID_23_PLATFORM_FOLDER BUILD_TOOLS_34_FOLDER
# Signs with frame.keystore beside this file (made on first run); Android only accepts updates signed with the same key.
set -e
cd "$(dirname "$0")"; export JAVA_HOME="$1"; J="$1/bin"; JAR="$2/android.jar"; T="$3"; O=out; mkdir -p $O/classes
"$J/javac" -nowarn -source 8 -target 8 -bootclasspath "$JAR" -d $O/classes src/com/photoframe/home/*.java
"$J/java" -cp "$T/lib/d8.jar" com.android.tools.r8.D8 --min-api 23 --lib "$JAR" --output $O $O/classes/com/photoframe/home/*.class
"$T/aapt" package -f -M AndroidManifest.xml -I "$JAR" -F $O/raw.apk
(cd $O && "$T/aapt" add raw.apk classes.dex)
"$T/zipalign" -f 4 $O/raw.apk $O/aligned.apk
[ -f frame.keystore ] || "$J/keytool" -genkeypair -keystore frame.keystore -storepass photoframe -keypass photoframe -alias frame -keyalg RSA -keysize 2048 -validity 20000 -dname "CN=Photo Frame Home"
"$J/java" -jar "$T/lib/apksigner.jar" sign --ks frame.keystore --ks-pass pass:photoframe --min-sdk-version 23 --out photo-frame-home.apk $O/aligned.apk
"$J/java" -jar "$T/lib/apksigner.jar" verify --min-sdk-version 23 --print-certs photo-frame-home.apk | head -2
rm -r $O; rm -f photo-frame-home.apk.idsig
