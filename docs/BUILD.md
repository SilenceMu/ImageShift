# 从源码构建

以下步骤以 Windows x64 和 PowerShell 7 为例。在本仓库根目录执行。两个平台的构建产物都保存在仓库根目录，临时文件存放在 work/ 下。签名私钥、测试相册和第三方工具链不在仓库中。

## Windows

安装带 pip 的 Python 3.12 x64。创建虚拟环境后，在同一窗口运行：

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r windows/requirements.txt
python windows/app.py --self-test
python windows/app.py
.\windows\build.cmd
.\ImageShift-3.1.exe --self-test
```

自测在临时目录验证 OPPO 标记、严格无损转换、备份与 HEIC 回转 JPG。正常结束时退出码为 0。建议在新建的测试目录下准备少量照片副本，分别验证跳过、同名冲突和备份。

## Android ARM64

使用 JDK 17、Android SDK Platform 35、Build Tools 35.0.0、AndroidX HeifWriter 1.1.0 与 Zig 0.13.0 的 Clang。脚本直接调用 aapt2、javac、D8、zipalign 和 apksigner。按下表放置工具，或修改 android/build.ps1 开头的路径以匹配现有环境。

| 位置 | 内容 |
| --- | --- |
| work/android/jdk17.0.21_1 | [Corretto 17](https://aws.amazon.com/corretto/) JDK 根目录，包含 bin 和 include |
| work/android/android-35 | Android SDK 的 platforms/android-35，包含 android.jar |
| work/android/android-15 | Android SDK 的 build-tools/35.0.0，包含 aapt2.exe、lld-bin 和 lib |
| work/android/classes.jar | 从 [HeifWriter AAR](https://dl.google.com/dl/android/maven2/androidx/heifwriter/heifwriter/1.1.0/heifwriter-1.1.0.aar) 解压 classes.jar |
| work/android/compiler/ziglang | Zig 编译器和 lib 目录 |

```powershell
py -3.12 -m pip install --target work/android/compiler ziglang==0.13.0
.\android\build.ps1
```

首次构建在 .android-signing 下生成本地签名和 Windows 用户绑定的加密口令。不要提交此目录或将它与安装包一起分享。自行签名的 APK 无法覆盖安装项目发布者的签名包。输出文件为 ImageShift-3.1.1-arm64-v8a.apk。

## 实现入口

| 文件 | 职责 |
| --- | --- |
| windows/app.py / windows/engine.py | 桌面 UI、预检、HEIC 编码、像素和元数据回读 |
| windows/oppo.py / windows/reverse.py | OPPO 私有索引、增益图与 MPF 双图 JPEG |
| android/src/Main.java / android/src/Meta.java | Android 系统文件夹选择器、编解码和元数据 |
| android/jni/scan.c / android/jni/jni_md.h | ARM64 实况与 HDR 标记检测 |
| android/AndroidManifest.xml / android/res/ / assets/logo.png | Android 配置与启动图标 |

不同 HEIC 编码器可能输出不同的文件大小。请勿把预检成功、读取到增益图或 SDR 指标等同于手机已正确显示 HDR。
