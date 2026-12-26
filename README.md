<div align="center">
  <img src="assets/imageshift-mark.png" width="104" alt="ImageShift">
  <h1>ImageShift</h1>
  <p><strong>在 Windows 和 Android 上离线批量转换 JPG ⇄ HEIC</strong></p>
  <p>Offline JPG ⇄ HEIC conversion with EXIF preservation and OPPO HDR support.</p>
  <p><a href="https://github.com/SilenceMu/ImageShift/releases/latest">下载最新版</a> · <a href="#快速开始">快速开始</a> · <a href="docs/BUILD.md">从源码构建</a> · <a href="https://github.com/SilenceMu/ImageShift/issues">反馈问题</a></p>
</div>

ImageShift 可以把手机相册里的 JPG 批量转为 HEIC，也可以将 HEIC 转为更便于分享的 JPG。转换在本机完成，开始前会统计可处理的照片，并列出实况、同名冲突和其他无法处理的项目。

| 平台 | 安装包 | 使用方式 |
| --- | --- | --- |
| Windows x64 | [ImageShift 3.1 便携版](https://github.com/SilenceMu/ImageShift/releases/download/v3.1.1/ImageShift-3.1.exe) | 双击运行，无需另外安装 Python。EXE 未做 Authenticode 签名。 |
| Android 11+ · ARM64 | [ImageShift 3.1.1 APK](https://github.com/SilenceMu/ImageShift/releases/download/v3.1.1/ImageShift-3.1.1-arm64-v8a.apk) | 用系统文件夹选择器授权相册目录。3.1.1 更新了自适应启动图标。 |

## 快速开始

1. 选择 **JPG → HEIC** 或 **HEIC → JPG**，再选择照片文件夹。Windows 支持拖入目录和扫描子目录。Android 只扫描所选文件夹的当前层。
2. 先点 **抽样试转**，最多处理 6 张。试转忽略最低节省限制，不移动原片。建议包含横图、竖图和 HDR 照片。
3. 在目标设备检查方向、拍摄时间、位置和高光。Windows 双击成功行可同步缩放对比 SDR 主图。判断 HDR 效果请使用支持该格式的手机相册。
4. 确认预检结果和路径后开始批量转换。预检显示候选数，实际成功数取决于编码器、空间、节省门槛和回读结果。

> **备份规则**　Windows 正式转换会将成功写出并校验通过的原片移到备份目录。Android 可以关闭移动，系统不支持移动时原片保留。试转、识别出的实况、同名冲突、未达到节省门槛、失败和未处理的原片不移动。停止不会撤销此前已完成的转换。

## JPG → HEIC

![Windows 版 JPG 转 HEIC 队列、画质和预检设置](docs/screenshots/to-heic.png?v=3.1)

Windows 默认 Q65，最低节省 10%。另外可选 Q50、Q75 和严格无损。严格无损会核对解码后的 RGB 像素，文件可能显著变大，也无法恢复 JPEG 原始码流。Android 使用手机编码器，提供 88、95、100 三档，均为有损编码，质量刻度与桌面版不同。

## HEIC → JPG

![Windows 版 HEIC 转 JPG 的逐张变化率与汇总](docs/screenshots/to-jpg.png)

JPG 默认 Q95。**变化率 =（输出大小 − 原大小）÷ 原大小 × 100%**，正值表示增大。总体变化率按成功照片的总字节数计算。两张截图来自 Windows 界面，使用演示文件名、路径和数据。

## HDR 与元数据

- 针对 OPPO Find X8 Ultra 的 MPF 增益图、私有尾部和 EXIF UserComment 标记做了适配。桌面版输出的对照样片在 ColorOS 17.0.2 上确认了 HDR 标识与高亮显示。其他机型和相册可能仅显示 SDR。
- Windows 支持 EXIF、ICC 和文件修改时间校验，部分私有数据可通过“提取附加数据”导出。照片可能保留 GPS 和设备信息，公开分享前请检查。
- Android 版的检测与元数据逻辑经过样片交叉验证，尚未完成真机端到端测试。移动端解码到 sRGB，不能保证原色域、文件修改时间或所有辅助图均保留。单张限制 80 MiB 和 6000 万像素，建议前台运行。
- 收藏、编辑历史和相册数据库记录不保证迁移。备份也会占空间，界面中的体积差不包含备份。请先预留输出空间，保留独立备份。

## 目录与报告

Windows 的源目录、输出目录和备份目录须彼此独立，备份与源目录在同一磁盘。转换会保持相对路径，输出 CSV 报告。Android 每批在所选目录下新建带时间戳的输出文件夹，重复运行可能产生重复结果。

## 项目结构

| 目录 | 内容 |
| --- | --- |
| [windows/](windows/) | 桌面端源码、Python 依赖与 EXE 打包脚本 |
| [android/](android/) | Android 源码、JNI、资源和 APK 构建脚本 |
| [assets/](assets/) | 双平台共用图标与首页缩略图 |
| [docs/](docs/) | 构建指南、界面截图与第三方许可 |

## 贡献与许可

提交问题时请附版本、机型、系统版本、转换方向和复现步骤。请勿直接公开带有定位或私人内容的原片、日志和密钥。

ImageShift 原创源码采用 [MIT 许可证](LICENSE)。依赖及其二进制文件保留各自许可，详见 [第三方声明](docs/THIRD_PARTY.md) 和 [许可文本](docs/NOTICES.txt)。
