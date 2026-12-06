# 憑證鏈總覽

本頁以一張圖列出本機部署的所有憑證鏈：TAK 私有 PKI 的 Root CA、中繼（簽發）CA 與它簽發的終端憑證，以及 XMPP（Prosody）目前自己的憑證鏈。金鑰、簽章演算法與有效期間是從 `runtime/pki/` 的公開憑證讀出的值（2026-12-06 讀取），不含私鑰。標示「測試中、尚未定案」的項目只用於實驗，不是現行部署的一部分。撤銷與 CRL 見[憑證與撤銷](../security/certificates.md)，檔案位置見[目錄、runtime 與 secrets](runtime-layout.md)，XMPP 的 TLS 設定檔見 [XMPP 服務（TAK Chat）](../xmpp/tak-chat.md)。

## 憑證鏈圖

實線是現行部署；虛線的節點與箭頭是測試中、尚未定案的項目。

```mermaid
flowchart TB
    subgraph T1["第 1 層：Root"]
        ROOT["TAK Local Root CA<br/>RSA 4096"]
    end

    subgraph T2["第 2 層：中繼 CA"]
        ICA["TAK Local Issuing CA<br/>RSA 4096"]
    end

    subgraph T3["第 3 層：終端憑證"]
        TAKS["TAK Server<br/>RSA 4096"]
        MUM["Mumble<br/>RSA 4096"]
        MTX["MediaMTX<br/>RSA 4096"]
        LDAP["OpenLDAP（tak-ldap）<br/>RSA 4096"]
        ADM["管理員用戶端憑證<br/>RSA 4096"]
        ATAK["ATAK 用戶端憑證<br/>RSA 4096"]
        ENR["8446 註冊簽發的用戶端憑證<br/>測試中、尚未定案"]
        XTAK["XMPP 伺服器憑證（takca）<br/>ECDSA P-384<br/>測試中、尚未定案"]
    end

    subgraph XMPP["XMPP（Prosody）獨立憑證鏈"]
        XR1["XMPP Root CA（ecdsa）<br/>ECDSA P-384"]
        XS1["XMPP 伺服器憑證<br/>ECDSA P-384"]
        XR2["XMPP Root CA（mldsa）<br/>ML-DSA-87"]
        XS2["XMPP 伺服器憑證<br/>ML-DSA-87"]
    end

    ROOT --> ICA
    ICA --> TAKS
    ICA --> MUM
    ICA --> MTX
    ICA --> LDAP
    ICA --> ADM
    ICA --> ATAK
    ICA -.-> ENR
    ICA -.-> XTAK
    XR1 --> XS1
    XR2 -.->|"選用：cnsa2"| XS2

    classDef test stroke-dasharray: 5 5
    class ENR,XTAK test
```

說明：

- Root CA 只簽中繼 CA（`pathlen:1`），中繼 CA 只簽終端憑證（`pathlen:0`），不再往下簽 CA。
- XMPP 的兩條憑證鏈沒有中繼 CA：根 CA 直接簽伺服器憑證，和 TAK 的 CA 互不相干。ML-DSA-87 憑證鏈只在執行 `provision_xmpp.py prepare --mldsa` 時產生，供 `cnsa2` 設定檔使用，所以圖中以虛線箭頭表示選用。
- 測試中、尚未定案：以 `XMPP_CERT_CHAIN=takca` 讓 Prosody 改用 TAK 中繼 CA 簽發的 P-384 伺服器憑證，目的是讓 ATAK 的 TAK Chat 以 TAK 的信任憑證鏈資料庫（truststore）信任 XMPP 伺服器，不必另外匯入 `xmpp-truststore-ecdsa.p12`。
- 測試中、尚未定案：裝置向 TAK Server 的 `8446` 做憑證註冊（certificate enrollment）時，取得的用戶端憑證同樣由 TAK 中繼 CA 簽發。現行的 `bootstrap_local.py` 會移除 `8446` connector。

## 憑證一覽

