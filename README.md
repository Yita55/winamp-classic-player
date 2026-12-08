# Winamp Classic 播放器（網頁版 + Python PyQt6 桌面版）

本專案依經典 Winamp Classic 三層堆疊介面製作，同時提供 **純前端網頁版（可直接本機測試或部署 IIS）** 與 **Python PyQt6 桌面版（支援打包成單檔 `.exe`）**。

## 目錄結構

```text
pythonMp3/
├── web/                      # 純前端網頁版（HTML/CSS/JS + Web Audio API）
│   ├── index.html            # 主頁面（雙擊可直接在本機瀏覽器開啟）
│   ├── style.css             # Winamp Classic 復古介面樣式
│   ├── app.js                # Web Audio 10 段 EQ、頻譜分析儀、拖曳播放與清單邏輯
│   ├── web.config            # IIS 靜態網站與音訊 MIME 設定
│   └── music/playlist.json   # IIS 伺服器預設歌單設定檔（選用）
└── desktop/                  # Python PyQt6 桌面版
    ├── winamp_player.py      # 無邊框 Winamp 桌面播放器主程式
    ├── run.bat               # 一鍵啟動桌面版
    └── build_exe.bat         # 使用 PyInstaller 打包成單檔 WinampClassic.exe
```

---

## 一、網頁版使用方式（`web/`）

### 1. 本機快速測試
- 直接雙擊開啟 `web/index.html`（或用任何靜態伺服器開啟 `web/` 目錄）。
- 首次開啟內建一段 16 秒合成示範音軌，按下 **播放（▶）** 即可直接體驗頻譜、跑馬燈與 10 段等化器效果。
- **播放自己的 MP3**：
  - 直接將電腦中的 **MP3 / WAV / FLAC / OGG / M4A 檔案或整個資料夾** 拖曳進瀏覽器視窗；或
  - 點擊上方 **「開啟本機 MP3」／「開啟音樂資料夾」**，或播放器上的 **⏏**、清單下方的 **ADD** 按鈕。

### 2. 部署到 IIS Server
1. 將整個 `web/` 資料夾內容複製到 IIS 站台目錄（例如 `C:\inetpub\wwwroot\winamp`）。
2. 目錄內已包含 `web.config`，會自動設定 `index.html` 為預設文件並補齊 `.mp3` / `.wav` / `.ogg` / `.flac` / `.m4a` / `.json` MIME 類型。
3. **若想在 IIS 伺服器上預掛歌單（選用）**：
   - 將 MP3 放入 `web/music/` 資料夾中，並編輯 `web/music/playlist.json`：
     ```json
     {
       "tracks": [
         { "title": "歌手 - 歌名", "url": "music/song1.mp3" },
         { "title": "另一首歌", "url": "music/song2.mp3" }
       ]
     }
     ```
   - 網頁透過 HTTP/HTTPS 開啟時若偵測到 `tracks` 非空即自動載入，也可從播放清單底部 `ADD → 載入伺服器歌單` 手動載入。

---

## 二、Python PyQt6 桌面版使用方式（`desktop/`）

### 1. 直接執行
- 雙擊 `desktop/run.bat`，或在終端機執行：
  ```powershell
  python desktop/winamp_player.py
  ```
- 所需套件（已安裝）：`PyQt6`、`mutagen`（免安裝 `ffmpeg`，直接透過 Windows 原生媒體引擎播放）。

### 2. 操作特色
- 按住任一視窗標題列（`WINAMP` / `WINAMP EQUALIZER` / `WINAMP PLAYLIST`）可自由拖曳整個無邊框播放器。
- 直接從 Windows 檔案總管將 MP3 檔案或整個音樂資料夾拖曳進視窗即可加入並播放。
- 點擊右上角 `▪` 可切換 **視窗永遠置頂**；點擊 `EQ` / `PL` 可收合或展開對應面板。
- 點擊頻譜畫面可切換 **經典柱狀頻譜／綠色示波器**；點擊時間數字可切換 **已播放／剩餘時間**。

### 3. 打包成單檔 `.exe`
- 雙擊執行 `desktop/build_exe.bat`，完成後會在 `desktop/dist/WinampClassic.exe` 產生單檔執行檔。

---

## 快捷鍵（兩版本通用）

| 按鍵 | 功能 |
| :--- | :--- |
| `Z` | 上一首 |
| `X` | 播放 |
| `C` | 暫停／繼續 |
| `V` | 停止 |
| `B` | 下一首 |
| `L` | 開啟本機 MP3 檔案 |
| `S` | 切換隨機播放（SHUFFLE） |
| `R` | 切換循環播放（REPEAT） |
| `Space` | 播放／暫停切換 |
| `Delete` | 移除播放清單中選取的曲目 |
