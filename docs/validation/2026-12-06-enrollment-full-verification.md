# `8446` 註冊的完整驗證：連線加密、目錄搭配、短效密碼與安全管理

日期：2026-12-06（時間為 UTC+8）。接續同日的[註冊憑證生命週期](2026-12-06-enrollment-ldap-lifecycle.md)，量測[生命週期設計草案](../plans/enrollment-ldap-xmpp-lifecycle.md)第 8 節還沒驗證的項目，並回答四個問題：連線方式是否符合 CNSA 1.0 與 2.0；註冊搭配 LDAP 與目錄斷線時的行為；能不能設定短效或限次的註冊密碼；開放註冊之後的安全管理。前一份紀錄已量測的項目（斷線時 `8446` 的逾時與恢復時間、撤銷的時效、重複註冊、刪除密碼與 OAuth 權杖的視窗）這裡不重測，只在需要時引用。

每個結果標示來源：

- **主堆疊**：在本機執行中的部署上以 PC 量測。這是保留中的測試設定（`8446` 開啟、`validityDays="1"`、`x509checkRevocation="true"`、`ldap` profile、`tak-xmpp` 以 `XMPP_AUTH=internal` 執行），不是預設部署。
- **實驗堆疊**：另起的 TAK Server 實驗環境，量測需要修改設定或重啟的項目，見下面的方法。
- **推論**：沒有直接量測，由其他結果或原始碼推得。

## 方法

| 項目 | 做法 |
| --- | --- |
| TLS 掃描 | 主機的 OpenSSL 3.6.5（支援 ML-KEM 與 ML-DSA）逐一測試協定版本、TLS 1.2 套件、TLS 1.3 套件、金鑰交換群組與伺服器簽章演算法，並讀出伺服器要求的用戶端簽章演算法與憑證鏈。`8089`、`8443` 用註冊取得的測試憑證 |
| 註冊用戶端 | PC 上的一次性腳本：產生金鑰與 CSR，以 HTTP Basic 或 Bearer 送到 `/Marti/api/tls/signClient/v2`，再以取得的憑證連 `8089` 與 `8443` |
| 管理 API | 以管理員憑證連 `8443`：`/Marti/api/certadmin/cert`、`/Marti/api/subscriptions/all`、撤銷 API |
| 目錄 | 在 `tak-ldap` 容器內以管理帳號執行 `ldapadd`、`ldapmodify`、`ldappasswd`、`ldapsearch` |
| 實驗堆疊 | 另一個 compose 專案：同樣的 `takserver-hardened` 與 `takserver-db-hardened` 映像、自己的資料庫 volume 與網路，通訊埠只綁 `127.0.0.1`；自建的測試 CA（ECDSA P-384 根與中繼、ML-DSA-87 根與中繼、RSA 3072 伺服器憑證），檔案帳號驗證。不連主堆疊的資料庫與目錄，簽出的憑證不被主堆疊信任 |
| XMPP 實驗容器 | 同一個 Prosody 映像，`XMPP_AUTH=ldap`，掛上 `tak-backend` 網路連主堆疊的目錄，通訊埠只綁 `127.0.0.1`；只改 `ldap_filter` |
| 測試帳號 | 另建 `ldap-test-c` 到 `ldap-test-h`、群組 `tak_charlie` 與 `tak_delta`、兩個密碼政策；`ldap-test-a`、`ldap-test-b` 沒有動。測完全部刪除，見文末 |

腳本與原始輸出放在工作階段的暫存目錄，沒有納入版本庫。

## 1. 連線加密與 CNSA

### 主堆疊三個通訊埠接受什麼（主堆疊）

| | `8446`（Tomcat／JSSE） | `8443`（Tomcat／JSSE） | `8089`（Netty／BoringSSL） |
| --- | --- | --- | --- |
| 協定 | TLS 1.2、1.3；1.0、1.1 拒絕 | 同左 | 同左 |
| TLS 1.3 套件 | AES-256-GCM、AES-128-GCM、ChaCha20 | 同左 | 同左 |
| TLS 1.2 套件 | 14 種：ECDHE／DHE 搭配 RSA，GCM、ChaCha20，以及 CBC（含 SHA-1 HMAC） | 同左 | 7 種：ECDHE-RSA 的 GCM 與 CBC，**另有不具前向保密的 RSA 金鑰交換** `AES128-GCM-SHA256`、`AES256-SHA`、`AES128-SHA` |
| 金鑰交換群組 | X25519、X448、P-256、P-384、P-521、ffdhe2048 到 8192、`X25519MLKEM768`、`SecP256r1MLKEM768`、`SecP384r1MLKEM1024` | 同左 | X25519、P-256、P-384、P-521、`X25519MLKEM768` |
| 純 `MLKEM1024` | 拒絕 | 拒絕 | 拒絕 |
| OpenSSL 預設協商 | TLS 1.3、AES-256-GCM、`X25519MLKEM768`、`rsa_pss_rsae_sha256` | 同左 | 同左 |
| 伺服器簽章 | RSA-PSS SHA-256／384／512；TLS 1.2 另有 PKCS#1；沒有 ECDSA、ML-DSA | 同左 | 同左 |
| 要求用戶端憑證的簽章演算法 | 不要求用戶端憑證 | TLS 1.3：ECDSA、RSA-PSS、EdDSA；TLS 1.2 另加 PKCS#1 與 SHA-224 | 含 `RSA+SHA1` |
| 伺服器憑證鏈 | 終端、中繼、根都是 RSA 4096，`sha256WithRSAEncryption` | 同左 | 同左 |
| 只提供 CNSA 1.0 組合的用戶端（AES-256-GCM-SHA384、P-384、RSA-PSS SHA-384） | 連線成功 | 連線成功 | 連線成功 |
| `SecP384r1MLKEM1024` 搭配 AES-256 | 連線成功 | 連線成功 | 拒絕 |

套件與群組大致依用戶端的偏好選擇：用戶端把 AES-128 排前面時三個埠都選 AES-128。

### 註冊簽發的內容（主堆疊）

`/Marti/api/tls/config` 只回傳主旨的名稱欄位（`O`、`OU`），沒有告訴用戶端要用什麼金鑰類型或長度。

