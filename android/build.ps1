$ErrorActionPreference='Stop'
$project=Split-Path -Parent $PSScriptRoot
Set-Location (Join-Path $project 'work/android')
$bin='./jdk17.0.21_1/bin'
$tools='./android-15'
function Check-NativeResult {if($LASTEXITCODE -ne 0){throw "命令失败，代码 $LASTEXITCODE"}}
New-Item -ItemType Directory -Force classes,dex,include,lib/arm64-v8a | Out-Null
New-Item -ItemType Directory -Force res/drawable-nodpi,res/values,res/mipmap-anydpi-v26 | Out-Null
Copy-Item ../../assets/logo.png res/drawable-nodpi/
Copy-Item ../../android/res/mipmap-anydpi-v26/ic_launcher.xml res/mipmap-anydpi-v26/
Copy-Item ../../android/res/values/colors.xml res/values/
Copy-Item "$bin/../include/jni.h" include
Copy-Item ../../android/jni/scan.c,../../android/jni/jni_md.h include
Set-Content include/stdio.h -Value '' -Encoding ascii
& ./compiler/ziglang/zig.exe clang -cc1 -triple aarch64-unknown-linux-android30 -emit-obj -O2 -mrelocation-model pic -ffreestanding -I include -I compiler/ziglang/lib/include include/scan.c -o scan.o
Check-NativeResult
& "$tools/lld-bin/lld.exe" -flavor gnu -shared -z max-page-size=16384 -soname libscan.so --no-undefined scan.o -o lib/arm64-v8a/libscan.so
Check-NativeResult
& "$tools/aapt2.exe" compile --dir res -o resources.zip
Check-NativeResult
& "$tools/aapt2.exe" link -I android-35/android.jar --manifest ../../android/AndroidManifest.xml --java gen -o shell.apk resources.zip
Check-NativeResult
& "$bin/javac.exe" -encoding UTF-8 --release 11 -classpath 'android-35/android.jar;classes.jar' -d classes gen/cn/shiguang/local/R.java ../../android/src/Meta.java ../../android/src/Main.java
Check-NativeResult
& "$bin/jar.exe" --create --file program.jar -C classes .
Check-NativeResult
& "$bin/java.exe" -cp android-15/lib/d8.jar com.android.tools.r8.D8 --release --min-api 30 --lib android-35/android.jar --output dex program.jar classes.jar
Check-NativeResult
& "$bin/jar.exe" uf shell.apk -C dex classes.dex lib/arm64-v8a/libscan.so
Check-NativeResult
& "$tools/zipalign.exe" -P 16 -f 4 shell.apk aligned.apk
Check-NativeResult
$keyRoot=Join-Path $project '.android-signing'
$key=Join-Path $keyRoot 'release.p12'
$pass=Join-Path $keyRoot 'release.dpapi'
if(!(Test-Path $keyRoot)){
    New-Item -ItemType Directory $keyRoot | Out-Null
    Set-Content -LiteralPath (Join-Path $keyRoot '.gitignore') -Value '*' -Encoding ascii
    $secret=ConvertTo-SecureString ([Convert]::ToBase64String([Security.Cryptography.RandomNumberGenerator]::GetBytes(36))) -AsPlainText -Force
    ConvertFrom-SecureString $secret | Set-Content -LiteralPath $pass
}else{
    $secret=ConvertTo-SecureString (Get-Content -LiteralPath $pass)
}
$apk='../../ImageShift-3.1.1-arm64-v8a.apk'
try{
    $env:SHIGUANG_KEY=[Net.NetworkCredential]::new('',$secret).Password
    if(!(Test-Path $key)){
        & "$bin/keytool.exe" -genkeypair -keystore $key -storetype PKCS12 -storepass:env SHIGUANG_KEY -keypass:env SHIGUANG_KEY -alias shiguang -keyalg RSA -keysize 3072 -validity 10000 -dname 'CN=ImageShift Local Build'
        Check-NativeResult
    }
    & "$bin/java.exe" -jar android-15/lib/apksigner.jar sign --ks $key --ks-key-alias shiguang --ks-pass env:SHIGUANG_KEY --v4-signing-enabled false --out $apk aligned.apk
    Check-NativeResult
}finally{$env:SHIGUANG_KEY=$null}
& "$bin/java.exe" -jar android-15/lib/apksigner.jar verify --verbose $apk
Check-NativeResult
& "$tools/zipalign.exe" -c -P 16 4 $apk
Check-NativeResult
& "$tools/aapt.exe" dump badging $apk | Select-String 'package:|sdkVersion|native-code|uses-permission|application-label:|launchable-activity:'
Check-NativeResult
