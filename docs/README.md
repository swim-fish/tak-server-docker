# 文件首頁

第一次部署可使用[首次建置腳本](scripts/first-time-setup.md)，需要逐步檢查時再讀[從零建置](getting-started.md)。以下依工作分類，指令預設在專案根目錄執行；一般 PowerShell 即可，需管理員權限的步驟會另外標示。

## 找到要做的工作

| 工作 | 文件 |
| --- | --- |
| 現場快速交付 TAK、Vx、ICU 與無人機設定，或停用身分 | [現場人員 Quick Start](tak-server/frontline-quick-start.md) |
| 從官方 ZIP 建立服務並連上 ATAK／Vx | [首次建置腳本](scripts/first-time-setup.md)、[逐步流程](getting-started.md) |
| 理解目前有哪些服務、哪些項目已驗證 | [架構與驗證狀態](architecture.md) |
| 透過 NetBird 使用 TAK、ICU、ATAK Video 與 Mumble／Vx | [NetBird 使用流程](network/netbird-user-guide.md)、[2026-10-01 驗證](validation/2026-10-01-netbird-tak-media-voice.md) |
| 檢視雲端 NetBird 路由、DNS、Gateway 與小隊影音權限 | [NetBird 路由與網路架構](network/netbird-routing.md) |
| 規劃 NetBird 與特定來源 IP 直接存取 TAK／MediaMTX／Mumble 的雙入口 | [雙軌 Network Topology Diagram](network/netbird-dual-path-topology.md) |
| Inspect layered health and service controls | [Service health and lifecycle](services/health-and-lifecycle.md) |
| 設定、測試或移除 Windows 名稱解析 | [mDNS](network/mdns.md) |
| 啟用熱點與防火牆、處理重新開機後的連線 | [防火牆](network/firewall.md) |
| 查目前的 TCP／UDP 通訊埠、對外範圍與防火牆規則 | [通訊埠與連線方向](network/ports-and-protocols.md) |
| 啟用 TAK Chat 用的 XMPP 服務，選擇 CNSA 1.0、後量子混合或 CNSA 2.0 的 TLS 設定檔 | [XMPP 服務（TAK Chat）](xmpp/tak-chat.md) |
| 查看 TAK Chat 各種登入與管理做法的可行性與實驗結果 | [TAK Chat：可行方案與實驗結果彙整](xmpp/feasibility-summary.md) |
| 理解憑證鏈、SAN、TAK 信任憑證鏈資料庫與更新 CRL | [憑證與撤銷](security/certificates.md) |
| 查各服務憑證由哪個 CA 簽發，以及金鑰、簽章與有效期間 | [憑證鏈總覽](reference/certificate-chains.md) |
| 主機 IP 變更後重新簽發服務憑證 SAN | [服務憑證 SAN 更新](security/service-san-renewal.md) |
| 核對憑證信任鏈與中繼 CA 替換的證據邊界 | [憑證信任設計報告](reports/tak-certificate-trust-design-report.md) |
| 準備與驗證中繼 CA 輪替 | [CA 輪替測試計畫](plans/ca-rotation.md) |
| 管理 TAK 服務、管理員與裝置使用者 | [TAK Server 維運](tak-server/operations.md) |
| 規劃 TAK Server、FedHub 與 ATAK 的連線、通訊埠及互信設定 | [Federation Hub 串接](tak-server/federation-hub.md) |
| 管理跨網域 Data Sync Mission、Data Feed、VBM 與斷線補送 | [Mission 與 Data Feed federation](tak-server/mission-data-feed-federation.md) |
| 用控制台管理用戶端憑證、群組、DPK 與撤銷 | [用戶端憑證控制台](tak-server/certificate-console.md) |
| TAK 不能立刻重新啟動時，先把疑似外洩的使用者和其他人隔開 | [隔離使用者](tak-server/quarantine.md) |
| 以 OpenLDAP／AD 群組管理 TAK 群組，了解對登入與既有憑證的影響 | [OpenLDAP 與 TAK Server 群組管理](tak-server/openldap-groups.md) |
| 升級 TAK Server 到 5.9-RELEASE-24（Java 25、schema 109、憑證金鑰長度的影響） | [5.9-RELEASE-24 升級計畫](plans/takserver-5.9-release-24-upgrade.md) |
| 升級 TAK Server 到 5.8-RELEASE-92，並啟用 OpenLDAP 群組 | [升級與 OpenLDAP 導入計畫](plans/takserver-5.8-release-92-upgrade.md) |
| 開放 `8446` 註冊時，帳號、密碼、憑證與 XMPP 要怎麼管理與封鎖（設計草案） | [註冊結合 OpenLDAP 與 XMPP 的生命週期](plans/enrollment-ldap-xmpp-lifecycle.md) |
| 查 `8446` 註冊的 CNSA 符合程度、目錄搭配、短效密碼與安全問題的量測 | [註冊的完整驗證](validation/2026-12-06-enrollment-full-verification.md) |
| 比較 TAK Server 接 LDAP 的方式，規劃把 OpenLDAP 加進本專案 | [OpenLDAP 導入計畫](plans/openldap.md) |
| 查 OpenLDAP 還沒驗證的項目與補測的做法 | [OpenLDAP 補測計畫](plans/openldap-test-plan.md) |
| 依畫面操作簽發、交付、群組與撤銷 | [憑證控制台使用手冊](tak-server/certificate-operator-guide.md) |
| 依任務操作整套 TAK 控制台 | [任務操作手冊](tak-server/console-task-manual.md) |
| 閱讀控制台手冊的 ASD-STE100 繁中與英文改寫，或逐段比對原文 | [ASD-STE100 中英文對照](asd-ste100/README.md) |
| 啟動 Mumble、建立頻道或更換密碼 | [Mumble Server](mumble/server.md) |
| 啟動 RTSP／RTSPS 影像服務、設定 TAK ICU | [MediaMTX](mediamtx/server.md) |
| 檢視 ICU、無人機、ATAK 與 WebRTC 的影像流向和加密狀態 | [本機影像處理與流向](mediamtx/video-flow.md) |
| Inspect `authInternalUsers` permissions and the three MediaMTX Compose nodes | [MediaMTX authorization and node diagrams](mediamtx/auth-and-compose-nodes.md) |
| 用 QR Code 佈建 TAK ICU 影像發布設定 | [ICU QR Code](mediamtx/icu-qrcode.md) |
| 用 QR Code 佈建 ATAK UAS Tool 的 RTSP-Push 設定 | [UAS Tool QR Code](mediamtx/uas-tool-qrcode.md) |
| 檢視即時影像、公開 WebRTC 開關及管理小隊／裝置發布身分 | [MediaMTX 管理](mediamtx/management.md) |
| 分享 ICU 設定或 ATAK DPK／ZIP，管理 Mumble | [分享與管理頁](sharing/portal.md) |
| 單筆／批次簽發 TAK 憑證、替換 Vx 任務套件 | [引導式佈建計畫與現況](plans/guided-provisioning.md) |
| 查詢或取消 Mumble 註冊身分 | [Mumble 使用者](mumble/users.md) |
| 匯入 TAK 連線與裝置憑證 | [ATAK 連線](atak/connection.md) |
| 設定 Vx、下載任務或使用多頻道 | [Vx 任務與頻道](atak/vx-missions.md) |
| 排查無法連線、憑證或密碼提示 | [疑難排解](troubleshooting.md) |

