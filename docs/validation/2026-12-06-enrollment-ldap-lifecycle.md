# `8446` 註冊憑證的生命週期：目錄斷線、撤銷與密碼移除

日期：2026-12-06（時間為 UTC+8）。為[生命週期設計草案](../plans/enrollment-ldap-xmpp-lifecycle.md)量測幾個關鍵假設。環境沿用同日[免輸入登入測試](2026-12-06-xmpp-prosody-tls.md#tak-chat-實機與免輸入登入)的測試設定：TAK Server 5.9-RELEASE-24 開啟 `8446` 註冊（`validityDays="1"`），`x509checkRevocation="true"`，啟用 `ldap` profile；Prosody 為 `XMPP_AUTH=ldap`。這些是 `runtime/` 內的測試設定，不是預設部署。

## 方法

- 帳號：目錄內的 `ldap-test-a`、`ldap-test-b`。實體手機以 `ldap-test-b` 註冊並保持連線，作為「既有連線」的觀察對象。
- PC 探測腳本一：以帳號密碼對 `8446` 的 `/Marti/api/tls/config` 做 HTTP Basic，並對 `5222` 做 STARTTLS 與 `PLAIN` 登入，只輸出狀態。
- PC 探測腳本二：產生金鑰與 CSR，送到 `/Marti/api/tls/signClient/v2` 取得憑證；再以這張憑證連 `8089`，回報交握結果與連線是否被伺服器關閉。
- 管理 API：以管理員憑證連 `8443`，`GET /Marti/api/certadmin/cert` 列出憑證，`DELETE /Marti/api/certadmin/cert/revoke/<id>` 撤銷。
- 腳本是一次性的測試工具，沒有納入版本庫。

## 結果

### 目錄斷線

停止 `tak-ldap` 容器約兩分鐘，再啟動。

| 時間點 | `8446`（正確密碼） | XMPP 登入（正確密碼） |
| --- | --- | --- |
| 斷線前 | `200`，0.1 秒 | 成功，0.1 秒 |
| 斷線前，錯誤密碼 | `401` | `not-authorized` |
| 停止後立刻 | 連線逾時（20 秒） | `not-authorized`，4 秒 |
| 停止後 44 到 62 秒 | `401`，4 到 8 秒 | `not-authorized`，12 秒 |
| 啟動後 5 秒 | `401` | 成功 |
| 啟動後 21 秒 | `200` | 成功 |

- 斷線時，用戶端收到的結果和密碼錯誤相同，無法分辨。
- Prosody 記錄 `LDAP: Can't contact LDAP server`。
- 手機既有的 `8089` 連線在斷線期間維持 `connected=true`。

### TAK 的憑證清單

`GET /Marti/api/certadmin/cert` 列出所有經 `8446` 簽發的憑證，每筆有使用者、主旨、序號、裝置 UID、簽發時間、到期時間與撤銷時間。手機兩次註冊與 PC 的註冊都在清單內。專案控制台簽發的憑證不在這份清單（[先前的紀錄](2026-11-14-revocation-quarantine-groupless.md)）。

### 重複註冊

同一個帳號 `ldap-test-a` 以同一組密碼從 PC 連續註冊三次，加上手機先前的一次，共取得四張憑證（不含後面以權杖取得的一張），每次都回 `200`。伺服器沒有張數限制，也沒有讓舊憑證失效。

### 撤銷

| 測試 | 結果 |
| --- | --- |
| 未撤銷的註冊憑證連 `8089` | 交握成功（TLS 1.3），伺服器送出資料，連線維持 |
| 撤銷後，同一張憑證連 `8089` | 交握成功，隨即被伺服器關閉 |
| 撤銷後，同一張憑證連 `8443` | `500` |
| 未撤銷的註冊憑證連 `8443` | `200` |
| 既有連線：先維持 26 秒確認沒有被關閉，再撤銷 | 撤銷的 API 回應後，連線已被伺服器關閉（1 秒內） |

- 全程沒有重啟 TAK Server，也沒有重建輸入埠。
- 撤銷後 `runtime/tak/certs/` 的三個 CRL 檔時間沒有變。這種撤銷是應用層的檢查，不經過 CRL。
- 撤銷是在 TLS 交握之後才生效：交握本身成功，連線接著被關閉。

### 移除目錄密碼

以管理帳號刪除 `ldap-test-a` 的 `userPassword`。

| 帳號 | `8446` | XMPP 登入 |
| --- | --- | --- |
| `ldap-test-a`（密碼已刪） | `401` | `not-authorized` |
| `ldap-test-b`（未變動） | `200` | 成功 |
| `ldap-test-a`（以原密碼重設後） | `200` | 成功 |

變更立即生效，沒有快取造成的延遲。

### 密碼換成 OAuth 權杖

目前的 `8446` connector 只設了 `clientAuth="false"`，沒有關閉其他功能；`CoreConfig.xml` 沒有設定 `adminGroup`。

| 測試 | 結果 |
| --- | --- |
| 以帳號密碼向 `/oauth/token`（password grant）取權杖 | `200`，`expires_in` 是 7799 秒 |
| 以權杖（Bearer）呼叫 `/Marti/api/tls/config` | `200` |
| 把權杖當成 Basic 的密碼 | `401` |
| 以權杖呼叫 `/Marti/api/version`、`/Marti/api/contacts/all` | `200` |
| `/webtak/index.html`（不帶驗證）、`/Marti/`（Basic） | `403` |
| 取得權杖後刪除目錄密碼，再以密碼取新權杖 | `401` |
| 取得權杖後刪除目錄密碼，以**原本的權杖**送 CSR 到 `signClient/v2` | `200`，取得憑證；這張憑證連 `8089` 成功 |

最後一列取得的憑證已撤銷，密碼已恢復。

### XMPP 的管理、分組與權限（實驗容器）

另起一個不對外的容器，使用部署的同一個映像（`prosodyim/prosody:13.0`，13.0 nightly build 109），設定以 `config/xmpp/prosody.cfg.lua` 為基礎，改成內部帳號、網域 `lab.test`，加上 `admin_shell` 與 `groups`，TLS 沿用 `cnsa1`。四個測試帳號：兩個同組、一個另一組、一個沒有組。用戶端是 PC 上的腳本。沒有連到部署的目錄，也沒有更動部署的容器。

| 項目 | 結果 |
| --- | --- |
| `admin_shell` | 通過。只用容器內的 unix socket；列出連線、看 TLS、關閉連線、設定角色、重新載入模組都可用 |
| 停用內部帳號 | 通過。`user:disable` 立刻關閉線上連線（`not-authorized`、Account disabled），重新登入得到 `account-disabled`；`user:enable` 恢復。`user:password` 也關閉線上連線 |
| `mod_groups` | 通過。同組互為聯絡人（`subscription=both`），直接互收上線狀態；不同組與無組的名單是空的。改檔並重新載入後，線上的連線不會更新，重新登入才套用 |
| 限制建立聊天室 | 通過。一般使用者得到 `not-allowed` |
| 成員限定的聊天室 | 通過。成員可加入，非成員得到 `registration-required`；探索清單對所有人都是空的；移除成員資格立刻把人移出；容器重啟後保留 |
| 跨小隊一對一訊息 | 預設全部送達。社群模組 `mod_firewall`（revision `4c95ab5c5a1f`）可載入；以 `FROM GROUP`、`TO GROUP` 成對的規則只擋兩組之間，寄件者收到 `policy-violation`。`CROSSING GROUPS` 會連無組的人一起擋 |
| stream management | 通過。休眠預設 10 分鐘；續連要先登入；`c2s:close` 或停用帳號後無法續連 |
| 保存 | `mod_offline` 自動載入，離線訊息沒有到期設定；`archive_expires_after` 只作用於個人封存；`user:delete` 之後其他人的封存、聊天室成員資格與 `groups_file` 仍留著 |
| `mod_auth_ldap`（讀原始碼） | `user:list`、`user:delete`、`user:disable`、`user:enable`、`user:create` 都不支援；`ldap_filter` 同時用於存在檢查與登入 |

### XMPP 的憑證登入

**伺服器端（實驗容器）。** 同一個映像，自建的測試 PKI（RSA 根 CA、中繼 CA、主旨為 `CN=<帳號>, OU=Enrolled, O=TAK Local` 的用戶端憑證），TLS 沿用 `cnsa1`。

| 項目 | 結果 |
| --- | --- |
| 預設是否要求用戶端憑證 | 否 |
| `c2s_ssl = { cafile = ..., capath = false, verify = { "peer", "client_once" } }` | 送出憑證要求但不強制；沒有憑證的用戶端在 TLS 1.2 與 1.3 都照常登入 |
| 只有 `SignatureAlgorithms`（ECDSA）的 OpenSSL 設定 | 憑證要求只列 ECDSA；帶 RSA 憑證的用戶端不會送出憑證 |
| 加上 `ClientSignatureAlgorithms`（含 RSA） | RSA 憑證送出，鏈驗證通過；伺服器自己的簽章仍只有 ECDSA |
| 內建模組是否提供 `EXTERNAL` | 否。社群模組 `mod_auth_ccert` 只認憑證內的 XMPP 位址或電子郵件，只有 CN 的憑證登入失敗 |
| 自訂驗證模組：憑證有效、恰好一個 CN、CN 等於登入帳號、`OU=Enrolled` | 以錯誤的密碼登入成功 |
| 同上，但帳號填別人、沒有憑證、兩個 CN、沒有 `OU=Enrolled` | `not-authorized` |
| 其他 CA 簽的憑證、過期的憑證 | TLS 交握失敗 |
| 沒有設定 `capath = false` | 映像內的公開 CA 也被信任；外部 CA 簽的同名憑證登入成功 |
| 撤銷 | CRL 併入 `cafile` 並開啟 `crl_check` 可用，換檔後要重新載入設定；序號的拒絕清單立即生效；撤銷不會中斷已連線的連線，要另外停用帳號或關閉連線 |

**用戶端（實機）。** 測試用的 `tak-xmpp` 以 `XMPP_CLIENT_CERT=request` 重新建立，信任 TAK 的 CA 鏈，並載入 `admin_shell` 以列出每條連線的用戶端憑證。

| 用戶端 | 結果 |
| --- | --- |
| PC 測試用戶端，帶註冊取得的憑證，TLS 1.2 與 1.3 | 登入成功；伺服器列出憑證的主旨、簽發者、序號與效期，鏈驗證通過 |
| 手機的 TAK Chat 1.14（Use TAK Server Credentials 與 Use TAK Server TrustStore 開啟），容器重建後自動重連 | 登入成功，TLS 1.2；伺服器列出 `NO CLIENT CERTIFICATE` |

TAK Chat 1.14 在伺服器要求時沒有送出用戶端憑證，所以無法以憑證登入 XMPP。

### 方案 A：註冊後刪除目錄密碼，XMPP 用內部帳號（實機）

`tak-xmpp` 以 `XMPP_AUTH=internal`、`XMPP_CERT_CHAIN=takca` 重新建立，不要求用戶端憑證。為 `ldap-test-a` 產生新的隨機權杖，寫入目錄的 `userPassword`，並以同一個權杖建立 Prosody 的內部帳號。一支監看程式輪詢 TAK 的憑證清單，看到這個帳號的新憑證就刪除目錄密碼。手機已經匯入只含 TAK CA 信任庫與 TAK Chat 設定的資料包。

| 步驟 | 結果 |
| --- | --- |
| 手機開啟註冊連結並按 Yes | `8089` 連線建立。憑證清單在 16 秒後出現新憑證，監看程式隨即刪除目錄密碼 |
| 刪除後以同一組密碼對 `8446` 驗證 | `401` |
| 刪除後 PC 以同一組密碼登入 XMPP | 成功 |
| 手機的 TAK Chat，註冊完成後不重新啟動 | 沒有以新帳密重新登入；伺服器上這個帳號沒有連線 |
| 重新啟動 ATAK | `8089` 以憑證連線；TAK Chat 以 `ldap-test-a` 登入，TLS 1.2，機制為 `SCRAM-SHA-1` |
| `user:disable` 這個帳號 | 手機的連線立刻被關閉；TAK Chat 重試一次得到 `account-disabled`，之後停止重試 |
| `user:enable` 之後等 75 秒 | TAK Chat 沒有自行重連 |
| 再重新啟動 ATAK | TAK Chat 登入成功，帳密沒有被清掉 |

過程中觀察到的事：

- 手機上原有的註冊憑證只剩不到一天效期，ATAK 跳出「TLS certificate expires in 0 days」的提醒視窗。它只是提醒，沒有自動重新註冊。
- 提醒視窗擋在前面時送出的註冊連結看起來沒有反應，所以又送了一次。結果手機註冊了兩次，相隔約一分鐘，清單上多了兩張有效憑證。第二次註冊發生在第一張憑證出現之後；刪除目錄密碼與第二次註冊的先後沒有逐秒對照，所以不能據此判斷第二次用的是密碼還是先前取得的權杖。
- 新權杖和手機先前存的密碼不同，而且 Prosody 的內部帳號只有這一組密碼，所以 TAK Chat 登入用的是這次註冊連結帶入的權杖。

## 結論

1. 目錄斷線只影響以密碼驗證的動作：`8446` 註冊與 `ldap` 模式的 XMPP 新登入。憑證連線不受影響。
2. 經 `8446` 簽發的憑證由 TAK 自己記錄，可以即時撤銷，既有連線也會被切斷。這比專案控制台簽發的憑證（CRL，要重建輸入埠或重啟）快。
3. 帳號可以無限次重複註冊。撤銷憑證之後，只要密碼還有效，持有密碼的裝置就能再取得一張。封鎖要先讓密碼失效，再撤銷憑證。
4. 密碼從目錄移除後，以密碼做的註冊與 XMPP 登入同時失效。所以「註冊後刪除密碼」和「XMPP 直接向目錄驗證」不能並存。
5. XMPP 不靠密碼登入在伺服器端做得到，TAK Chat 1.14 做不到，因為它不送用戶端憑證。XMPP 仍然需要一組長期有效的密碼。
6. 刪除密碼不能立刻關閉註冊：刪除之前取得的 OAuth 權杖在效期內（約 130 分鐘）仍能取得憑證。封鎖與一次性密碼的流程都要把這段時間算進去，並持續監看憑證清單。
7. 方案 A 在實機上可行：目錄密碼刪除後 `8446` 不再接受它，TAK 連線靠憑證、TAK Chat 靠 Prosody 的內部帳號繼續運作，停用內部帳號可以立刻中斷聊天。TAK Chat 在帳密更換或帳號恢復之後不會自己重新登入，要重新啟動 ATAK。

## 沒有測試

- 手機端：撤銷後 ATAK 的畫面、是否自動重試註冊；憑證到期時是否自動重新註冊。這次被撤銷的都是 PC 取得的憑證，手機的憑證沒有動。
- 目錄斷線時既有的 XMPP 連線是否維持，以及新的 `8089` 憑證連線拿到的群組（後者見[先前的紀錄](2026-11-14-openldap-batch-abc.md)）。
- 註冊取得的憑證被分到哪些群組。
- 管理介面 Client Certificates 頁面的操作；這次只用 API。
- TAK Chat 在手機上怎麼顯示共用名單、成員限定的聊天室與被擋下的訊息。實驗容器的結果都來自 PC 的測試用戶端。
- `ldap_filter` 的 `memberOf` 條件。
- 資料庫還原後撤銷狀態是否保留。
- 撤銷 API 的路徑是依回應碼與清單的撤銷時間確認的，官方指南沒有列出這個路徑。

- 方案 A：收發訊息、在 TAK Chat 的設定頁重新開關連線能否取代重新啟動 ATAK、憑證到期後的行為、全新安裝的手機。

測試留下的狀態：TAK 的憑證清單多了四筆已撤銷的 PC 測試憑證與數筆手機的有效測試憑證（效期 1 天）；`ldap-test-a` 的目錄密碼已刪除，它的 XMPP 密碼只存在 Prosody 的內部帳號；`tak-xmpp` 以 `XMPP_AUTH=internal` 執行。