| CSR | 結果 |
| --- | --- |
| RSA 1024、2048、3072、4096 | 簽發 |
| ECDSA P-256、P-384、P-521 | 簽發 |
| Ed25519 | 簽發 |
| ML-DSA-65、ML-DSA-87 | 簽發（RSA 簽章的憑證，內含 ML-DSA 公鑰） |
| CSR 本身以 SHA-1 簽章 | 簽發 |
| CN 與登入帳號不同（填另一個帳號或 `admin`） | `500`，記錄 `CSR validation failed` |
| 沒有 `O`、`OU`，或多一個 `L` | `500`，記錄 `Required RDN not found in CSR` |
| CSR 要求 `CA:TRUE` 與 SAN | 簽發，兩者都被忽略 |
| 內容不是 CSR | `500` |

簽發的憑證：

- 簽章一律是 `sha256WithRSAEncryption`，由 `TAKServerCAConfig` 的 `signatureAlg` 決定，和 CSR 無關。
- `notBefore` 是簽發時間減 12 小時（`validityNotBeforeOffsetMinutes` 預設 720），所以 `validityDays="1"` 實際涵蓋 1.5 天。
- 擴充欄位：`keyUsage`（critical）為 digitalSignature、nonRepudiation、keyAgreement；`extendedKeyUsage` 為 clientAuth 加上 OID `1.2.840.113549.1.9.7`；沒有 SAN、金鑰識別碼與 CRL 發布點。

取得的憑證能不能連線：

| 用戶端金鑰 | `8443` | `8089` |
| --- | --- | --- |
| RSA 1024 | `200` | 接受，連線維持 |
| RSA 3072、P-384 | `200` | 接受 |
| Ed25519 | `200` | 拒絕 |
| ML-DSA-87 | 拒絕 | 拒絕 |

**沒有最低金鑰長度：RSA 1024 的憑證可以註冊，而且兩個埠都接受。**

### 在實驗堆疊試設定（實驗堆疊）

| 設定 | 結果 |
| --- | --- |
| 伺服器金鑰改成 ECDSA P-384 | API 無法啟動。OAuth 權杖的簽章元件把伺服器金鑰當成 RSA 公鑰轉型失敗。伺服器金鑰必須是 RSA |
| 伺服器金鑰 RSA 3072，由 ECDSA P-384 的中繼以 SHA-384 簽發 | 正常啟動 |
| 註冊 CA 改成 ECDSA P-384、`signatureAlg="SHA384WithECDSA"` | 註冊回 `500`。CA 私鑰在 TAK 的行程之間經 Ignite 序列化，Java 的模組限制擋住 EC 私鑰 |
| 同上，加上 `JAVA_TOOL_OPTIONS=--add-opens=java.base/sun.security.ec=ALL-UNNAMED` | 註冊成功，憑證為 `ecdsa-with-SHA384`。只放在 `JDK_JAVA_OPTIONS` 無效，映像會覆蓋這個變數 |
| 註冊 CA 改成 ML-DSA-87、`signatureAlg="ML-DSA-87"`，再加開 `sun.security.pkcs`、`provider`、`x509`、`util` | 註冊成功，簽章 OID 為 id-ml-dsa-87 |
| ML-DSA 簽發的憑證（ML-DSA 鏈已加入信任庫）連 `8443`、`8089` | 都失敗：TLS 1.2 `certificate unknown`，TLS 1.3 用戶端不送出憑證或伺服器內部錯誤 |
| `network` 的 `webCiphers="TLS_AES_256_GCM_SHA384,TLS_ECDHE_RSA_WITH_AES_256_GCM_SHA384,…"` | `8443`：TLS 1.2 與 1.3 都只剩 AES-256。`8446`：TLS 1.2 只剩 `ECDHE-RSA-AES256-GCM-SHA384`，**TLS 1.3 仍接受 AES-128 與 ChaCha20**；加上 `-Djdk.tls.server.cipherSuites` 也一樣 |
| `security` 的 `tls` 設 `ciphers`（Java 名稱，含或不含 TLS 1.3 名稱） | **`8089` 沒有套用**，7 種 TLS 1.2 套件照舊 |
| `input` 設 `coreVersion2TlsVersions="TLSv1.3"` | `8089` 拒絕 TLS 1.2 |
| `-Djdk.tls.namedGroups=SecP384r1MLKEM1024,secp384r1` | 三個埠都生效。`8443`、`8446` 只接受這兩個群組；`8089` 只接受 P-384（BoringSSL 沒有 `SecP384r1MLKEM1024`） |
| `-Djdk.tls.server.SignatureSchemes=ecdsa_secp384r1_sha384,rsa_pss_rsae_sha384,rsa_pss_rsae_sha512` | `8443`、`8446` 只用 SHA-384／512 簽章，也只要求這些用戶端簽章；`8089` 不受影響，預設仍以 `rsa_pss_rsae_sha256` 簽章 |
| `TAKServerCAConfig` 的 `validityHours="2"` | 憑證到期時間為簽發後 2 小時（`notBefore` 仍提前 12 小時） |

### CNSA 對照

CNSA 1.0：TLS 1.2 以上、AES-256、ECDHE P-384、SHA-384、RSA 3072 以上或 ECDSA P-384。CNSA 2.0：ML-KEM-1024、ML-DSA-87、AES-256、SHA-384／512、TLS 1.3。

