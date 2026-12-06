# XMPP 服務（TAK Chat）

ATAK 的 TAK Chat plugin 以 XMPP 提供一對一聊天、聊天室、離線訊息與檔案傳送。這和內建的 GeoChat 不同：GeoChat 走 CoT，經 TAK Server 或 mesh 傳送，不需要 XMPP。

`compose.yaml` 的 `tak-xmpp` 服務屬於 `xmpp` profile，預設不啟動。沒有啟用 profile 的部署不受影響。

> 狀態：伺服器、憑證與三種 TLS 設定檔已在本機部署以 PC 驗證，結果見 [2026-12-06 驗證紀錄](../validation/2026-12-06-xmpp-prosody-tls.md)。

## 設計

| 項目 | 做法 |
| --- | --- |
| 伺服器 | Prosody 13.0（`prosodyim/prosody:13.0`，以 digest 固定），映像內的 OpenSSL 3.5 支援 ML-KEM 與 ML-DSA |
| 網域 | `takbox.local`，聊天室元件為 `conference.takbox.local` |
| 通訊埠 | `5222/TCP`，綁定 `TAK_BIND_IP`；只接 `tak-edge` 網路 |
| 加密 | 必須先 STARTTLS 才能登入；沒有開 direct TLS、HTTP 與伺服器對伺服器（s2s） |
| 帳號 | Prosody 內部帳號，密碼以雜湊儲存；不開放自行註冊 |
| 登入機制 | TLS 之後提供 `PLAIN` 與 `SCRAM-SHA-1`。TAK Chat 1.14 只支援這兩種，沒有 `SCRAM-SHA-256` |
| 功能 | 好友名單、vCard、訊息封存（MAM，保留一週）、carbons、stream management、聊天室與聊天室封存 |
| 憑證 | 預設是獨立的憑證鏈，不使用 TAK 的 CA，見下一節。以 TAK 的 CA 簽發只做過測試，見[免輸入的登入流程](#免輸入的登入流程測試) |
| 資料 | 具名 volume `xmpp-data` |

Prosody 的設定在 `config/xmpp/prosody.cfg.lua`，不含密碼。管理以容器內的 `prosodyctl shell` 進行（`admin_shell` 模組，只用容器內的 socket，不開通訊埠），例如 `docker compose --profile xmpp exec -u prosody tak-xmpp prosodyctl shell "c2s:show()"`。簽章演算法的限制在 `config/xmpp/openssl-internal.cnf`，因為 Prosody 沒有這個選項。

沒有納入：HTTP 檔案上傳（XEP-0363）。TAK Chat 送檔需要它，目前只能收發文字。測試時加上上傳服務，TAK Chat 1.14 上傳成功，但下載失敗，所以沒有納入部署，見[完整驗證](../validation/2026-12-06-enrollment-full-verification.md)第 6 節。

## 憑證鏈

TAK 的 CA 是 RSA 4096，簽章為 SHA-256，不符合 CNSA 1.0 對雜湊的要求（SHA-384）。XMPP 服務因此另建憑證鏈，由 `scripts/provision_xmpp.py prepare` 產生：

| 憑證鏈 | 根 CA 與伺服器金鑰 | 簽章 | 用途 |
| --- | --- | --- | --- |
| `ecdsa` | ECDSA P-384 | ECDSA 配 SHA-384 | `cnsa1` 與 `pq-hybrid` 設定檔 |
| `mldsa`（`--mldsa`） | ML-DSA-87 | ML-DSA-87 | `cnsa2` 設定檔 |

- 根 CA 直接簽伺服器憑證，沒有中繼 CA。伺服器憑證的 SAN 是 `takbox.local` 與 `conference.takbox.local`。
- 根 CA 的私鑰以 AES-256 加密，密碼在 `runtime/secrets/xmpp_root_ca_password`。伺服器私鑰沒有密碼，因為 Prosody 啟動時無法輸入。
- 容器只掛載 `runtime/pki/xmpp/server/`，看不到根 CA 的私鑰。
- TAK Chat 匯入的信任庫是 `runtime/packages/xmpp/xmpp-truststore-ecdsa.p12`，密碼在 `runtime/secrets/xmpp_truststore_password`。
- ML-DSA-87 憑證鏈需要主機的 OpenSSL 3.5 以上。

## TLS 設定檔

`.env` 的 `XMPP_TLS_PROFILE` 選擇設定檔，預設 `cnsa1`。三種設定檔都只允許 AES-256-GCM 配 SHA-384。

| 設定檔 | TLS 版本 | 金鑰交換 | 憑證 | 對應標準 |
| --- | --- | --- | --- | --- |
| `cnsa1` | 1.2、1.3 | ECDHE P-384 | ECDSA P-384 | CNSA 1.0（RFC 9151） |
| `pq-hybrid` | 1.2、1.3 | `SecP384r1MLKEM1024`、`X25519MLKEM768`、P-384 | ECDSA P-384 | CNSA 1.0 加上後量子混合金鑰交換 |
| `cnsa2` | 1.3 | `MLKEM1024` | ML-DSA-87 | CNSA 2.0 的目標設定 |

- `cnsa1` 的加密套件是 TLS 1.2 的 `ECDHE-ECDSA-AES256-GCM-SHA384` 與 TLS 1.3 的 `TLS_AES_256_GCM_SHA384`，簽章只允許 `ecdsa_secp384r1_sha384`。
- `pq-hybrid` 讓支援的用戶端採用混合金鑰交換，不支援的用戶端仍以 P-384 連線。`X25519MLKEM768` 的傳統部分不是 CNSA 1.0 的曲線，列入是為了相容目前常見的用戶端。TLS 1.3 的伺服器會採用用戶端已送出金鑰的群組，所以用戶端預設先送 `X25519MLKEM768` 時，結果就是它。
- `cnsa2` 依 CNSA 2.0 的 TLS 設定檔草案：只用 TLS 1.3、ML-KEM-1024 與 ML-DSA-87，混合金鑰交換不算符合。目前的 Android 與 TAK Chat 沒有 ML-KEM 與 ML-DSA，這個設定檔只能以 PC 的 OpenSSL 3.5 以上測試。
- 這些設定檔只涵蓋 TLS 參數。CNSA 還要求經過驗證的密碼模組與作業程序，不在本專案範圍內。

## 啟用

```powershell
python scripts/provision_xmpp.py prepare           # 憑證鏈與信任庫；加 --mldsa 另產生 ML-DSA-87 憑證鏈
docker compose --profile xmpp up -d tak-xmpp
python scripts/provision_xmpp.py user atak1        # 建立帳號 atak1@takbox.local
```

`user` 產生隨機密碼並存到 `runtime/secrets/xmpp_user_<名稱>`，不會顯示在終端機。

切換 TLS 設定檔：在 `.env` 設定 `XMPP_TLS_PROFILE`，再執行一次 `docker compose --profile xmpp up -d tak-xmpp`。

以 PC 檢查交握：

```powershell
openssl s_client -starttls xmpp -xmpphost takbox.local -connect <主機位址>:5222 -CAfile runtime/pki/xmpp/ca/ecdsa-root-ca.crt.pem -tls1_3 -groups secp384r1
```

Windows 防火牆要允許 `TAK_ALLOWED_SUBNET` 連入 `5222/TCP`。

## 以 OpenLDAP 的帳號登入（選用）

`.env` 設定 `XMPP_AUTH=ldap` 後，Prosody 不再使用內部帳號，改以 `mod_auth_ldap` 向 `tak-ldap` 查詢使用者，並用使用者自己的密碼 bind 來驗證。這樣一個人在 TAK Server 與 XMPP 是同一個帳號。需要先啟用 [OpenLDAP 群組](../tak-server/openldap-groups.md)。

```powershell
python scripts/provision_xmpp.py ldap                      # 複製 LDAPS 的根 CA，寫入 bind 密碼的 env 檔
python scripts/provision_xmpp.py ldap-password <名稱>      # 為目錄內既有的使用者設定密碼
docker compose --profile ldap --profile xmpp up -d tak-xmpp
```

| 項目 | 做法 |
| --- | --- |
| 連線 | `ldaps://tak-ldap:636`，經 `tak-backend` 網路；以 `runtime/pki/xmpp/server/ldap-root-ca.pem` 驗證目錄的憑證 |
| 查詢帳號 | 唯讀的 `cn=takbind`，密碼由 `runtime/secrets/xmpp-ldap.env` 以環境變數傳入，不寫在設定檔 |
| 使用者 | `ou=People` 下 `uid` 相同的 `inetOrgPerson`；密碼存在 `runtime/secrets/ldap_user_<名稱>` |
| 登入機制 | 只有 `PLAIN`（TLS 之內）。bind 驗證無法提供 SCRAM |
| 簽章演算法 | 改用 `config/xmpp/openssl-ldap.cnf`。目錄的憑證是 TAK CA 的 RSA 憑證，所以對外的 LDAPS 連線多允許三種 RSA 簽章；XMPP 的監聽端沒有 RSA 金鑰，仍只能以 ECDSA P-384 簽章 |

- 2026-12-06 以 PC 驗證：目錄使用者以正確密碼登入成功，錯誤密碼被拒。同日以 TAK Chat 實機登入成功，見[免輸入的登入流程](#免輸入的登入流程測試)。
- 目錄內的使用者原本沒有密碼，只用來決定憑證連線的群組。設定密碼後，這個帳號也能用在 TAK Server 的帳號密碼登入，套件預設的密碼政策（連續 5 次錯誤鎖定 15 分鐘）開始有作用。
- 切回內部帳號：移除 `XMPP_AUTH` 後重新建立容器。兩種模式的帳號互不相通。

## TAK Chat 的設定

位置：ATAK 的 Settings → Tool Preferences → Specific Tool Preferences → TAK Chat Preferences。下表的欄位名稱是 TAK Chat 1.14 英文介面的文字。

| 欄位 | Key | 值 |
| --- | --- | --- |
| Connection Enabled | `takchatEnabled` | 開啟 |
| Use TAK Server Credentials | `takchatUseTakServerCreds` | 關閉 |
| Chat Credentials | 存在憑證資料庫 | `<名稱>@takbox.local` 與 `runtime/secrets/xmpp_user_<名稱>` 的內容 |
| Enforce TLS Encryption | `takchatRequireSSL` | 開啟 |
| Enforce Hostname Validation | `takchatRequireHostnameValidation` | 開啟 |
| Use TAK Server TrustStore | `takchatUseTakServerTrustStore` | 關閉 |
| Chat TrustStore Location、Chat TrustStore Password | 存在憑證資料庫 | `xmpp-truststore-ecdsa.p12` 與 `runtime/secrets/xmpp_truststore_password` 的內容 |
| Conference Server URL Prefix | `takchatServerConfPrefix` | `conference` |
| Custom Host、Chat Server Custom Host | `takchatUseCustomHost`、`takchatCustomHost` | 裝置無法解析 `takbox.local` 時開啟，填主機位址 |
| Chat Server Port | `takchatServerPort` | `5222` |

- 帳號、密碼與信任庫密碼存在 ATAK 的憑證資料庫，不能用設定檔匯入，要在裝置上輸入。其餘欄位可以用 `config/prefs/defaults` 寫入。
- 已在實機測試以資料包匯入（2026-12-06，ATAK 5.8、TAK Chat 1.14）：資料包的 `cot_streams` 項目帶 `caLocation`、`caPassword` 時，ATAK 會存下該主機的信任庫，TAK Chat 開啟 Use TAK Server TrustStore 後找得到它。`username`、`password` 兩個欄位則不會被讀取，所以帳號密碼無法用資料包帶入。這種資料包還會在 ATAK 的伺服器清單多出一筆連線，而且信任庫以主機名稱為鍵，XMPP 網域與 TAK Server 同名時會互相覆蓋，不建議使用。
- Use TAK Server Credentials 開啟時，TAK Chat 取用 ATAK 為同一主機存下的 TAK Server 帳號密碼；找不到時改用 Chat Credentials。本專案的 TAK Server 以憑證登入，沒有這組帳號密碼。
- 已在實機測試 ATAK 的註冊連結（`tak://com.atakmap.app/enroll?host=…&username=…&token=…`），TAK Server 沒有開 `8446`（2026-12-06）：ATAK 向 `8446` 註冊失敗後，會清掉該主機的帳號密碼，並移除同一主機原有的 `8089` 連線；TAK Chat 沒有取得帳密。這條路必須讓註冊成功才能用，也就是要開 `8446` 並在 TAK Server 內設定簽發用的 keystore。
- TAK Chat 1.14 的程式指定 `TLSv1.2`。實機連線的結果是 TLS 1.2 配 `ECDHE-ECDSA-AES256-GCM-SHA384`。

## 免輸入的登入流程（測試）

目的是讓使用者不必在裝置上輸入帳號密碼就能登入 TAK Server 與 TAK Chat。這個流程只在本機測試過（2026-12-06，ATAK 5.8、TAK Chat 1.14、TAK Server 5.9），沒有納入預設部署，因為它需要兩項放寬：

| 放寬 | 內容 | 代價 |
| --- | --- | --- |
| 開放 `8446` 的憑證註冊 | `CoreConfig.xml` 加上 `cert_https` connector 與 `certificateSigning`，以 OpenLDAP 的帳號密碼做 HTTP Basic 驗證 | TAK Server 的行程要能讀取簽發用 CA 的私鑰 |
| XMPP 憑證改由 TAK 的 CA 簽發 | 伺服器金鑰仍是 ECDSA P-384，憑證由 TAK 的中繼 CA 簽發；以 `XMPP_CERT_CHAIN=takca` 選用 `runtime/pki/xmpp/server/takca-key.pem` 與 `takca-fullchain.pem` | 憑證鏈的簽章是 RSA 配 SHA-256，不符合 CNSA 1.0；交握的簽章仍是 ECDSA P-384 配 SHA-384 |

測試時這兩組檔案是手動產生的，`provision_xmpp.py` 沒有對應的指令。

另有一個只用於測試的設定 `XMPP_CLIENT_CERT=request`：服務在 TLS 交握時向用戶端要求憑證，信任 `runtime/pki/xmpp/server/client-ca.pem` 內的 CA，但不強制、登入也不使用它。實測 TAK Chat 1.14 不會送出用戶端憑證，所以 XMPP 無法改用憑證登入，見[生命週期設計草案](../plans/enrollment-ldap-xmpp-lifecycle.md#7-xmpp-能不能不靠密碼)。

流程：

1. 裝置匯入一個資料包，內容只有 TAK CA 的信任庫與 TAK Chat 的設定。`cot_streams` 項目帶 `caLocation`、`caPassword`，`enabled0` 與 `useAuth0` 都是 `false`；TAK Chat 的設定是 `takchatUseTakServerCreds`、`takchatUseTakServerTrustStore` 為 `true`，`takchatUseTakServerCreds_host` 與 `takchatUseTakServerCreds_hostOverride` 為 `takbox.local`。
2. 裝置開啟註冊連結 `tak://com.atakmap.app/enroll?host=takbox.local&username=<名稱>&token=<密碼>`（QR code 的內容相同）。ATAK 顯示 Registering device with TAK Server 的確認視窗，使用者按 Yes。
3. ATAK 向 `8446` 取得用戶端憑證，`8089` 的連線轉為已連線。TAK Chat 取用同一主機的帳號密碼，以 `<名稱>@takbox.local` 登入 XMPP。

結果：

- 兩個目錄使用者各測一次，Prosody 都記錄該使用者以 LDAP 驗證登入。第二次測試前先移除了裝置上的 `takbox.local` 連線，資料包只含 TAK CA，登入的是新註冊的使用者，所以帳號密碼確實來自註冊。
- 整個過程在裝置上只按一次 Yes，沒有輸入任何文字。
- 資料包的 `useAuth0` 若是 `true`，ATAK 啟動時會跳出 Enter Credentials 要求輸入帳密；按取消會清掉該主機的帳號密碼。所以資料包不要設定 `useAuth0`。
- 註冊連結要在 ATAK 載入完成後才開啟，載入途中送出的連結會被丟棄。
- TAK Chat 面板上顯示的名稱是 Chat Credentials 存下的舊帳號，不一定是實際登入的帳號；以伺服器的紀錄為準。
- 註冊連結與 QR code 含有密碼，等同帳號密碼本身，不能當成一般的下載連結散布。

## 回復

```powershell
docker compose --profile xmpp stop tak-xmpp
```

帳號與訊息留在 volume `xmpp-data`。確定不再使用時才移除 volume 與 `runtime/pki/xmpp/`。