| 憑證 | 層級 | 簽發者 | 金鑰 | 簽章 | 有效期間 | 用途 |
| --- | --- | --- | --- | --- | --- | --- |
| TAK Local Root CA | 第 1 層（自簽） | 自己 | RSA 4096 | SHA-256 配 RSA | 3650 天（約 10 年） | TAK 私有 PKI 的信任錨；放在 TAK truststore、ATAK `caCert.p12` 與各憑證鏈檔 |
| TAK Local Issuing CA | 第 2 層 | TAK Local Root CA | RSA 4096 | SHA-256 配 RSA | 1825 天（5 年） | 簽發所有 TAK 終端憑證與 CRL |
| TAK Server（`takbox.local`） | 第 3 層 | TAK Local Issuing CA | RSA 4096 | SHA-256 配 RSA | 730 天（2 年） | `8089`、`8443` 的伺服器憑證；EKU 為 `serverAuth` 與 `clientAuth` |
| Mumble（`takbox.local`） | 第 3 層 | TAK Local Issuing CA | RSA 4096 | SHA-256 配 RSA | 730 天（2 年） | Mumble 伺服器 TLS；`mumble-fullchain.pem` 為葉憑證加中繼 CA |
| MediaMTX（`takbox.local`） | 第 3 層 | TAK Local Issuing CA | RSA 4096 | SHA-256 配 RSA | 730 天（2 年） | RTSPS 伺服器 TLS；`mediamtx-fullchain.pem` 為葉憑證加中繼 CA |
| OpenLDAP（`tak-ldap`） | 第 3 層 | TAK Local Issuing CA | RSA 4096 | SHA-256 配 RSA | 730 天（2 年） | `ldaps://tak-ldap:636`，供 TAK Server 與 Prosody 查詢目錄（選用 `ldap` profile） |
| 管理員用戶端憑證 | 第 3 層 | TAK Local Issuing CA | RSA 4096 | SHA-256 配 RSA | 730 天（2 年） | `admin.p12`；管理 API、health check 與 `certmod -A` 授權；EKU 為 `clientAuth` |
| ATAK 用戶端憑證 | 第 3 層 | TAK Local Issuing CA | RSA 4096 | SHA-256 配 RSA | 730 天（2 年） | 裝置的 `clientCert.p12`，連 TAK Server `8089`；EKU 為 `clientAuth` |
| XMPP Root CA（ecdsa） | XMPP 根（自簽） | 自己 | ECDSA P-384 | ECDSA 配 SHA-384 | 3650 天（約 10 年） | TAK Chat 匯入的 `xmpp-truststore-ecdsa.p12` |
| XMPP 伺服器憑證（ecdsa） | XMPP 終端 | XMPP Root CA（ecdsa） | ECDSA P-384 | ECDSA 配 SHA-384 | 730 天（2 年） | Prosody `5222`，`cnsa1` 與 `pq-hybrid` 設定檔；SAN 為 `takbox.local`、`conference.takbox.local` |
| XMPP Root CA（mldsa，選用） | XMPP 根（自簽） | 自己 | ML-DSA-87 | ML-DSA-87 | 3650 天（約 10 年） | `cnsa2` 設定檔的信任錨；只能以 PC 的 OpenSSL 3.5 以上驗證 |
| XMPP 伺服器憑證（mldsa，選用） | XMPP 終端 | XMPP Root CA（mldsa） | ML-DSA-87 | ML-DSA-87 | 730 天（2 年） | Prosody `5222`，`cnsa2` 設定檔；SAN 同上 |
| XMPP 伺服器憑證（takca）**測試中、尚未定案** | 第 3 層 | TAK Local Issuing CA | ECDSA P-384 | SHA-256 配 RSA | 7 天（測試用） | 以 `XMPP_CERT_CHAIN=takca` 取代原本的憑證鏈，讓 TAK Chat 以 TAK truststore 信任 Prosody |
| `8446` 註冊簽發的用戶端憑證 **測試中、尚未定案** | 第 3 層 | TAK Local Issuing CA | 未測定 | 未測定 | 依 TAK Server 簽發設定，未測定 | TAK Server 憑證註冊流程發給裝置的用戶端憑證 |

注意：

- takca 憑證的金鑰是 P-384，但簽章來自 RSA 4096 的中繼 CA，演算法是 SHA-256 配 RSA，不符合 CNSA 1.0 對憑證簽章的要求（ECDSA P-384 配 SHA-384）。這是它尚未定案的原因之一。
- `runtime/pki/ldap/root-ca.pem` 雖然名為根 CA，內容是中繼 CA 加 Root CA 的憑證鏈。
- `runtime/pki/xmpp/server/ecdsa-fullchain.pem` 與 `mldsa-fullchain.pem` 只含伺服器憑證，不含根 CA；`takca-fullchain.pem` 則含伺服器憑證與中繼 CA。

## 檢查方法

以 OpenSSL 讀取公開憑證，不需要私鑰：

```powershell
openssl x509 -noout -subject -issuer -dates -text -in runtime/pki/public/takserver.crt.pem
```

不要讀取或輸出 `runtime/pki/private/`、`*-key.pem`、`*.key` 與 `runtime/secrets/` 的內容。
