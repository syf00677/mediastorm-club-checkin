# S Movies 2.4.4 lite 国内镜像

只下载这一个文件双击即可（bat 会从国内镜像下载、校验 SHA-256、解压并启动）：

```
https://gh-proxy.com/https://raw.githubusercontent.com/syf00677/mediastorm-club-checkin/master/s-movies-2.4.4-lite/S-Movies-2.4.4-lite.bat
```

- lite zip：1,192,155 字节，SHA-256 `1dd279cf8f4218ccee76cf4867a202ed1138bb0c0994b3883e7f20549b793e2b`
- 需要 .NET 8 Desktop Runtime x64 + WebView2 Runtime；缺运行库时 bat 会弹窗并复制下载地址。
- 首次用内置播放器时会提示下载 libmpv 组件（约 32MB，gh-proxy 镜像 + SHA-256 校验）；完整版 zip 已内置 libmpv 且不需要 .NET。
- 2.4.4：选源弹窗三路合并（本地 + PanSou 14 源网盘分享 + Knaben/Torrentio 磁力）、深色影院 UI、评分修复、在线字幕（assrt/SubHD）、内嵌字幕轨探测、libmpv 内置播放器。
