# ATAK UAS Tool 13 的 QR Code 設定

此格式根據測試裝置（SM-S9260、ATAK 5.7.0.17）上 `com.atakmap.android.uastool.plugin` 13.0.6 的「Save Preferences」匯出檔核對，並於 2026-11-28 以 `tak://` 連結在同一台裝置上實機匯入，再由 UAS Tool 實際發布串流到測試用的 MediaMTX。隨附的《UAS Tool Plugin Guide》只說明手動的 Save Preferences 與 Load Preferences，沒有列出這個 QR Code 佈建流程。

## 入口與檔案格式

UAS Tool 沒有自己的 URI scheme。它的偏好設定存放在 ATAK 的預設 SharedPreferences 群組 `com.atakmap.app.civ_preferences`，所以由 ATAK Core 的 `tak:` 連結匯入標準 `.pref` 檔案：

```text
tak://com.atakmap.app/import?url=<完整百分比編碼的 HTTP(S) 設定檔 URL>
```

設定檔 URL 的路徑必須以 `.pref` 結尾。ATAK 依副檔名選擇匯入器，匯入時把檔案複製到 `atak/config/prefs/`，再交給 `PreferenceControl` 套用。分享頁的 URL 是 `http://takbox.local:<port>/d/<token>/uas-tool.pref`。

RTSP-Push 使用下列 key。通訊埠是字串，不是整數：

```xml
<?xml version='1.0' encoding='utf-8'?>
<preferences>
  <preference version="1" name="com.atakmap.app.civ_preferences">
    <entry key="uastool.pref_video_broadcast_destination" class="class java.lang.String">RTSP-Push (Video Management System)</entry>
    <entry key="uastool.pref_video_dest_ip" class="class java.lang.String">takbox.local</entry>
    <entry key="uastool.pref_video_dest_port" class="class java.lang.String">8554</entry>
    <entry key="uastool.pref_broadcast_ssl" class="class java.lang.Boolean">false</entry>
    <entry key="uastool.pref_video_broadcast_path" class="class java.lang.String">live/device/drone-01</entry>
    <entry key="uastool.pref_video_dest_username" class="class java.lang.String">device-0a1b2c3d4e5f</entry>
    <entry key="uastool.pref_video_dest_password" class="class java.lang.String">[由媒體登錄檔產生]</entry>
    <entry key="uastool.pref_rtsp_observer_url_reliable" class="class java.lang.Boolean">true</entry>
    <entry key="uastool.pref_video_observer_url" class="class java.lang.String">rtsp://...</entry>
    <entry key="uastool.pref_last_saved_RTSP_Observer_URL" class="class java.lang.String">rtsp://...</entry>
  </preference>
</preferences>
```

| Key | UAS Tool 設定頁欄位 | 說明 |
|---|---|---|
| `uastool.pref_video_broadcast_destination` | Video Broadcast Destination | 固定為 `RTSP-Push (Video Management System)` |
| `uastool.pref_video_dest_ip` | Video Destination IP Address | 主機名稱或 IP |
| `uastool.pref_video_dest_port` | Video Destination Port | UAS Tool 預設 `1935`；MediaMTX RTSP 為 `8554` |
| `uastool.pref_broadcast_ssl` | Use SSL | `true` 時以 RTSPS 發布；UAS Tool 不驗證伺服器憑證 |
| `uastool.pref_video_broadcast_path` | Video Broadcast Identifier | 完整 Stream Path，UAS Tool 不會附加 `VIDEO_1` |
| `uastool.pref_video_dest_username` | Video Destination Username | |
| `uastool.pref_video_dest_password` | Video Destination Password | 產生器一律寫入這個 key；沒有密碼時寫入空字串，清掉前一份設定留下的密碼 |
| `uastool.pref_rtsp_observer_url_reliable` | Reliable P2P Connection (tcp) | 從 APK 字串與匯入結果推定，未逐一對照勾選框 |
| `uastool.pref_video_observer_url` | Video Observer URL | 匯入不會觸發 UAS Tool 重新計算，必須一併寫入 |
| `uastool.pref_last_saved_RTSP_Observer_URL` | 無 | UAS Tool 為 RTSP-Push 記住的 Observer URL，與上一列寫入相同的值 |

