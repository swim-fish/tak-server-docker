-- Prosody configuration of the optional XMPP service for the ATAK TAK Chat plugin.
-- The file holds no secrets. The domain and the TLS profile come from the environment.

local domain = Lua.os.getenv("XMPP_DOMAIN") or "takbox.local"
local profile = Lua.os.getenv("XMPP_TLS_PROFILE") or "cnsa1"

-- TLS profiles. Each one allows AES-256-GCM with SHA-384 only.
--   cnsa1     CNSA 1.0 (RFC 9151): TLS 1.2 and 1.3, ECDHE P-384, ECDSA P-384 certificate.
--   pq-hybrid cnsa1 with the hybrid ML-KEM groups first. A client without them uses P-384.
--   cnsa2     CNSA 2.0 target: TLS 1.3, ML-KEM-1024 only, ML-DSA-87 certificate.
local tls_profiles = {
	cnsa1 = {
		chain = "ecdsa", protocol = "tlsv1_2+",
		curveslist = { "secp384r1" },
	},
	["pq-hybrid"] = {
		chain = "ecdsa", protocol = "tlsv1_2+",
		curveslist = { "SecP384r1MLKEM1024", "X25519MLKEM768", "secp384r1" },
	},
	cnsa2 = {
		chain = "mldsa", protocol = "tlsv1_3",
		curveslist = { "MLKEM1024" },
	},
}
local tls = tls_profiles[profile]
if not tls then
	Lua.error("XMPP_TLS_PROFILE must be cnsa1, pq-hybrid, or cnsa2")
end

-- XMPP_CERT_CHAIN replaces the certificate chain of the profile. "takca" is a P-384 server
-- key with a certificate of the TAK CA, so that ATAK trusts it with the TAK truststore.
local chain = Lua.os.getenv("XMPP_CERT_CHAIN")
if chain == nil or chain == "" then
	chain = tls.chain
end

pidfile = "/var/run/prosody/prosody.pid"
data_path = "/var/lib/prosody"
log = { { levels = { min = "info" }, to = "console" } }

admins = {}
allow_registration = false
storage = "internal"

-- Accounts. "internal" keeps them in Prosody. "ldap" checks the password with a bind
-- to the TAK directory, so that a user has one account for TAK Server and XMPP.
local auth = Lua.os.getenv("XMPP_AUTH") or "internal"
if auth == "internal" then
	authentication = "internal_hashed"
elseif auth == "ldap" then
	authentication = "ldap"
	ldap_mode = "bind"
	ldap_server = "ldaps://tak-ldap:636"
	ldap_base = "ou=People,dc=tak,dc=local"
	ldap_scope = "onelevel"
	ldap_filter = "(&(objectClass=inetOrgPerson)(uid=$user))"
	ldap_rootdn = "cn=takbind,dc=tak,dc=local"
	ldap_password = Lua.os.getenv("XMPP_LDAP_BIND_PASSWORD") or ""
else
	Lua.error("XMPP_AUTH must be internal or ldap")
end

modules_enabled = {
	"roster", "saslauth", "tls", "disco",
	"private", "vcard4", "vcard_legacy", "pep",
	"carbons", "mam", "smacks", "ping", "time", "version",
	-- Administration through "prosodyctl shell" inside the container. It opens no network port.
	"admin_shell",
}
modules_disabled = { "s2s" }

c2s_require_encryption = true
c2s_ports = { 5222 }
c2s_direct_tls_ports = {}
http_ports = {}
https_ports = {}
legacy_ssl_ports = {}

archive_expires_after = "1w"

ssl = {
	key = "/certs/" .. chain .. "-key.pem",
	certificate = "/certs/" .. chain .. "-fullchain.pem",
	protocol = tls.protocol,
	ciphers = "ECDHE-ECDSA-AES256-GCM-SHA384",
	ciphersuites = "TLS_AES_256_GCM_SHA384",
	curveslist = tls.curveslist,
	options = { cipher_server_preference = true, no_compression = true, no_ticket = true },
}

-- XMPP_CLIENT_CERT=request asks a client for a certificate of the CAs in /certs/client-ca.pem.
-- The certificate is not required, and the login does not use it. It is for tests of
-- certificate logins. "capath = false" keeps the CAs of the image out of the trust.
local client_cert = Lua.os.getenv("XMPP_CLIENT_CERT") or ""
if client_cert == "request" then
	c2s_ssl = { cafile = "/certs/client-ca.pem", capath = false, verify = { "peer", "client_once" } }
elseif client_cert ~= "" then
	Lua.error("XMPP_CLIENT_CERT must be empty or request")
end

VirtualHost(domain)

Component("conference." .. domain) "muc"
	modules_enabled = { "muc_mam" }
	restrict_room_creation = "local"
