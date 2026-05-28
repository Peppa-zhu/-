# 视频音频提取器

一个简单的 Windows 桌面小工具：粘贴一个或多个视频链接，选择输出文件夹，然后批量提取 MP3 音频。

## 运行方式

在当前目录打开 PowerShell，执行：

```powershell
python app.py
```

也可以直接运行已经打包好的 exe。这个版本已经内置 `yt-dlp` 和 `ffmpeg`，其他 Windows 电脑一般不需要再单独安装依赖：

```powershell
.\dist\视频音频提取器.exe
```

## 依赖

源码运行时，程序会调用系统 PATH 中的：

- `yt-dlp`
- `ffmpeg`

你已经通过 winget 安装过的话，一般可以直接运行。如果程序提示找不到依赖，请先在 PowerShell 中确认：

```powershell
yt-dlp --version
ffmpeg -version
```

## 使用步骤

1. 粘贴 http/https 开头的视频链接。
2. 需要多个视频时，点击“新增”添加更多链接框。
3. 点击“浏览...”选择输出文件夹。
4. 点击“开始提取 MP3”。
5. 等待日志显示批量提取结果。

第一版暂不处理需要登录、会员权限或批量下载的情况。

## 打包 exe

如果修改了 `app.py`，可以重新打包。下面的命令会把 `yt-dlp.exe` 和 `ffmpeg.exe` 一起打进 exe：

```powershell
python -m PyInstaller --noconfirm --clean --onefile --windowed --name "视频音频提取器" --add-binary "C:\Users\hych1\AppData\Local\Microsoft\WinGet\Packages\yt-dlp.yt-dlp_Microsoft.Winget.Source_8wekyb3d8bbwe\yt-dlp.exe;tools" --add-binary "C:\Users\hych1\AppData\Local\Microsoft\WinGet\Packages\Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe\ffmpeg-8.1.1-full_build\bin\ffmpeg.exe;tools" app.py
```

打包结果会生成在 `dist` 文件夹中。