| 對象 | CNSA 1.0 | CNSA 2.0 |
| --- | --- | --- |
| `8446` | **現狀不符合**：接受非 CNSA 的套件與群組；憑證鏈以 SHA-256 簽章。**可設定到大致符合**：RSA 3072 以上的伺服器金鑰、SHA-384 簽章的鏈、`webCiphers`、`jdk.tls.namedGroups=secp384r1`、`jdk.tls.server.SignatureSchemes`（實驗堆疊量測）。殘留：TLS 1.3 仍接受 AES-128 與 ChaCha20，只能靠用戶端不選 | **不可能**：伺服器金鑰必須是 RSA，JSSE 也不支援 ML-DSA 的 TLS 簽章。金鑰交換可用 `SecP384r1MLKEM1024` 混合式（不是純 ML-KEM-1024） |
| `8443` | 現狀不符合。**可設定到符合**：同上，`webCiphers` 在這個埠連 TLS 1.3 也生效（實驗堆疊量測） | 不可能，理由同上；混合式 `SecP384r1MLKEM1024` 可用 |
| `8089` | 現狀不符合，且有 static RSA 與 CBC 套件。**部分可設定**：`coreVersion2TlsVersions="TLSv1.3"` 去掉 TLS 1.2，`jdk.tls.namedGroups` 限成 P-384（實驗堆疊量測）。殘留：TLS 1.3 的 AES-128、ChaCha20 拿不掉；伺服器預設以 SHA-256 簽章，要用戶端只提供 SHA-384 才會改用 | 不可能：BoringSSL 不支援 `SecP384r1MLKEM1024` 與 ML-KEM-1024，也不支援 ML-DSA |
| TAK CA 與伺服器憑證鏈 | 現狀不符合（SHA-256）。**可設定到符合**：根與中繼改 ECDSA P-384 或 RSA 3072 以上以 SHA-384 簽章，伺服器金鑰維持 RSA 3072 以上 | 不可能：ML-DSA 的鏈在 TLS 用不上 |
| 註冊簽發的用戶端憑證 | 現狀不符合（SHA-256 簽章，接受任何金鑰）。**可設定到大致符合**：`signatureAlg="SHA384WithRSA"`（RSA CA）或 ECDSA P-384 CA 加 `--add-opens`。殘留：伺服器不檢查用戶端金鑰類型與長度，要另外偵測 | CA 可以簽 ML-DSA-87，但簽出的憑證在 `8443`、`8089` 都不能用，等於不可能 |
| OAuth 權杖（JWT） | `RS256`，以伺服器的 TLS 私鑰簽章（實驗堆疊讀權杖標頭）；沒有設定可改 | 不可能 |

說明：

