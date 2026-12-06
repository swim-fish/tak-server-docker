# 版本、通訊埠與上游套件

以下是 2026-09-25 專案設定及實測版本。主機位址由 Git 忽略的 `.env` 中 `TAK_BIND_IP` 設定，允許來源網段由 `TAK_ALLOWED_SUBNET` 設定；未設定時採預設熱點值。主機通訊埠覆寫以 [compose.yaml](../../compose.yaml) 為準。

## 版本

| 元件 | 版本或依據 |
| --- | --- |
| 官方套件 | `takserver-docker-hardened-5.9-RELEASE-24.zip` |
| TAK／資料庫映像標籤 | `takserver-hardened:5.9-release-24`／`takserver-db-hardened:5.9-release-24` |
| OpenLDAP（選用，`ldap` profile） | 官方套件 `takserver-ldap-5.9-RELEASE-24.zip`；映像標籤 `takserver-ldap:5.9-release-24`；只接內部網路，不發布通訊埠 |
| XMPP（選用，`xmpp` profile） | `prosodyim/prosody:13.0`，以 digest 固定；映像內 OpenSSL 3.5 |
| TAK 執行環境 | Java 25；資料庫套件為 PostgreSQL 18／PostGIS 3.6 |
| Mumble 映像 | `mumblevoip/mumble-server:v1.5.915-1` |
| MediaMTX 映像 | `bluenviron/mediamtx:1.21.1`；測試使用 `1.21.1-ffmpeg` |
| Android 實測 | ATAK-CIV `5.7.0.15` release；Vx `2.1.0 (20251122) - [5.6.0]` |

Vx 標籤中的 `[5.6.0]` 是套件標示；與 ATAK 5.7 的可用性以本次實測為限，不保證其他版本組合。官方一般版、hardened 版或既有 5.7 資料庫間的升級，不在全新建置驗收範圍。`5.8-RELEASE-92` 升到 `5.9-RELEASE-24` 的步驟與結果見[升級計畫](../plans/takserver-5.9-release-24-upgrade.md)；前一次 `5.8-RELEASE-84` 升到 `5.8-RELEASE-92` 見[前次升級計畫](../plans/takserver-5.8-release-92-upgrade.md)。

## 網路預設值

下表為快速對照；完整的 TCP／UDP 連線方向、WebRTC 預覽與 Windows 防火牆範圍見[通訊埠與連線方向](../network/ports-and-protocols.md)。

| 用途 | 主機端 | 容器端／說明 |
| --- | --- | --- |
| Wi-Fi／Windows 行動熱點 | `.env` 的 `TAK_BIND_IP`／`TAK_ALLOWED_SUBNET`；預設 `192.168.137.1`／`192.168.137.0/24` | 裝置需在允許子網路內 |
| 名稱 | `takbox.local` | mDNS 指向主機 LAN IP |
| TAK CoT TLS | `8089/TCP` | `8089/TCP` |
| TAK 管理 API | `8443/TCP` | `8443/TCP`，使用管理用戶端憑證；ATAK Data Packages 會連向主機 `8443` |
| Mumble | `40000/TCP`、`40000/UDP` | `64738/TCP`、`64738/UDP` |
| MediaMTX RTSP | `8554/TCP` | TCP 控制與 interleaved 媒體；Windows Docker Desktop UDP 限制，不開 RTP／RTCP UDP |
| MediaMTX RTSPS | `8322/TCP` | TLS 控制與 TCP 媒體；不開 SRTP／SRTCP UDP |
| 公開 WebRTC 觀看 | `8889/TCP`，綁定 `TAK_BIND_IP` | 匿名 viewer gateway；控制台預覽另綁 Windows loopback |
| 公開 WebRTC ICE | `8189/TCP`、`8189/UDP`，綁定 `TAK_BIND_IP` | Viewer 媒體連線；需與 `8889/TCP` 一起驗證 |
| 控制台即時預覽 | `127.0.0.1:8890/TCP`、`127.0.0.1:8190/TCP/UDP` | 僅 Windows 本機；與公開觀看分開 |
| 分享下載與 QR | `10065/TCP`，綁定 `TAK_BIND_IP` | 容器端 `8765/TCP`；僅在 `sharing` profile 啟動 |
| 控制台管理 | `127.0.0.1:10066/TCP` | 容器端 `8766/TCP`；Windows 管理 worker 由登入後排程啟動 |
| XMPP（選用，`xmpp` profile） | `5222/TCP`，綁定 `TAK_BIND_IP` | STARTTLS；TAK Chat 使用，見 [XMPP 服務](../xmpp/tak-chat.md) |
| PostgreSQL | 不發布 | `5432/TCP`，限 `tak-backend` |
| mDNS | `5353/UDP` | Windows multicast，非 Compose port mapping |

`64400` 是歷史測試通訊埠。`40000` 避開 Windows 預設動態範圍 `49152–65535`，但仍須檢查實際占用及排除區間，不能保證所有主機都可使用。

此主機的 Windows 排除範圍曾包含 `8443`、`8765`、`8766`；重開機釋放 `8443` 後，目前 `.env` 將 TAK HTTPS 映射回 `8443`，分享與管理頁維持 `10065`、`10066`。未建立 `.env` 時，Compose 使用原始主機通訊埠。ATAK Data Packages 已實測固定連向 `takbox.local:8443`，不能只調整 Docker 映射就視為下載可用。

`8446` 與 Federation 通訊埠仍未發布。MediaMTX 的 TCP 入口已由 Android 確認可達；UDP 對外媒體尚待實機驗收，見[MediaMTX 實測](../validation/2026-09-23-mediamtx.md)。

## 上游套件與本專案的差異

- 官方 `docker/Dockerfile.hardened-takserver` 與 `Dockerfile.hardened-takserver-db` 是建置來源；完整 `vendor/` 不提交版控。
- 本專案以 `bootstrap_local.py` 讀取官方 `tak/CoreConfig.example.xml` 產生部署設定，沒有實作原始計畫的 `cert-init`、`cert-stage`、`tak-config-init` 服務。
- `docker/db-entrypoint.sh` 處理資料庫啟動，`config/tak/pg_hba.conf` 限制資料庫存取；Compose 設定 Java heap 與自己的健康檢查。
- 憑證格式與 CA 信任鏈參考官方 `makeRootCa.sh`、`makeCert.sh`，詳見[憑證頁](../security/certificates.md)。

舊計畫記錄的工具版本、registry 問題及未採用的 wrapper 設計保存在[原始建置計畫](../archive/original-deployment-plan.md)，不是現行環境的必要條件。