Observer URL 的格式是 `rtsp://<user>:<password>@<host>:<port>/<path>?tcp`。UAS Tool 把發布帳密放進這個網址，並隨 CoT 廣播給觀察者，所以一般設備的發布密碼會被同一 TAK 網路上的成員看到。

## 由控制台建立

1. 開啟 `MediaMTX 管理 → 其他設備`，或由 `引導式佈建 → MediaMTX Advanced → 一般設備` 建立新設備。
2. 在設備的「連線資訊」按「顯示連線資訊」。
3. 在 **ATAK UAS Tool** 卡片按「建立 UAS Tool 設定 QR」。
4. 用手機相機掃描，點開完整的 `tak://` 連結，在 ATAK 的 **Import** 視窗選 **Yes**。

每按一次會建立一筆新分享，種類顯示為「UAS Tool 設定」，20 分鐘或 3 次下載後失效。停用設備或重設密碼會停止該設備所有尚未失效的 UAS Tool 分享。

設定檔固定使用 RTSP `8554` 且不啟用 SSL，因為 ATAK 5.7 的 Video Alias 不能播放 RTSPS。

## 由命令列建立

```powershell
python ./scripts/build_uas_tool_pref.py --host takbox.local --stream-path live/device/drone-01 --username device-0a1b2c3d4e5f --password-file ./runtime/secrets/device-password --allow-http-password --profile-url http://takbox.local:10065/d/TOKEN/uas-tool.pref
```

輸出在 `runtime/packages/uas-tool/`：`uas-tool.pref`、`uas-tool-setup-uri.txt` 與 `uas-tool-setup.png`。省略 `--username` 與 `--password-file` 可產生不含帳密的設定檔，供允許匿名發布的路徑使用。加上 `--broadcast-size 1280x720 --broadcast-bitrate 2000` 可一併指定解析度與位元率；`--ssl` 改用 RTSPS `8322`。

## 匯入後的行為

- UAS Tool 設定頁立即顯示新值，不需要重新啟動 ATAK 或套件。
- ATAK 把匯入的檔案留在 `atak/config/prefs/uas-tool.pref`。再次匯入會覆寫同名檔案。
- 匯入只會寫入檔案內的 key，不會刪除或改動其他 key。實測匯入只含主機、通訊埠、帳號與密碼 4 個 key 的檔案後，匯出檔的 22 個 key 中只有這 4 個改變。
- 只更新部分 key 時，Video Observer URL 與 Video Broadcast Destination 不會跟著改，所以產生器一律寫入完整的一組。
- 少量、不含密碼的設定也可以直接用 `tak://com.atakmap.app/preference?key1=...&type1=string&value1=...`，不必下載檔案。

## 解析度與位元率

`build_uas_tool_pref.py` 的 `--broadcast-size` 與 `--broadcast-bitrate` 是選用參數。省略時設定檔不含這兩個 key，裝置沿用原本的設定。控制台的「建立 UAS Tool 設定 QR」不寫入這兩個 key。

| Key | 可用的值 |
|---|---|
| `uastool.pref_broadcast_size` | `320x240`、`640x480`、`1280x720`、`1920x1080` |
| `uastool.pref_video_broadcast_bitrate` | `400`、`700`、`900`、`2000`、`3000`（kbps）；選單以外的數值如 `1500` 也會生效 |

以 1280x720、30 fps、約 2500 kbps 的來源實測：

| 設定 | 實際發布 |
|---|---|
| `320x240`，`900` | 320x180 |
| `640x480`，`900` | 640x360 |
| `1280x720`，`900` | 1280x720，約 1230 kbps |
| `1920x1080`，`900` | 1280x720（不放大） |
| `1280x720`，`400` | 約 580 kbps |
| `1280x720`，`700` | 約 980 kbps |
| `1280x720`，`1500` | 約 1790 kbps |
| `1280x720`，`2000` | 約 2390 kbps |
| `1280x720`，`3000` | 約 2830 kbps |