- 「不可能」是指這個 TAK Server 版本（5.9-RELEASE-24，Java 25，Netty tcnative BoringSSL 2.0.84）。
- 開放 `8446` 時要讓 ATAK 也只提供 CNSA 組合才算符合。ATAK 5.8 提供 AES-256、P-384 與 SHA-384，伺服器收緊之後應該連得上；但它也提供 AES-128 與 ChaCha20，而且註冊時有一條連線談成 `TLS_AES_128_GCM_SHA256`。見[第 5 節](#5-手機實測v17v1v14v3主堆疊)。

## 2. 註冊搭配目錄與目錄斷線

### 群組與裝置設定檔（V15，主堆疊）

- `ldap-test-c` 是 `tak_charlie` 的成員。它註冊的憑證連上 `8089` 後，`subscriptions/all` 顯示群組 `tak_charlie` 的 IN 與 OUT。群組名稱就是目錄的群組 CN。
- 註冊後 ATAK 會讀的 `/Marti/api/tls/profile/enrollment` 回 `204`：目前沒有設定任何裝置設定檔，所以註冊不會帶出設定檔。`/Marti/api/device/profile/*` 以 Basic 讀取得到 `403`。

### Prosody 的 `memberOf` 條件（V5，XMPP 實驗容器）

`ldap_filter = "(&(objectClass=inetOrgPerson)(memberOf=cn=tak_charlie,ou=Group,dc=tak,dc=local)(uid=$user))"`：

| 帳號 | 結果 |
| --- | --- |
| `ldap-test-c`（`tak_charlie` 成員，正確密碼） | 登入成功 |
| `ldap-test-b`（`tak_bravo` 成員，正確密碼） | `not-authorized` |

### 目錄斷線（V10，主堆疊加 XMPP 實驗容器）

停止 `tak-ldap` 約 107 秒，超過 TAK 的 `updateinterval`（60 秒），再啟動。`ldap-test-c` 在斷線前已有一條 `8089` 連線、一個 OAuth 權杖、一條連到 XMPP 實驗容器（`ldap` 模式）的連線。

| 時間點 | 既有 `8089` 連線的群組 | 新的 `8089` 連線 | `8446` Basic | 斷線前取得的權杖註冊 | 以密碼換新權杖 | 既有 XMPP 連線 | XMPP 新登入 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 斷線前 | `tak_charlie` | `tak_charlie` | `200` | `200` | `200` | 回應 ping | 成功 |
| 斷線約 40 秒 | `tak_charlie` | 接受，進 `__ANON__` | `401` | **`200`** | `401` | 回應 ping | 失敗（4 秒） |
| 斷線約 95 秒 | `tak_charlie` | 接受，進 `__ANON__` | `401` | **`200`** | `401` | 回應 ping | 失敗（12 秒） |
| 恢復後 25 秒 | `tak_charlie` | `tak_charlie` | `200` | `200` | `200` | 回應 ping | 成功 |

- 既有連線的群組在斷線期間沒有被清掉，超過更新間隔也一樣。
- 新連線落到 `__ANON__`：`ldap-test-c` 不在 `UserAuthenticationFile.xml`。
- **斷線期間權杖照樣能註冊**：Bearer 驗證不經過目錄。
- 斷線後第一次以管理員憑證查 `8443` 的 `subscriptions/all`，約 30 秒沒有回應；之後的查詢正常。
- `ldap` 模式的既有 XMPP 連線維持（V10 成立）。

### 鎖定（主堆疊）

預設密碼政策：連續 5 次錯誤鎖 15 分鐘（`olcPPolicyUseLockout` 是 `FALSE`，鎖定中的帳號只收到一般的驗證失敗）。

| 測試 | 結果 |
| --- | --- |
| `ldap-test-g` 以錯誤密碼連 `8446` 6 次 | 都是 `401`，每次約 0.12 秒；第 5 次之後帳號被鎖 |
| 接著以正確密碼 | `401`，回應和密碼錯誤相同 |
| 鎖定前取得的權杖送 CSR | **`200`**，取得憑證（已撤銷） |
| `ldap-test-h`：Basic 錯 3 次，再對 `/oauth/token` 錯 2 次 | 鎖定。兩條路徑的錯誤一起累計 |
| 對不存在的帳號連續 30 次 | 都是 `401`，共 3.6 秒，沒有節流 |

知道帳號名稱的人可以讓這個帳號 15 分鐘內無法註冊。用戶端看不出是鎖定、斷線還是密碼錯誤。

## 3. 短效與限次的註冊密碼

### 目錄密碼政策（V16，主堆疊）

另建兩個政策，以 `pwdPolicySubentry` 指定給測試帳號；預設政策沒有改。OpenLDAP 2.5.13 的 schema 有 `pwdMaxAge`、`pwdEndTime`、`pwdStartTime`、`pwdGraceAuthNLimit`、`pwdMaxIdle`。

| 帳號與設定 | 到期前 | 到期後 |
| --- | --- | --- |
| `ldap-test-d`：政策 `pwdMaxAge: 120`、`pwdGraceAuthNLimit: 0` | `tls/config` `200`，註冊 `200`，取得權杖 | 約 139 秒時 `401`；以密碼換權杖 `401` |
| `ldap-test-e`：帳號上 `pwdEndTime` = 設定後 90 秒 | 同上 | 同上 |
| `ldap-test-d`、`-e` 到期前取得的權杖 | — | **註冊 `200`** |

| 帳號與設定 | 結果 |
| --- | --- |
| `ldap-test-f`：政策 `pwdMaxAge: 1`、`pwdGraceAuthNLimit: 3`，設密碼 3 秒後連續呼叫 `tls/config` | `200, 200, 200, 401, 401, 401`；目錄記下 3 筆 `pwdGraceUseTime` |
| 重設密碼後走一次 PC 的註冊流程（`tls/config`、`signClient/v2`、`tls/profile/enrollment`） | `200, 200, 204`，3 次寬限全部用完；之後 `401` |

- `pwdMaxAge` 與 `pwdEndTime` 都能由目錄強制時間上限。`pwdEndTime` 是絕對時間，不受重設密碼影響。
- `pwdGraceAuthNLimit` 搭配已到期的密碼可以限制**驗證次數**，不是註冊次數。PC 流程一次註冊用 3 次；ATAK 5.8 一次註冊也是 3 次（第 5 節，主堆疊實機）。
- 預設政策的 `pwdMustChange: TRUE` 擋不住 TAK：以管理帳號設定密碼的帳號都帶 `pwdReset: TRUE`，註冊照樣成功。
- 這些限制都只作用在密碼上。到期前換到的 OAuth 權杖在權杖效期內仍能註冊。

### OAuth 權杖的效期與關閉（實驗堆疊加主堆疊）

| 項目 | 結果 | 來源 |
| --- | --- | --- |
| 權杖效期的設定 | `network` 的 `httpSessionTimeoutMinutes`（預設 130），由 TAK 的 password grant 程式直接拿來當 access token 的效期。實驗堆疊設成 5，`expires_in` 變成 299 秒 | 實驗堆疊量測，類別反組譯 |
| 換權杖的回應 | 只有 access token，沒有 refresh token；JWT 的 `exp` 是簽發後約 7800 秒 | 主堆疊 |
| 這個設定的副作用 | 同時是網頁登入工作階段的逾時 | 推論 |
| `8446` 設 `enableAdminUI`、`enableWebtak`、`enableNonAdminUI` 為 `false`（V12） | Basic 註冊照常；`/oauth/token` 仍回 `200`；Bearer 仍可讀 `version`、`contacts/all`、`missions`、`groups/all`、`clientEndPoints`。關閉介面不會關掉權杖路徑 | 實驗堆疊 |
| `TAKServerCAConfig` 的 `useTokenExpiration="true"` | Bearer 註冊回 `500`（`ClassCastException`：`Long` 轉 `Integer`），Basic 註冊不受影響。這是程式缺陷造成的副作用，不能當成設計好的開關 | 實驗堆疊 |
| ATAK 註冊用 Basic 還是 Bearer | certadmin 清單的 `token` 欄位只有 PC 以 Bearer 註冊的那幾筆有值，手機的註冊都沒有，所以 ATAK 5.8 註冊用 Basic。第 5 節的實機註冊也沒有權杖，目錄驗證 3 次 | 主堆疊（實機） |

### 各種做法的比較

| 做法 | 限時間 | 限次數 | 剩下的視窗 | 工具停擺時 | 依據 |
| --- | --- | --- | --- | --- | --- |
| 目錄政策 `pwdMaxAge`（每帳號的政策） | 是，從設定密碼起算 | 否 | 加上權杖效期 | 不受影響，由目錄強制 | 主堆疊 |
| 帳號上的 `pwdEndTime` | 是，絕對時間 | 否 | 加上權杖效期 | 不受影響 | 主堆疊 |
| `pwdMaxAge` 很短加 `pwdGraceAuthNLimit` | 否（寬限次數本身不過期，要另配 `pwdEndTime`） | 是，以驗證次數計 | 加上權杖效期；次數要依 ATAK 的流程估 | 不受影響 | 主堆疊 |
| TAK 本身的設定 | 否 | 否 | — | — | `CoreConfig.xsd` 沒有註冊次數或期限的設定 |
| 縮短 `httpSessionTimeoutMinutes` | 縮小權杖視窗 | 否 | 等於新的效期 | 不受影響 | 實驗堆疊 |
| 監看程式：看到第一張憑證就刪除密碼 | 是 | 近似一次 | 輪詢間隔內的重複註冊，加上權杖效期 | **失效**：密碼一直有效，直到目錄政策到期 | 主流程由前一份紀錄在實機量測 |
| 一次性方案：隨機權杖當密碼，加 `pwdEndTime` 與寬限次數，監看程式刪除並撤銷多出的憑證，`httpSessionTimeoutMinutes` 縮短 | 是 | 是 | 權杖效期（縮短後數分鐘） | 由目錄的期限與次數兜底 | 組合前面的量測；整體沒有實機量測 |

建議的組合：每次發連結時寫入新的隨機密碼，同時在帳號上設 `pwdEndTime`（例如 15 分鐘），密碼政策用很短的 `pwdMaxAge` 搭配 `pwdGraceAuthNLimit`（依 ATAK 實測的次數，再留一兩次重試）。監看程式負責刪除密碼與撤銷多出的憑證，它停擺時由目錄的期限與次數擋住。`httpSessionTimeoutMinutes` 要縮短到可接受的視窗，並確認網頁管理介面的登入逾時仍然可用。

## 4. 安全管理

### 名稱與管理員（V13，主堆疊）

`UserAuthenticationFile.xml` 有一個 `ROLE_ADMIN` 的帳號 `admin`（管理員憑證的 CN 也是 `admin`）。在目錄建立 `uid=admin` 並設密碼：

| 測試 | 結果 |
| --- | --- |
| 以這個目錄帳號註冊 | `200`，取得 `CN=admin` 的憑證 |
| 以這張憑證連 `8443` 的 `/Marti/api/util/isAdmin` | `true` |
| 同一張憑證讀 `certadmin/cert`、`subscriptions/all` | `200` |
| 撤銷後 | `500` |

**目錄帳號名稱等於檔案內管理員的名稱時，註冊得到的憑證就是 TAK 管理員。** 角色是依名稱合併，不看指紋。測試憑證已撤銷，目錄帳號已刪除。

### Bearer 權杖能讀什麼（主堆疊）

一般帳號（`ldap-test-c`）在 `8446`：

| 存取 | Basic | Bearer | 不帶驗證 |
| --- | --- | --- | --- |
| `tls/config`、`tls/profile/enrollment` | `200`／`204` | `200`／`204` | `401` |
| `version`、`contacts/all`、`clientEndPoints`、`missions`、`groups/all`、`subscriptions/all`、`sync/search`、`video`、`citrap`、`missions/all/invitations`、`util/user/roles`、`/webtak/index.html` | `403` | `200` | `403` |
| `certadmin`、`util/isAdmin`、`device/profile`、`inputs/config`、`security/config`、`federations`、`plugins`、`metrics` | `403` | `403` | `403` |

- Bearer 讀到的資料依群組過濾：這個帳號只看得到自己群組的內容，看不到別的群組的連線與聯絡人。
- 密碼本身在 Basic 下只能做註冊；能讀資料的是用密碼換來的權杖。

### certadmin 清單保存 Bearer 權杖（主堆疊）

以 Bearer 註冊時，`/Marti/api/certadmin/cert` 那一筆的 `token` 欄位存的就是當時用的權杖（JWT）。以 Basic 註冊的沒有。權杖在效期內仍然有效，看得到清單的人（管理員、資料庫備份）就能拿來冒用這個使用者讀資料與再註冊。操作上：

- 把 certadmin 的回應與 TAK 資料庫備份當成含秘密的資料：不貼進工單、聊天或日誌，備份檔加密並限制存取。
- 管理工具讀清單時丟掉 `token` 欄位，不寫入自己的清冊或日誌。
- 要撤銷一個帳號時，除了撤銷憑證，還要等權杖到期或縮短 `httpSessionTimeoutMinutes`；TAK 沒有撤銷單一權杖的 API（這次沒有找到）。
- 需要佐證時只記錄「有無權杖」與到期時間，不記錄內容。

### 撤銷與資料庫還原（V11，實驗堆疊）

| 步驟 | 結果 |
| --- | --- |
| 註冊 X；以 `pg_dump` 備份；再註冊 Y；撤銷 X | X 連 `8443` 得到 `500`，Y `200` |
| 停 TAK，以 `pg_restore --clean` 還原備份，啟動 | — |
| 還原後的清單 | X 恢復成未撤銷；Y 不在清單 |
| 還原後連 `8443` | **X `200`，Y `200`** |

還原會讓撤銷失效，而且還原點之後簽發的憑證仍能連線，卻無法再用 `certadmin` 撤銷（清單沒有它）。

### 紀錄（主堆疊）

| 來源 | 內容 |
| --- | --- |
| `takserver-api-access.log` | 空的，沒有啟用存取紀錄 |
| `takserver-api.log` | 每次目錄驗證成功寫一行 `LdapAuthenticator` 的 WARN，含帳號與來源位址；失敗的驗證少有紀錄；**成功的註冊沒有紀錄**，只有失敗時的例外；沒有記錄密碼 |
| TAK 資料庫（certadmin） | 每張註冊憑證：使用者、序號、裝置 UID、簽發與到期時間、撤銷時間、Bearer 權杖 |
| 目錄的 `auditlog` overlay | 只記錄寫入（密碼變更、鎖定屬性），不記錄 bind |
| 撤銷 | TAK 在工作目錄留下 `revoke-<序號>.pem` |

### CA 私鑰

- 註冊用的簽發金鑰庫放在掛載的憑證目錄，密碼以明文寫在 `CoreConfig.xml`（主堆疊）。
- CA 私鑰會在 TAK 的行程之間經 Ignite 序列化傳遞（實驗堆疊：ECDSA 私鑰因此無法序列化，錯誤訊息指出 Ignite 的遠端工作）。
- OAuth 權杖以伺服器的 TLS 私鑰簽章（實驗堆疊）。

### 到期與續期

可以從 PC 量測的部分：同一個帳號再次註冊就得到新憑證，舊憑證不受影響（前一份紀錄）；`validityHours` 可以讓效期以小時計，最短 1 小時（屬性是整數，沒有分鐘的設定）；`notBefore` 提前 12 小時。ATAK 在到期時不會自動重新註冊，見第 5 節。

## 5. 手機實測（V17、V1、V14、V3，主堆疊）

方法：新建目錄帳號 `ldap-test-i`（`tak_alpha`），目錄與 Prosody 內部帳號用同一組隨機密碼（方案 A）。主堆疊的 `TAKServerCAConfig` 暫時改成 `validityHours="1"` 並重啟，測完改回 `validityDays="1"` 再重啟。以 adb 送出 `tak://com.atakmap.app/enroll` 連結，對話框由使用者在手機上按。監看程式在新憑證出現 60 秒後刪除目錄密碼。TLS 參數由一個暫時的容器在 TAK 的網路命名空間記錄 ClientHello 與 ServerHello，只記協定、套件、群組與簽章演算法。手機是 ATAK 5.8.0.12 與 TAK Chat 1.14。

| 項目 | 結果 |
| --- | --- |
| 驗證次數（V17） | 一次註冊在目錄驗證 3 次，在同一秒內，和 PC 流程相同 |
| 驗證方式 | Basic；憑證清單的 `token` 欄位是空的 |
| 金鑰（V17） | RSA 4096。簽發的憑證是 `sha256WithRSA`，效期依設定為 1 小時（`notBefore` 仍提前 12 小時） |
| TLS（V17） | `8446` 與 `8089` 的主要連線：用戶端提供 TLS 1.3 與 1.2（`8089` 還提供 1.0 與 1.1）、AES-256／AES-128／ChaCha20、群組 `x25519`、P-256、P-384、P-521、`x448` 與 ffdhe，沒有 ML-KEM 混合群組。伺服器選 TLS 1.3、`TLS_AES_256_GCM_SHA384`、`x25519`。註冊的三條 `8446` 連線中有一條特徵不同（帶 SNI、套件較少），談成 `TLS_AES_128_GCM_SHA256` |
| 群組 | 註冊後 `8089` 以新憑證連線，群組是 `tak_alpha` 的 IN 與 OUT |
| 連結的主機寫 IP | ATAK 顯示「The TAK Server's identity could not be verified」，因為伺服器憑證沒有這個 IP。按 Cancel 後既有的 `8089` 連線不受影響 |
| 第一次送出的連結 | ATAK 收到（日誌有 `uri processing`）但沒有顯示對話框；第二次才顯示。原因不明 |
| 裝置不信任 TAK CA | 第二台裝置（平板，ATAK 5.8.0.12）沒有 TAK CA 的信任庫時，主機寫 `takbox.local` 也一樣顯示「The TAK Server's identity could not be verified」，註冊無法進行。匯入只含 TAK CA 信任庫與 TAK Chat 設定的資料包之後，同一個連結就註冊成功（驗證 3 次、RSA 4096）。所以每台裝置在註冊之前都要先取得 TAK CA 的信任 |
| 註冊後 ATAK 不在前景 | 平板註冊成功後回到桌面，ATAK 的行程不在；重新開啟後 `8089` 以 `tak_alpha` 連線，TAK Chat 自動以新帳號登入。原因沒有追查 |
| TAK Chat（V3 的一部分） | 註冊後不重新啟動時仍以舊帳號登入；重新啟動 ATAK 後改以 `ldap-test-i` 登入 Prosody。這時目錄密碼已刪除，聊天密碼只在 Prosody 的內部帳號 |
| 到期（V1） | 到期後約 12 秒，手機送出 ping 時既有的 `8089` 連線被伺服器關閉（[20 分鐘到期測試](2026-09-26-certificate-expiry-20m.md)記載既有連線照常，和這次不同，原因沒有追查）。ATAK 之後約每 16 秒以過期憑證重連，伺服器回 `certificate unknown`；觀察 6 分鐘，ATAK 沒有連 `8446` 重新註冊，也沒有跳出視窗 |
| `401`（V14） | 以已刪除的密碼送出註冊連結：ATAK 顯示「Registration failed: Invalid credentials」，有 Cancel 與 Retry。按 Cancel 後連線仍在清單且維持啟用，帳密沒有清掉：重新啟動 ATAK 後 TAK Chat 在 10 秒內以存著的帳密登入。之後 ATAK 停止重連 `8089` |

說明：

- V1 與 V14 合起來的意思：憑證到期後，ATAK 不會自己用存著的密碼重新註冊，所以方案 A 刪除註冊密碼不會讓手機在到期時失去帳密；但到期後 `8089` 就斷了，要由操作者重發註冊連結。效期不能只看安全面，還要看重發連結的工作量。
- 前一份紀錄記載 `8446` 沒開時註冊失敗會清掉帳密並移除 `8089` 連線；這次的 `401` 沒有這樣做。兩者的差別在於伺服器有沒有回應，這次沒有再測 `8446` 不通的情況。
- 信任庫要在註冊之前送到裝置。這次用 adb 放進平板，再由使用者在 ATAK 的 Import Manager 匯入。使用者指出 ATAK 也能用和註冊相同的 `tak://` 連結方式觸發資料包的匯入，這樣產生註冊連結的工具可以先送一個匯入信任庫的連結；這個做法這次沒有實測。要注意下載資料包的那一段本身也要讓裝置信任伺服器的憑證。
- 那條談成 AES-128 的連線屬於 ATAK 的哪個元件沒有確認。收緊到 CNSA 1.0 之後，它應該改談 AES-256（它也提供 AES-256），但要實機確認。

## 6. 多裝置與桌面用戶端的訊息（V3、V6、V7，主堆疊）

方法：第二台裝置（平板，ATAK 5.8.0.12、TAK Chat 1.14）以 `ldap-test-j`（`tak_alpha`）照第 5 節的方式註冊，目錄密碼也已刪除。桌面用戶端用 Prosody 內部帳號 `ldap-test-k`，只在 Prosody，不在目錄。`tak-xmpp` 以 `XMPP_TLS_PROFILE=cnsa1`、`XMPP_CERT_CHAIN=takca` 執行，另外用 Git 忽略的 `runtime/xmpp-test.override.yaml` 加上測試設定：`mod_groups`（`tak_alpha` 的共用名冊）、`admin_shell`，以及後半段的 XEP-0363 上傳（`mod_http_file_share`，HTTPS `5281`，沿用同一組 CNSA TLS 設定，上限 10 MB，保存 1 天）。聊天室 `tak_alpha@conference.takbox.local` 設為 members-only、可見、持久，三個帳號都是 member。TLS 參數由一個暫時的容器在 `tak-xmpp` 的網路命名空間記錄（`5222` 的 STARTTLS 與 `5281`）。

| 項目 | 結果 |
| --- | --- |
| 一對一（V3） | 手機與平板雙向收發成功。名冊為 `subscription="both"`，伺服器封存（MAM）兩邊都有紀錄 |
| 共用名冊（V6） | `mod_groups` 的成員自動出現在 TAK Chat 與 Gajim。TAK Chat 不顯示群組標題，離線成員要按「Display offline contacts」才看得到；Gajim 在每個聯絡人旁顯示 `tak_alpha` 標籤。群組檔新增成員後要重新載入模組，已登入的用戶端要重新登入才看得到新成員（手機在重新啟動 ATAK 後才出現 `ldap-test-k`；在那之前 `ldap-test-k` 送來的訊息有進手機帳號的封存，但 TAK Chat 沒有顯示） |
| 聊天室（V7） | 隱藏（hidden）的 members-only 聊天室，TAK Chat 1.14 加入不了：「Join」只列出可被發現的聊天室，對既有聊天室按「Create」會出現 `MissingMucCreationAcknowledgeException` 並離開。改為可見但 members-only 之後，可以用 Add Conference → Join 加入。手機、平板與 Gajim 三方互相收發成功，重新啟動 ATAK 後會自動回到聊天室 |
| Jitsi Desktop 2.10.5550 | 不能用。內建的 DNS 函式庫（dnsjava 2.1.7）不讀 Windows 的 hosts 檔，也不用 mDNS，`takbox.local` 解析不到，不會建立 TCP 連線；伺服器欄位改寫 IP 之後，TLS 交握失敗，Prosody 記錄 `no shared cipher`。原因是內建的 Java 8u121 只有 TLS 1.2，加密政策限制對稱金鑰最多 128 位元，用戶端提供的 29 個套件沒有 AES-256，而 `cnsa1` 只接受 `ECDHE-ECDSA-AES256-GCM-SHA384` 與 `TLS_AES_256_GCM_SHA384` |
| Gajim 2.7.20（Windows） | 可以用。伺服器用 `takbox.local`、`5222`、STARTTLS；TLS 1.3、`TLS_AES_256_GCM_SHA384`、`secp384r1`（用戶端先提供 P-256 與 `x25519` 的 key share，伺服器要求改用 P-384）。第一次連線顯示「signing certificate authority is not known」，比對 SHA-256 指紋後由使用者加入信任。一對一與聊天室都能收發 |
| 不支援上傳時 | 按 TAK Chat 的附件會顯示「File transfers are not supported by XMPP server」，只能送 Map grid |
| 上傳（XEP-0363） | 啟用後 TAK Chat 要重新啟動 ATAK 才偵測到（重連沒有重新查詢伺服器功能）。之後附件選單有 ATAK file、Gallery、Camera、Browse files、Map grid。手機與平板上傳圖片都成功，伺服器上的檔案與原檔 SHA-256 相同。ATAK 上傳的 HTTPS 是 TLS 1.2、`ECDHE-ECDSA-AES256-GCM-SHA384`（XMPP 連線本身是 TLS 1.3）。`5281` 拒絕只提供 AES-128 的用戶端 |
| 下載（XEP-0363） | 手機與平板都失敗。TAK Chat 顯示下載確認視窗（含網址與傳送者），之後停在「Downloading...」。日誌依序為「Using TAK Server truststore」、`NetConnectString: Failed to parse net connect string`、「Download Failed - Request Data Error」，沒有連到 `5281`。上傳網址改成 TAK 主機的 IP（另簽一張 SAN 含該 IP 的 P-384 測試憑證，同一個 TAK Issuing CA）之後，手機上傳成功，平板下載的日誌完全相同。其他三個做法見下方說明 |
| Gajim 與上傳 | Gajim 收到 TAK Chat 的檔案訊息只看到一般連結，沒有預覽，也沒有去下載。Gajim 自己上傳時顯示根憑證不受信任：它的 HTTPS 用 Windows 的憑證存放區，不用 XMPP 那邊加入信任的單張憑證 |
| Map grid | 選地圖上的一點後，TAK Chat 把該點的 MGRS 座標以文字放進訊息。收到的一方顯示成可以點的連結，點了以後地圖移到該點，並詢問是否放標記。這不是 CoT，只是文字 |
| 訊息內容 | 封存中的文字、檔案與 Map grid 訊息都只有 `body`、`origin-id`、`urn:xmpp:tak` 的 `uid`（裝置 UID）與 `occupant-id`，沒有 OOB（`jabber:x:oob`），也沒有夾帶 CoT。檔案訊息的 `body` 就是下載網址 |

說明：

- TAK Chat 不經 XMPP 傳 CoT。位置、標記與資料包仍走 TAK Server（`8089`）；聊天裡只有 Map grid 文字與檔案網址。
- 每則 TAK Chat 訊息都帶傳送端裝置的 UID，所以 Prosody 的封存（一對一與聊天室）會保存裝置 UID 與訊息內容。封存期限 `archive_expires_after` 是 1 週。
- 下載失敗另外試了三個做法，結果都相同（平板，每次用一則新的檔案訊息）：
  1. 用資料包把 `takchatUseTakServerCreds_host` 設成完整連線字串（`takbox.local:8089:ssl`）。日誌與錯誤不變。
  2. 取消再重新勾選「Use TAK Server Credentials」。外掛自己把這個值寫回只有主機名稱，所以只有主機名稱是外掛的正常值，不是設定錯誤。
  3. 改用 TAK Chat 自己的帳密與信任庫（Chat Credentials 與 Chat TrustStore，信任庫只含 TAK 根 CA）。登入成功；下載時日誌改為「Using Chat Specific truststore」，接著仍是 `NetConnectString: Failed to parse net connect string` 與「Request Data Error」，也沒有連到 `5281`。
  - 所以失敗和網址主機、連線字串設定、信任庫來源與帳密都無關，發生在 ATAK 的 `HTTPRequestService` 處理下載請求、還沒有連線的時候。原因沒有找到；可能是 TAK Chat 1.14 與這版 ATAK 的相容問題，要換版本或查外掛原始碼才能確認。
- 每次啟動 ATAK 都會出現「TLS certificate expires in 0 days」的提醒，因為測試用的憑證效期只有 1 天，剩不到 1 天就提醒。

## 結論

### 開放註冊之前必須處理的兩件事

1. **名稱與管理員衝突（V13）。** 目錄帳號名稱等於檔案內管理員名稱時，註冊得到管理員憑證。
   - 建議：發註冊連結的工具維護一份保留名稱清單（`UserAuthenticationFile.xml` 內所有帳號、管理員憑證的 CN、`admin` 等），帳號名稱碰到就拒絕；並定期比對目錄的 `uid` 與這份清單。另一個做法是把檔案內的管理員改成不會被目錄用到的名稱。
   - 這些對策沒有測試。
2. **沒有最低金鑰長度。** 伺服器接受任何金鑰，RSA 1024 的憑證在 `8089`、`8443` 都能用。
   - 建議：監看程式讀 certadmin 清單的憑證，解析公鑰，不是 RSA 3072 以上或 ECDSA P-384 就立刻撤銷（撤銷立即生效已量測）。視窗是輪詢間隔。ATAK 5.8 產生 RSA 4096（第 5 節），所以門檻設在 RSA 3072 不會撤銷正常的手機憑證。
   - 監看與撤銷這個對策沒有測試；它依賴的撤銷行為已量測。

### 其他結論

3. 三個通訊埠現在都不符合 CNSA 1.0，但只提供 CNSA 1.0 組合的用戶端都連得上。`8443` 可以設定到符合；`8446` 剩 TLS 1.3 的 AES-128 與 ChaCha20 拿不掉；`8089` 不吃 cipher 設定，只能關 TLS 1.2 並限制群組。CA 與鏈改 SHA-384 可行，但 ECDSA CA 要加 JVM 參數，伺服器金鑰必須是 RSA。
4. CNSA 2.0 在這個版本不可能：TLS 不能用 ML-DSA，`8089` 也沒有 ML-KEM-1024。`8443`、`8446` 可以用 `SecP384r1MLKEM1024` 混合式金鑰交換，現在已經接受。
5. 目錄斷線時既有連線的群組不變，新連線進 `__ANON__`；斷線不會關閉權杖路徑，持有權杖的人仍能註冊。
6. 目錄密碼政策可以強制註冊密碼的時間上限（`pwdMaxAge`、`pwdEndTime`）與驗證次數上限（`pwdGraceAuthNLimit`），而且不依賴外部工具。它們都管不到已換出的 OAuth 權杖。
7. 權杖視窗可以用 `httpSessionTimeoutMinutes` 縮短，但不能關掉；關閉 `8446` 的網頁介面沒有用。
8. 鎖定可以被別人觸發，沒有節流，兩條驗證路徑一起累計；鎖定不影響既有的權杖與憑證。
9. 撤銷只存在 TAK 的資料庫：資料庫還原會讓撤銷失效，還原點之後的憑證撤銷不了。專案要自己保存一份清冊與撤銷紀錄，還原後重新套用，並把撤銷同步寫入 CRL。
10. 成功的註冊不寫日誌，certadmin 資料表是唯一的紀錄，而且其中含有效的權杖。
11. ATAK 5.8 一次註冊驗證 3 次、用 Basic、產生 RSA 4096。憑證到期後既有連線被關閉（這次的量測），ATAK 不會自動重新註冊；註冊收到 `401` 時不清帳密、不移除連線。所以方案 A 刪除註冊密碼是安全的，但每次到期都要重發註冊連結。
12. 文字訊息在 CNSA 1.0 的 Prosody 上可行：TAK Chat 與 Gajim 的一對一、共用名冊與 members-only 聊天室都能用。聊天室必須設為可見，TAK Chat 才加得進去。Jitsi Desktop 2.10 因為只有 AES-128，連不上。
13. 檔案傳輸目前不可行：XEP-0363 上傳可以符合 CNSA，ATAK 也上傳得了，但 TAK Chat 1.14 下載失敗，而且和網址主機、連線字串設定與信任庫來源都無關。TAK Chat 不經 XMPP 傳 CoT。

## 沒有測試

- 手機：撤銷後的畫面（V2）；全新安裝的手機（V3 其餘部分）；伺服器收緊到 CNSA 1.0 之後 ATAK 能不能連線 TAK Server。V17、V1、V14 已在第 5 節實測，收發訊息與到期前的提醒已在第 6 節實測。
- 檔案：其他版本的 TAK Chat 或 ATAK 能不能下載；ATAK file（分享地圖物件）選項；Gajim 下載 TAK Chat 的檔案（要先讓 Windows 信任 TAK CA）。
- 用 `tak://` 連結觸發資料包匯入（第 5 節說明）。
- 上面兩個前提條件的對策（保留名稱檢查、弱金鑰監看）沒有實作與測試。
- 一次性方案的整體組合沒有實機量測，只有各元件的量測。
- 實驗堆疊與主堆疊的差異：實驗堆疊用檔案帳號、測試 CA 與單一節點；`8089` 的 CNSA 設定在實驗堆疊只以 PC 的 OpenSSL 驗證，沒有 ATAK。
- 把主堆疊實際改成 CNSA 設定。為了保留測試設定，所有設定變更只在實驗堆疊進行。
- `pwdStartTime`、`pwdMaxIdle`（OpenLDAP 2.5 的 schema 有，未測）。
- TAK 撤銷單一 OAuth 權杖的方法（沒有找到 API，沒有深入原始碼）。
- 管理介面的 Client Certificates 頁面。

## 測試留下的狀態

- 主堆疊：PC 測試憑證共 36 張已全部撤銷，V13 的那張也已撤銷。`CoreConfig.xml` 為了第 5 節暫時改成 `validityHours="1"`，已從備份改回 `validityDays="1"` 並重啟 TAK。
- 手機（第 5 節之後）：ATAK 的 `takbox.local` 連線屬於 `ldap-test-i`。測完後以 1 天效期重新註冊（再次確認驗證 3 次、RSA 4096），`8089` 以 `tak_alpha` 連線；TAK Chat 以 `ldap-test-i` 登入 Prosody。
- 目錄與 Prosody：新增 `ldap-test-i`（`tak_alpha`），目錄密碼已刪除；Prosody 內部帳號保留，密碼檔在 `runtime/secrets/`。目錄斷線測試中停過 `tak-ldap` 約 107 秒，之後重新啟動並恢復健康。
- 目錄：測試帳號 `ldap-test-c` 到 `-h`、群組 `tak_charlie` 與 `tak_delta`、政策 `enroll-ppolicy` 與 `enroll-grace-ppolicy`、V13 的 `uid=admin` 都已刪除，`runtime/secrets/` 內對應的密碼檔也已刪除。`ldap-test-a`（目錄密碼已刪除）與 `ldap-test-b` 維持原狀。
- 實驗堆疊與 XMPP 實驗容器已移除，連同 volume 與網路。
- 保留的測試設定不變：`8446` 開啟、`tak-xmpp` 以 `XMPP_AUTH=internal`、`XMPP_CERT_CHAIN=takca` 執行。

依據：[註冊憑證的生命週期](2026-12-06-enrollment-ldap-lifecycle.md)、[XMPP 與 TLS 設定檔](2026-12-06-xmpp-prosody-tls.md)、[生命週期設計草案](../plans/enrollment-ldap-xmpp-lifecycle.md)。
