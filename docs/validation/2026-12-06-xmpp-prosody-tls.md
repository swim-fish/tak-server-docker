# XMPP 服務與 TLS 設定檔

日期：2026-12-06（時間為 UTC+8）。依 [XMPP 服務（TAK Chat）](../xmpp/tak-chat.md)在本機部署執行。

## 環境

| 項目 | 內容 |
| --- | --- |
| 主機 | Windows 11、Docker Desktop |
| 伺服器 | `prosodyim/prosody:13.0`（13.0 nightly build 109），映像內 OpenSSL 3.5.9 |
| 測試用戶端 | PC 上的 OpenSSL 4.1 `s_client -starttls xmpp`，連到主機位址的 `5222`；另以 Python 腳本走完 STARTTLS、登入與服務探索 |
| 憑證 | `provision_xmpp.py prepare --mldsa` 產生的 ECDSA P-384 與 ML-DSA-87 兩條憑證鏈 |

## 結果摘要

| 項目 | 結果 |
| --- | --- |
| 憑證鏈 | 通過。兩條憑證鏈簽發成功，`openssl verify` 通過 |
| 服務啟動 | 通過。三種設定檔切換後都是 healthy |
| `cnsa1` | 通過。只接受 P-384、AES-256-GCM、SHA-384 簽章；其他組合被拒 |
| `pq-hybrid` | 通過。兩個混合群組與 P-384 都能連線；單獨的 ML-KEM 與 X25519 被拒 |
| `cnsa2` | 通過。只接受 TLS 1.3、`MLKEM1024` 與 ML-DSA-87 |
| 登入 | 通過。未加密時不提供登入機制；TLS 後提供 `PLAIN` 與 `SCRAM-SHA-1`，正確密碼登入成功，錯誤密碼被拒 |
| TAK Chat 實機 | 通過。LDAP 帳號經 `8446` 註冊後免輸入登入，見[TAK Chat 實機與免輸入登入](#tak-chat-實機與免輸入登入) |

## TLS 交握

「結果」欄是 TLS 版本、加密套件、金鑰交換、伺服器簽章。

### `cnsa1`

| 用戶端的提議 | 結果 |
| --- | --- |
| TLS 1.3，P-384 | 成功：`TLS_AES_256_GCM_SHA384`、`secp384r1`、`ecdsa_secp384r1_sha384` |
| TLS 1.2，P-384 | 成功：`ECDHE-ECDSA-AES256-GCM-SHA384`、`secp384r1`、`ecdsa_secp384r1_sha384` |
| TLS 1.3，用戶端預設值 | 成功：`secp384r1` |
| TLS 1.2，只提議 SHA-256 簽章 | 拒絕 |
| TLS 1.3，只提議 X25519 | 拒絕 |
| TLS 1.3，只提議 P-256 | 拒絕 |
| TLS 1.3，只提議 `X25519MLKEM768` | 拒絕 |
| TLS 1.3，只提議 `TLS_AES_128_GCM_SHA256` | 拒絕 |
| TLS 1.3，只提議 `TLS_CHACHA20_POLY1305_SHA256` | 拒絕 |
| TLS 1.2，只提議 `ECDHE-ECDSA-AES128-GCM-SHA256` | 拒絕 |
| TLS 1.1 | 拒絕（`protocol version`） |

### `pq-hybrid`

| 用戶端的提議 | 結果 |
| --- | --- |
| TLS 1.3，`SecP384r1MLKEM1024` | 成功：`SecP384r1MLKEM1024`、`ecdsa_secp384r1_sha384` |
| TLS 1.3，`X25519MLKEM768` | 成功：`X25519MLKEM768` |
| TLS 1.3，用戶端預設值 | 成功：`X25519MLKEM768`（OpenSSL 預設先送這個群組的金鑰） |
| TLS 1.3，只提議 P-384 | 成功：`secp384r1` |
| TLS 1.2，P-384 | 成功：`ECDHE-ECDSA-AES256-GCM-SHA384` |
| TLS 1.3，只提議 `MLKEM1024` | 拒絕 |
| TLS 1.3，只提議 X25519 | 拒絕 |

### `cnsa2`

| 用戶端的提議 | 結果 |
| --- | --- |
| TLS 1.3，`MLKEM1024` | 成功：`TLS_AES_256_GCM_SHA384`、`MLKEM1024`、`mldsa87` |
| TLS 1.3，用戶端預設值 | 拒絕 |
| TLS 1.3，只提議 `SecP384r1MLKEM1024` | 拒絕 |
| TLS 1.3，只提議 P-384 | 拒絕 |
| TLS 1.2 | 拒絕（`protocol version`） |

## 過程中的發現

- 第一次測試時，TLS 1.2 的伺服器簽章是 `ecdsa_secp256r1_sha256`，也就是 P-384 金鑰配 SHA-256，不符合 CNSA 1.0。Prosody 沒有簽章演算法的選項，改由 `config/xmpp/openssl-internal.cnf`（當時名為 `openssl.cnf`）的 `SignatureAlgorithms` 限制為 `ecdsa_secp384r1_sha384` 與 `mldsa87`，重測後 TLS 1.2 的簽章變成 SHA-384。
- TAK Server 5.9 的 `8443`、`8089` 在同一天的測試中也協商出 `X25519MLKEM768`，但它的憑證鏈是 RSA 4096 配 SHA-256，TLS 設定沒有依 CNSA 限制。

## 限制

- TAK Chat 只測到登入；沒有實測收發訊息、聊天室、離線訊息與封存。
- 沒有測試 `SCRAM-SHA-1` 登入，只測了 `PLAIN`。
- `cnsa2` 只有 PC 的 OpenSSL 能連線，沒有可用的行動用戶端。
- 映像標籤 `13.0` 是每夜建置，`compose.yaml` 以 digest 固定在測試過的版本。
- 沒有確認是哪一條 Windows 防火牆規則放行 `5222/TCP`；手機在測試當下可以連到這個通訊埠。

## LDAP 模式重測 `cnsa1`

`XMPP_AUTH=ldap` 時，服務載入 `config/xmpp/openssl-ldap.cnf`，在 `SignatureAlgorithms` 加上 `rsa_pss_rsae_sha384`、`rsa_pss_rsae_sha256`、`rsa_pkcs1_sha256`，供連到 LDAPS 的用戶端使用。以 `docker exec` 確認容器內 `XMPP_AUTH` 是 `ldap`、`OPENSSL_CONF` 指向 `openssl-ldap.cnf`、TLS 設定檔是 `cnsa1`，沒有重新啟動容器。用戶端與前面相同：OpenSSL 4.1 `s_client -starttls xmpp -xmpphost takbox.local`，連到 `<主機位址>:5222`，CA 檔是 `runtime/pki/xmpp/ca/ecdsa-root-ca.crt.pem`。

| 用戶端的提議 | 結果 |
| --- | --- |
| TLS 1.3，P-384 | 成功：`TLS_AES_256_GCM_SHA384`、`secp384r1`、`ecdsa_secp384r1_sha384` |
| TLS 1.2，P-384 | 成功：`ECDHE-ECDSA-AES256-GCM-SHA384`、`secp384r1`、`ecdsa_secp384r1_sha384` |
| TLS 1.3，用戶端預設值 | 成功：`TLS_AES_256_GCM_SHA384`、`secp384r1`、`ecdsa_secp384r1_sha384` |
| TLS 1.2，只提議 SHA-256 簽章 | 拒絕（`handshake failure`） |
| TLS 1.3，只提議 X25519 | 拒絕（`handshake failure`） |
| TLS 1.3，只提議 P-256 | 拒絕（`handshake failure`） |
| TLS 1.3，只提議 `X25519MLKEM768` | 拒絕（`handshake failure`） |
| TLS 1.3，只提議 `TLS_AES_128_GCM_SHA256` | 拒絕（`handshake failure`） |
| TLS 1.3，只提議 `TLS_CHACHA20_POLY1305_SHA256` | 拒絕（`handshake failure`） |
| TLS 1.2，只提議 `ECDHE-ECDSA-AES128-GCM-SHA256` | 拒絕（`handshake failure`） |
| TLS 1.1 | 拒絕（`protocol version`） |
| TLS 1.3，只提議 `rsa_pss_rsae_sha384` 簽章 | 拒絕（`handshake failure`） |
| TLS 1.3，只提議 `rsa_pss_rsae_sha256` 簽章 | 拒絕（`handshake failure`） |
| TLS 1.3，只提議 `rsa_pkcs1_sha256` 簽章 | 拒絕（`handshake failure`） |
| TLS 1.2，只提議 `rsa_pss_rsae_sha384` 簽章 | 拒絕（`handshake failure`） |
| TLS 1.2，只提議 `rsa_pss_rsae_sha256` 簽章 | 拒絕（`handshake failure`） |
| TLS 1.2，只提議 `rsa_pkcs1_sha256` 簽章 | 拒絕（`handshake failure`） |

拒絕的原因都是伺服器送出的 TLS alert。前 11 列的結果與內建帳號模式的 `cnsa1` 表格相同；新增的 6 列 RSA 簽章都被拒，因為 XMPP 服務只有 ECDSA P-384 金鑰，加入的 RSA 項目不會讓 XMPP 服務接受更多用戶端提議。

## TAK Chat 實機與免輸入登入

同一天以實體 Android 手機測試，目的是找出不必在裝置上輸入帳號密碼就能登入 TAK Chat 的做法。操作說明見 [XMPP 服務（TAK Chat）](../xmpp/tak-chat.md#免輸入的登入流程測試)。

### 環境

| 項目 | 內容 |
| --- | --- |
| 裝置 | 實體 Android 手機，ATAK 5.8.0.12 CIV、TAK Chat 1.14，與主機在同一個區域網路，以 `takbox.local` 連線 |
| TAK Server | 5.9-RELEASE-24，啟用 `ldap` profile |
| XMPP | Prosody 13.0，`XMPP_TLS_PROFILE=cnsa1`、`XMPP_AUTH=ldap` |
| 測試帳號 | 目錄內兩個使用者 `ldap-test-a`、`ldap-test-b`，以 `provision_xmpp.py ldap-password` 設定密碼 |
| 送出連結 | 註冊連結以 `adb shell am start -a android.intent.action.VIEW -d <連結>` 送到手機，內容與 QR code 相同 |

### 測試用的放寬

這兩項只存在於 Git 忽略的 `runtime/`，沒有寫入腳本或預設設定：

- `CoreConfig.xml` 加上 `<connector port="8446" clientAuth="false" _name="cert_https"/>` 與 `<certificateSigning CA="TAKServer">`，`TAKServerCAConfig` 指向一個含中繼 CA 私鑰的 JKS，`validityDays="1"`；另以 Compose override 發布 `8446`。HTTP Basic 由既有的 LDAP 驗證處理。沒有啟用 LDAP 管理介面。
- 以 TAK 中繼 CA 簽發一張 XMPP 伺服器憑證（金鑰 ECDSA P-384，簽章 `sha256WithRSAEncryption`，有效 7 天），Prosody 以 `XMPP_CERT_CHAIN=takca` 載入。

### 結果

| 編號 | 測試 | 結果 |
| --- | --- | --- |
| 1 | 資料包的 `cot_streams` 帶 `caLocation`、`caPassword`、`username`、`password` | 信任庫被存下，TAK Chat 找得到；`username`、`password` 沒有被讀取，TAK Chat 沒有帳密 |
| 2 | `8446` 關閉時開啟註冊連結 | 註冊失敗。ATAK 清掉該主機的帳號密碼，並移除同一主機原有的 `8089` 連線 |
| 3 | `8446` 開啟後以 PC 檢查 `/Marti/api/tls/config` | 正確的目錄密碼回 `200` 與 `nameEntries`；錯誤密碼與不帶驗證都回 `401` |
| 4 | `8446` 開啟，手機以 `ldap-test-a` 註冊；裝置的信任庫同時含 TAK CA 與 XMPP 的根 CA | 註冊成功，`8089` 連線；TAK Chat 以 `ldap-test-a@takbox.local` 登入 |
| 5 | XMPP 改用 TAK CA 簽發的憑證；移除裝置上的 `takbox.local` 連線，匯入只含 TAK CA 信任庫與 TAK Chat 設定的資料包，再以 `ldap-test-b` 註冊 | 註冊成功，`8089` 連線並顯示伺服器版本；TAK Chat 以 `ldap-test-b@takbox.local` 登入 |

第 5 項的紀錄：

- ATAK：`CertificateEnrollmentClient` 依序取得 `/Marti/api/tls/config` 與註冊設定檔，`onDeviceProfileRequestComplete finished successfully`。
- TAK Chat：`Using truststore of size: 3184`、`Register SASL: PLAIN`、`logging in as: ldap-test-b`、`Authenticated`。先前合併兩個 CA 的信任庫是 3990 位元組，所以這次用的不是它。
- Prosody：`Stream encrypted (TLSv1.2 with ECDHE-ECDSA-AES256-GCM-SHA384)`、`Authenticated as ldap-test-b@takbox.local`。
- 第 4、5 項在裝置上都只按一次確認視窗的 Yes，沒有輸入文字。

### 發現

- 資料包的 `useAuth0` 是 `true` 時，ATAK 啟動後跳出 Enter Credentials。按取消會清掉該主機的帳號密碼，TAK 連線顯示為未連線。
- ATAK 還在載入時送出的註冊連結沒有反應，要等載入完成再送。
- 第 5 項註冊完成後約一秒，ATAK 因一個第三方 plugin 的 `NullPointerException` 結束。例外發生在該 plugin 自己的執行緒，不在註冊流程內。重新開啟 ATAK 後連線與 TAK Chat 都正常，沒有再發生。
- TAK Chat 面板顯示的名稱是先前存下的 Chat Credentials（`ldap-test-a`），實際登入的是 `ldap-test-b`。
- TAK Chat 以 TLS 1.2 連線。XMPP 憑證改由 TAK CA 簽發後，憑證鏈的簽章是 RSA 配 SHA-256，不符合 CNSA 1.0；交握的金鑰交換與伺服器簽章仍是 P-384 與 SHA-384。

### 沒有測試

- 收發訊息、聊天室、離線訊息；兩台裝置互傳。
- 全新安裝、沒有任何舊帳密的裝置。
- 註冊取得的 1 天憑證到期後，ATAK 是否自動重新註冊。
- 目錄斷線、密碼錯誤鎖定、撤銷註冊憑證與封鎖帳號對 `8446` 與 XMPP 的影響。
- `XMPP_AUTH=internal` 搭配 `takca` 憑證鏈（`openssl-internal.cnf` 沒有 RSA 簽章演算法，只影響對外連線，推測不受影響但沒有實測）。
- 以 PC 送出 CSR 到 `/Marti/api/tls/signClient/v2`。

紀錄寫下時，上述測試設定仍在本機執行，尚未還原。還原方式是以測試前備份的 `CoreConfig.xml` 取代、刪除測試用的 JKS 與 Compose override，再重新建立 `tak-server` 與 `tak-xmpp` 容器。
