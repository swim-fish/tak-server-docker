# 驗證索引

本區保存特定日期、版本與環境的證據，不等於每次啟動都重新驗證。日常操作以[文件首頁](../README.md)所列說明為準；目前版本／通訊埠以[參考表](../reference/versions-and-ports.md)為準。

## 已有證據

| 項目 | 結果與界線 | 紀錄 |
| --- | --- | --- |
| NFC 交付裝置憑證 DPK | PN532 模擬的 NFC 標籤帶分享頁的 `tak://…/import` 連結，手機經 Tags 交給 ATAK，匯入後連上 `8089`；工作佇列以 `.env` 位址驗證註冊，位址不符時停在未驗證。`/enroll`（無 `8446`）、實體標籤上的 `/import` 與伺服器端讀回連線未測 | [2026-11-20](2026-11-20-nfc-import-dpk.md) |
| `8446` 註冊的完整驗證 | 主堆疊與實驗堆疊量測：三個通訊埠都不符合 CNSA 1.0，`8443` 可設定到符合，`8446`、`8089` 只能部分；CNSA 2.0 在這個版本做不到（伺服器金鑰必須是 RSA，TLS 不能用 ML-DSA）。註冊不檢查金鑰長度（RSA 1024 可連線）；目錄帳號與檔案管理員同名就得到管理員憑證。目錄密碼政策可強制註冊密碼的期限與驗證次數，但管不到已換出的 OAuth 權杖；權杖效期可由 `httpSessionTimeoutMinutes` 縮短。資料庫還原會讓撤銷失效。手機未測 | [2026-12-06](2026-12-06-enrollment-full-verification.md) |
| `8446` 註冊憑證的生命週期 | 測試設定下量測：目錄斷線時 `8446` 註冊與 XMPP 新登入失敗、既有憑證連線不受影響；TAK 列出註冊簽發的憑證，撤銷立即生效並切斷既有連線，不必重啟；同一帳號可無限次重複註冊；刪除目錄密碼後註冊與 XMPP 登入同時失效。手機端的撤銷與到期行為未測 | [2026-12-06](2026-12-06-enrollment-ldap-lifecycle.md) |
| XMPP 服務與 TLS 設定檔 | Prosody 13.0 加上獨立的 ECDSA P-384 與 ML-DSA-87 憑證鏈；`cnsa1`、`pq-hybrid`、`cnsa2` 三種設定檔以 PC 的 OpenSSL 逐項驗證接受與拒絕的組合，登入正常。實機：開啟 `8446` 註冊並讓 XMPP 共用 OpenLDAP 帳號後，手機以註冊連結取得憑證，TAK Chat 不必輸入帳密就登入；這是測試設定，不是預設部署，收發訊息未測 | [2026-12-06](2026-12-06-xmpp-prosody-tls.md) |
| 5.9-RELEASE-24 升級 | 三個映像升到 5.9-RELEASE-24（Java 25）；既有資料庫 schema 由 106 升到 109，設定不變，既有 RSA 3072 憑證可用，TLS 1.3 採用 `X25519MLKEM768`。簽發腳本的終端金鑰改為 RSA 4096，全新建置後 7 張憑證全部是 4096。在全新建置上啟用 LDAP 群組，模擬用戶端拿到目錄群組且互不可見。沒有以 ATAK 連線驗證，沒有測試回復 | [2026-12-06](2026-12-06-release-5.9-r24-upgrade.md) |
| 5.8-RELEASE-92 升級與 OpenLDAP 導入 | TAK Server 與資料庫升到 RELEASE-92；加入官方 LDAP 套件並切換成目錄群組，模擬用戶端與 Android 模擬機通過，目錄內調動群組 4 到 55 秒生效且不重連，切回檔案模式再啟用通過。資料庫是全新初始化，既有資料的升級未測；實體手機、目錄斷線與隔離流程未在 RELEASE-92 重測 | [2026-11-15](2026-11-15-release-92-upgrade-ldap.md) |
| 隔離流程：LDAP 模式與 Android 裝置 | 隔離的八個步驟在 LDAP 模式下成立；模擬機與實體手機各當過被隔離的對象，結果與模擬用戶端一致。手機的 Data Sync 在隔離後仍收到任務變更通知並顯示新檔案的檔名，但下載不到內容，刪除訂閱後停止；聊天雙向送不到；先撤銷、重建輸入埠再踢除後手機連不回來；ATAK 的 Contacts 畫面延遲 3 分鐘以上。任務內非檔案內容、帳號密碼登入的提示未測 | [2026-11-14](2026-11-14-quarantine-ldap-devices.md) |
| OpenLDAP 補測 C2 與批次 D、E | 重建輸入埠可讓 `8089` 不重啟就重新載入 CRL，`8443` 不行；官方 LDAP 套件以非 root、唯讀憑證、收緊 ACL 運作，備份還原通過；管理介面需要可寫入的服務帳號；目錄端鎖定只擋得住帳號密碼登入，擋不住憑證連線。本專案 CA 簽發、Linux 主機、管理介面網頁與 ATAK 畫面未測 | [2026-11-14](2026-11-14-openldap-batch-cde.md) |
| OpenLDAP 補測批次 A、B、C | 目錄與檔案都設隔離群組後，目錄斷線仍隔離；兩個無群組使用者互相可見；`__ANON__` 與被隔離者拿不到其他群組的任務與檔案；TAK 40 分鐘內不會自行重新載入 CRL；強制斷線要用 `subscriptionUid`。隔離後仍會收到已訂閱任務的變更通知，要另外刪除任務訂閱；不重啟重新載入 CRL、LDAP 模式下的 B、C 與實體裝置未測 | [2026-11-14](2026-11-14-openldap-batch-abc.md) |
| 撤銷時機、隔離群組與無群組憑證 | 撤銷要等 TAK 重啟才生效，重啟前新連線仍被接受（檔案與 LDAP 模式相同）；隔離群組不需重啟即可生效，但目錄與檔案兩邊都要改；無群組憑證進入 `__ANON__`；實體裝置與資料包範圍未測 | [2026-11-14](2026-11-14-revocation-quarantine-groupless.md) |
| OpenLDAP 導入第 0 階段 | 官方 LDAP 套件、唯讀服務帳號與 LDAPS 可讓 TAK 依憑證 CN 分配群組；`updateinterval` 單位是秒；目錄斷線時退回檔案群組；模擬用戶端與 Android 模擬機的 ATAK 通過，實體裝置、管理介面寫入與帳號密碼登入未測 | [2026-11-14](2026-11-14-openldap-phase0.md) |
| Windows Docker UDP RTSP | 經 Docker Desktop 發布通訊埠的 RTSP UDP 因來源通訊埠被改寫而逾時；本機改為 TCP-only，UDP 回 `461`、自動協商改用 TCP；ICU 實機待驗 | [2026-10-02](2026-10-02-windows-docker-udp-rtsp.md) |
| NetBird TAK／影音／語音 | 同隊 ICU／ATAK RTSP 觀看通過；語音小隊政策與 Vx VPN 介面已修正，Vx 已確認連線，另回報行動網路可連 Mumble；雙向 PTT／音訊品質待驗 | [2026-10-01](2026-10-01-netbird-tak-media-voice.md) |
| Windows mDNS | 主機與 Android 名稱解析曾通過；仍需在每個部署網段確認 | [2026-09-21](2026-09-21-windows-mdns.md) |
| TAK 與 DPK | 裝置憑證連線、群組與 CRL 撤銷測試 | [2026-09-21](2026-09-21-tak-server-dpk.md) |
| TAK 8443／8089 CRL | 歷史測試曾同時設定兩個 `crlFile`；目前 8443 未設 connector 欄位，但全域第一筆 CRL 仍進入預設 connector，且單張葉憑證撤銷後 8443 新連線遭拒 | [歷史測試](2026-09-23-tak-crl-8443.md)／[前後對照](2026-09-24-qr-e2e-revocation.md)／[程式路徑](2026-09-26-tak-crlfile-source-analysis.md) |
| 用戶端憑證控制台早期測試 | 臨時 CA 完成簽發／撤銷、群組讀回與 Flask 測試；當時尚未執行實機驗收，後續結果見 2026-09-24 紀錄 | [2026-09-23](2026-09-23-client-certificate-console.md) |
| Mumble TLS／頻道 | 服務與頻道可用；早期 40000 測試不可單獨證明 Vx 任務端點已更新 | [2026-09-21](2026-09-21-mumble-server.md) |
| Vx Local SD | 清除設定及重新安裝後仍未建立任務，撤回早期成功判斷 | [2026-09-22](2026-09-22-tak-vx-dpk.md#清除既有設定後重測) |
| Vx Server Download | Vx-only 任務、首次密碼提示、登入及加入頻道成功 | [下載實測](2026-09-22-tak-vx-dpk.md#tak-server-下載實測成功) |
| Vx 行動網路介面判斷 | Vx 2.1.0 在兩個 Cellular 項目且無 Wi-Fi 時移除全部 Cellular，造成 `Auto - Unavailable`；Wi-Fi 比較測試恢復介面與 PTT 狀態，雙向音訊未測試 | [2026-09-30](2026-09-30-vx-cellular-interface-selection.md) |
| Vx 雙頻道 | 早期紀錄只證明兩條 session；使用者後續確認手機的雙頻道語音可用，尚未保存 UDP 與雙向按鍵紀錄 | [早期雙頻道結果](2026-09-22-tak-vx-dpk.md#雙頻道實測結果) |
| TAK／Vx／ICU 分離佈建 | TAK 憑證 QR 成功；Vx QR 一般匯入不建立 Mission，改由 TAK Server Download 建立四頻道並逐一加入；ICU QR 發布 RTSPS 成功 | [2026-09-23](2026-09-23-qr-tak-vx-icu.md) |
| 全新憑證 QR 與撤銷 | 清除 ATAK 資料後重新匯入、Vx 四頻道、ICU RTSPS、CRL 撤銷及實機重連；發現 ATAK Data Packages 需要 8443 可達 | [2026-09-24](2026-09-24-qr-e2e-revocation.md) |
| 中繼 CA 輪替前置驗證 | Root DB 缺少中繼 CA 紀錄；隔離副本補登／撤銷與 OpenSSL 鏈驗證通過，本機快照完成；尚未切換服務 | [2026-09-24](2026-09-24-ca-rotation-preflight.md) |
| CA 輪替前實機與群組基線 | 兩張短效憑證分組簽發並在兩台 Android 連線；同網段標記互見尚需排除本機傳播；群組移除與還原通過 | [2026-09-24](2026-09-24-ca-rotation-device-baseline.md) |
| 中繼 CA 切換與 Root CRL | 新鏈的 A 裝置 ATAK、Vx、8443 套件查詢通過；發布 Root CRL 後仍須移除舊 CA 直接信任錨，8089 才拒絕舊 Alpha TLS 交握 | [2026-09-25](2026-09-25-ca-rotation-cutover.md) |
| 20 分鐘裝置憑證到期 | 到期後 8089 新連線遭拒，既有連線仍可收發；使用者確認 ATAK 直到下次重新連線才無法使用 | [2026-09-26](2026-09-26-certificate-expiry-20m.md) |
| CA 輪替後 8443 舊憑證重測 | 原設定拒絕舊 Alpha；受控測試在第一筆 CRL 載入四份合併檔後，只替換 Root CRL，使舊 Alpha 從 HTTP 200 變成 TLS 遭拒。原設定已還原，不宣稱其已載入 Root CRL | [2026-09-26](2026-09-26-ca-rotation-8443-retest.md) |
| `.env` Wi-Fi 位址與 CA 控制台替換 | Wi-Fi 綁定、Android mDNS／TCP、控制台 CA 替換及 Root CRL 通過；批次 API 就緒逾時後人工復原，Android 新 DPK 驗收另記；防火牆 UAC 首次取消 | [2026-09-25](2026-09-25-wifi-env-ca-console.md) |
| 憑證控制台瀏覽器 | Chrome 在桌面、平板、手機寬度的清冊、篩選、詳細頁及群組頁通過唯讀互動驗證；附去識別截圖 | [2026-09-25](2026-09-25-certificate-browser.md) |
| 引導式批次憑證與 Vx 替換 | 兩張測試憑證合併註冊並由 API 讀回；伺服器固定名稱 Vx 套件替換及 metadata 讀回通過，Android 新套件待驗 | [2026-09-24](2026-09-24-guided-provisioning.md) |
| Mumble 單一類型 SAN | DNS-only／IP-only 搭配相符 Vx Address，P1／A1 均成功；不包含不相符 SAN 拒絕測試 | [SAN 實測](2026-09-22-mumble-san.md) |
| MediaMTX／TAK ICU | RTSP、RTSPS TCP 與 Compose 內 UDP 串流通過；ICU 7.5.1 經 RTSPS＋帳密實際發布，獨立讀取成功；跨 bridge UDP 待驗 | [2026-09-23](2026-09-23-mediamtx.md) |
| ATAK 觀看 ICU 影像 | ATAK 5.7.0.15 的自動 RTSPS 通告無法直接播放；手動 RTSP 加讀取帳密及 Reliable／TCP 後，實機顯示 1280×720 影像 | [2026-09-25](2026-09-25-atak-icu-viewer.md) |
| ICU SSL 與 ATAK 人物 Video | ICU SSL 自動通告的 `rtsps` 在 ATAK 5.7.0.15 被解析成 `raw`，顯示 `Failed to Connect`；雲端串流已上線，實際連結的公開 RTSPS `DESCRIBE` 回應 `200 OK` | [2026-09-30](2026-09-30-icu-ssl-atak-rtsps.md) |
| ICU 非 SSL RTSP 限定 IP 觀看 | 雲端指定測試裝置使用原帳密發布；僅指定 IPv4 可不帶帳密讀取同一路徑。兩軌 RTSP TCP 測試通過，使用者確認 ATAK 人物 Video 可觀看 | [2026-09-30](2026-09-30-icu-rtsp-ip-reader.md) |
| 一般裝置發布網址與收流 | 控制台建立獨立身分；FFmpeg 模擬無人機經熱點入口以 RTSP／RTSPS TCP 發布，獨立讀取端各解碼 30 個影格；WebRTC 預覽顯示影像，停用後舊網址遭拒。實體無人機與外網未驗收 | [2026-09-25](2026-09-25-drone-synthetic-stream.md) |
| ICU 同隊共用 QR 與路徑隔離 | 同一 Alpha QR 匯入後，Android 手動改為 `live/alpha/2/` 並成功發布；Alpha 帳密對 Bravo 與非 ICU 路徑遭拒 | [2026-09-25](2026-09-25-icu-squad-path-scope.md) |
| TAK ICU QR Code | 依 ICU 7.5.1 APK 與原生 `local.prefs` 確認格式；`takbox.local` 含密碼 QR 已由第二台熱點裝置掃碼套用，ICU 無提示發布 RTSPS，獨立讀取端取得影像 | [2026-09-23](2026-09-23-icu-qrcode.md) |
| 分享與 Mumble 管理頁 | Compose 健康、限時／限次與單次下載、Flask 管理頁與 Mumble 唯讀清單通過；真實使用者刪除與密碼輪替未執行 | [2026-09-23](2026-09-23-share-portal.md) |
| 密碼輪替與註冊 | 已註冊 Vx 仍可登入；取消註冊後重現密碼提示 | [密碼測試](2026-09-22-tak-vx-dpk.md#更換-mumble-密碼以重現提示畫面) |
| 公開儲存庫衛生 | 本機內容稽核通過；最終發布檢查待文件提交後重跑 | [2026-09-22](2026-09-22-public-repo-hygiene.md) |
| 文件重整 | 分類、來源、連結、圖片及語言驗收 | [2026-09-22](2026-09-22-docs-refactor.md) |

## 工具測試的範圍

Mumble 前景防火牆既有測試涵蓋介面未啟用、建立失敗清理、Ctrl+C／pipeline 中斷及保留其他規則等情境；不代表所有 Windows 強制關閉方式都能清理。

互動式取消註冊工具已有選取及後端保護檢查，曾唯讀列出實機註冊及驗證備份。先前一次性實機取消註冊已成功；新版互動工具的破壞性端到端操作未因此自動列為通過。操作限制見[Mumble 使用者](../mumble/users.md)。

測試程式：[防火牆](../../scripts/tests/Test-MumbleFirewallSession.ps1)、[使用者管理](../../scripts/tests/test_manage_mumble_users.py)。腳本實際名稱及可用參數以 repository 為準。

## 待完成的實機驗收

需要第二個用戶端。先準備兩個可辨識的測試身分，並記錄伺服器頻道。開始前確認雙方都能登入，並依序記錄：

1. Primary 雙向按住 PTT 傳送／接收，確認放開後停止。
2. Alternate 重複測試，確認沒有送到另一個未選頻道。
3. VS1／VS2 與 PTT1／PTT2 指派符合預期。
4. 核對 UDP 媒體是否實際通過；受阻時另測 TCP fallback，不把登入成功當成 UDP 通過。
5. 測斷線重連、短暫切換網路與延遲／丟包；保留去識別的結果。
6. 完成同 UUID 任務重複下載、新 UUID 同名任務與既有密碼快取的測試。

整合 TAK＋Vx 包的 Server Download、Linux、ICU 在本機 TCP-only 模式的實機發布、ATAK 自動 RTSPS 通告替代方式、公開 8446／ACME 及資料庫升級尚未驗收，見[後續計畫](../plans/roadmap.md)。
