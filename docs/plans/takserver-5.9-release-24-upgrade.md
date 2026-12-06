# TAK Server 5.9-RELEASE-24 升級計畫

> 狀態：2026-12-06 已在本機部署執行，結果見[驗證紀錄](../validation/2026-12-06-release-5.9-r24-upgrade.md)。本頁保留計畫內容，供其他部署照做。

TAK Server、資料庫與 OpenLDAP 三個映像由 `5.8-RELEASE-92` 升到 `5.9-RELEASE-24`。前一次升級見 [5.8-RELEASE-92 升級計畫](takserver-5.8-release-92-upgrade.md)。

## 1. 兩個版本的差異

比對官方套件 `takserver-docker-hardened` 與 `takserver-ldap` 解壓後的內容：

| 項目 | 結果 |
| --- | --- |
| 執行環境 | Java 17 改為 Java 25（基底映像 `25.0.5.1_2-jdk-ubi10-minimal`，資料庫映像與 `Dockerfile.ca` 改裝 `temurin-25-jdk`） |
| `setenv.sh` 與各服務啟動腳本 | 配合 Java 25 調整 `--add-opens`，移除 `-XX:+ScavengeBeforeFullGC` |
| Dockerfile | 移除 `nfs-utils`；建置時確認映像內沒有 `rpcbind`、`avahi`、`dnsmasq`、`bind`、`dhcp-server`、`kea`，有則建置失敗；資料庫映像的 `postgres` 不再加入 `root` 群組 |
| `certs/makeCert.sh` | 伺服器與用戶端金鑰由 RSA 2048 改為 RSA 4096 |
| `SchemaManager.jar` 內的 migration | 新增 `V107`、`V108`（Signal identity 的群組與 federation 欄位）、`V109`（任務異動索引）；資料庫 schema 由 106 升到 109 |
| `CoreConfig.example.xml` | 相同 |
| `CoreConfig.xsd` | 新增屬性並改了幾個預設值，見下表 |
| 套件內的檔案 | 移除 `tak/start.sh`、`tak/enable_admin.sh`、`ignite-extensions-*.jar`；`configureInDocker.sh` 相同 |
| LDAP 套件 | 映像內容相同；說明文件新增「停用使用者」與「組織」兩節 |

### `CoreConfig.xsd` 改變的預設值

設定檔沒有寫出這些屬性時，升級後的行為會跟著預設值改變。

| 屬性 | 5.8 | 5.9 | 對本專案的影響 |
| --- | --- | --- | --- |
| `MissionStrictUidMissionMembership` | `true` | `false` | 沒有設定這個屬性，升級後採用新預設值 |
| `<ldap>` 的 `callsignAttribute`、`colorAttribute`、`roleAttribute` | 無預設值 | `takCallSign`、`takColor`、`takRole` | 與官方 LDAP 套件的 schema 相同 |
| `<ldap>` 的 `updateinterval` | 無預設值 | `300` | 設定檔已寫出數值，不受影響 |
| `<ldap>` 的 `softDeleteUsers` | 無 | `true` | 從管理頁面刪除使用者時，改為搬到 `ou=Deleted Users` |
| OAuth 的 `hostnameVerification` | `false` | `true` | 沒有使用 OAuth |
| federation 的 `trustAllHosts` | 有 | 移除 | 設定檔沒有這個屬性 |

新增的屬性都有預設值，不需要改 `CoreConfig.xml`：`pluginStreamingUploadSizeLimitMB`、`esyncEnableConcurrentDownloads` 等四個 Enterprise Sync 下載屬性、`disableBroadcastDataPackages`、`setServerTime`、`organizationBaseRDN`、`organizationAttribute`、`x509useGroupCacheDefaultUpdatesMatch`、`groupsFromIdp` 等三個 IdP 群組屬性、`workLeaseSeconds`。

### 憑證金鑰長度

官方 `makeCert.sh` 改為 RSA 4096。本專案不使用這個腳本，憑證由 `scripts/` 內的流程簽發。這次一併把終端憑證的金鑰長度改為 RSA 4096：

| 憑證 | 升級前 | 升級後 |
| --- | --- | --- |
| 根 CA、中繼 CA | RSA 4096 | RSA 4096 |
| TAK Server、Mumble、MediaMTX、LDAP、用戶端 | RSA 3072 | RSA 4096 |

修改的腳本是 `bootstrap_local.py`、`manage_tak_ldap.py`、`provision_mediamtx.py`、`stage_ca_rotation_artifacts.py`、`tak_certificate_host.py`。簽章仍是 SHA-256。

- 只影響之後簽發的憑證。既有的 RSA 3072 憑證在 5.9 可以繼續使用，到更新、重發或 CA 輪替時才會換成 4096。
- RSA 4096 的金鑰產生與 TLS 交握比 3072 慢，批次簽發用戶端憑證的時間會變長。

## 2. 升級

### 事前

| 步驟 | 做法 |
| --- | --- |
| 記錄基線 | 版本、`schema_version` 最大版本、主要資料表的筆數 |
| 備份資料庫 | `docker exec tak-local-tak-db-1 pg_dump -U postgres -d cot -Fc`，存到 `runtime/backups/upgrade-5.9-r24-<時間>/`，並以 `pg_restore -l` 確認可讀 |
| 備份設定 | 同一個目錄內放 `CoreConfig.xml`、`UserAuthenticationFile.xml`、`TAKIgniteConfig.xml` |
| 保留舊版 | `vendor/` 內的 `5.8-RELEASE-92` 目錄與三個 `5.8-release-92` 映像先不刪 |

### 切換

1. 把 `takserver-docker-hardened-5.9-RELEASE-24.zip` 與 `takserver-ldap-5.9-RELEASE-24.zip` 解壓到 `vendor/`。
2. `compose.yaml`、`scripts/bootstrap_local.py`、`scripts/Initialize-LocalStack.ps1` 的版本字串改成 `5.9-RELEASE-24`。
3. `docker compose --profile ldap build tak-db tak-server tak-ldap`。
4. `docker compose --profile ldap up -d`。資料庫容器啟動時由 `docker/db-entrypoint.sh` 執行 `SchemaManager.jar upgrade`。
5. 等 `tak-server` 變成 healthy。

沒有使用 LDAP 的部署，把第 3、4 步的 `--profile ldap` 與 `tak-ldap` 拿掉。

### 驗收

| 項目 | 通過條件 |
| --- | --- |
| 版本 | `/Marti/api/version` 回 `5.9-RELEASE-24` 開頭的字串 |
| 資料庫 | `schema_version` 最大版本為 109，沒有失敗的 migration；主要資料表的筆數與升級前相同 |
| 設定 | `CoreConfig.xml` 的 `<auth>`、`<input>`、`<connector>` 與升級前相同 |
| 憑證 | 既有的 RSA 3072 伺服器憑證與用戶端憑證可以完成 `8089`、`8443` 的 TLS 交握 |
| 紀錄 | API 與訊息服務啟動後沒有 error 或 exception |

### 回復

schema 已經升到 109，不能只把映像換回舊版。

1. 停止 `tak-server` 與 `tak-db`。
2. 三個檔案的版本字串改回 `5.8-RELEASE-92`。
3. 移除 `tak-db-data` volume，啟動 `tak-db`，再以 `pg_restore --clean` 載入事前的備份。
4. 放回備份的 `CoreConfig.xml`，啟動 `tak-server`。