流量是 MediaMTX 收到的平均值，含 MPEG-TS 與 RTP 的額外負擔。UAS Tool 維持來源的長寬比。

其他廣播參數的 key（`uastool.pref_auto_broadcast`、`uastool.pref_auto_broadcast_interval`、`uastool.pref_raw_video_rebroadcast`、`uastool.pref_chat_on_start`）產生器不寫入。

## 協定與串流格式

UAS Tool 的 RTSP-Push 只會使用 RTSP：

| 通訊埠與 Use SSL | 結果 | MediaMTX 的紀錄 |
|---|---|---|
| RTSP `8554`，Use SSL 關 | 成功 | `rtspSession` 發布中 |
| RTSPS `8322`，Use SSL 開 | 成功 | `rtspsSession` 發布中 |
| RTMP `1935`，Use SSL 關 | 失敗 | `invalid rtmp version (79)` |
| RTMPS `1936`，Use SSL 開 | 失敗 | TLS 連線後 `invalid rtmp version (79)` |
| RTSP `8554`，受保護路徑，帶帳密 | 成功 | 發布中 |
| RTSP `8554`，受保護路徑，不帶帳密 | 失敗 | 連線後被伺服器關閉 |

- UAS Tool 對 RTMP 通訊埠送出的是 RTSP 的 `OPTIONS`（79 是字母 `O`）。它的預設通訊埠 `1935` 不代表支援 RTMP。
- RTSPS 測試使用自簽憑證，UAS Tool 仍然連線並發布，所以它不驗證伺服器憑證。
- 發布的串流是單一 MPEG-TS 軌道，內含 H.264（High profile）影像與 KLV 中繼資料。MediaMTX 把它列為 `MPEG-TS`，不是 `H264`。ATAK 的 Video Alias、HLS 或 WebRTC 能否播放這種軌道沒有測試。
- SRT 與 UDP 廣播沒有測試。

## 驗證狀態

實機測試在 2026-11-28 進行。測試伺服器是獨立啟動的 `bluenviron/mediamtx:1.21.1-ffmpeg` 容器，不是本專案的 Compose 堆疊；影像來源是容器內 ffmpeg 產生的測試畫面，由 UAS Tool 的 Generic 平台讀取後再廣播。手機經 USB 的 `adb reverse` 連到伺服器，不是經由熱點與 `takbox.local`。

| 項目 | 狀態 |
|---|---|
| `/preference` 寫入 UAS Tool 的 key | 已實機驗證 |
| `/import` 匯入 `build_uas_tool_pref.py` 產生的 `.pref` | 已實機驗證，匯入後的匯出檔包含全部 10 個 key |
| 匯入只更新檔案內的 key | 已實機驗證 |
| 寫入設定後由 UAS Tool 實際發布串流到 MediaMTX | 已實機驗證 RTSP 與 RTSPS；設定以 `/preference` 寫入 |
| 帶帳密發布 | 已實機驗證；帳密以 `/preference` 寫入，不是由含帳密的設定檔匯入 |
| 解析度與位元率 | 已實機驗證；值以 `/preference` 寫入 |
| 分享頁的 `uas` 分享、QR Code 與下載次數 | 只有單元測試；尚未以執行中的分享頁實機掃描 |
| 連接實際航空器的廣播 | 未驗證 |
| SRT、UDP 廣播 | 未驗證 |

以 `/import` 匯入會改變 `uastool.generic.pref_src_uri` 的 `.pref` 時，ATAK 在特定條件下會當掉（曾打開 Generic 影像畫面，且之後切換過平台）；條件與對照測試見 atak_docs 的 `docs/atak-qr-code-import/guides/uas-tool-preferences.md`。本專案產生的設定檔不寫入平台與 Generic 影像來源的 key，不會觸發這個問題。