## 查設定與格式

- [目錄、runtime 與 secrets](reference/runtime-layout.md)：哪些檔案來自官方套件、哪些由腳本產生。
- [版本、通訊埠與上游套件](reference/versions-and-ports.md)：現行預設值的主要參考頁。
- [Vx DPK 格式與產生器](reference/vx-package-format.md)：給維護打包流程的人員。

## 查證據與後續工作

[驗證索引](validation/README.md)區分實機結果、程式碼分析與待驗項目。[後續計畫](plans/roadmap.md)收錄尚未完成的功能；[引導式佈建與分享計畫](plans/guided-provisioning.md)記錄目前控制台流程與尚待驗收的項目。[歷史資料](archive/README.md)保留原始設計與過時畫面，不作為現行操作指引。

文件使用臺灣正體中文；CLI、檔名、設定鍵與 UI 名稱保留原文。部署範例使用 `takbox.local` 與 Windows 行動熱點；不同環境請依[變更網路設定](network/mdns.md#變更名稱或網段)同步調整。

## 用語與主要參考

| 用語 | 本專案使用方式 |
| --- | --- |
| 用戶端／伺服器 | 說明 client／server；產品及 UI 名稱保留原文。 |
| 通訊埠 | port；數值集中於版本與通訊埠頁，任務頁只保留必要範例。 |
| 檔案／資料夾 | file／directory；runtime 與 secrets 用途集中於目錄參考。 |
| 信任憑證鏈資料庫 | truststore；CA、SAN 與 CRL 規則集中於憑證頁。 |
| Mission／Channel／Alias | 保留 Vx UI 字樣，中文分別說明為任務／頻道／顯示別名。 |
| 註冊身分 | Mumble registered user；與 TAK 裝置憑證及一般共用密碼分開。 |
| 驗證通過 | 表示測試成功，不改成表示方法或途徑的「透過」。 |

程式碼決定現行參數，日期紀錄支持實測結論；歷史計畫與未驗項目不能推導成已完成的功能。
