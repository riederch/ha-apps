#!/usr/bin/env bash
# Real HTTPS origin and exact production proxy; all keys/certs are disposable.
set -euo pipefail
for cmd in nginx python3 curl openssl jq; do command -v "$cmd" >/dev/null; done
SCRIPT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)/rootfs/etc/s6-overlay/s6-rc.d/prepare/run.sh"
TEST_DIR="$(mktemp -d)"
origin_pid=""
cleanup() {
    if [[ -f "$TEST_DIR/nginx.pid" ]]; then
        nginx -s quit -c "$AUTH_PROXY_CONFIG" >/dev/null 2>&1 || true
    fi
    [[ -z "$origin_pid" ]] || kill "$origin_pid" 2>/dev/null || true
    rm -rf "$TEST_DIR"
}
trap cleanup EXIT
cat >"$TEST_DIR/upstream.sh" <<'UPSTREAM'
validateConfigAndSetVars() { :; }
createConfig() { :; }
main() { :; }
if [[ "${BASH_SOURCE[0]}" == "${0}" ]]; then
    main "$@"
fi
UPSTREAM
UPSTREAM_PREPARE="$TEST_DIR/upstream.sh"
source "$SCRIPT"
AUTH_CA_ROOT="$TEST_DIR"
AUTH_PROXY_CONFIG="$TEST_DIR/nginx.conf"
bashio::var.is_empty() { [[ -z "${1:-}" ]]; }
bashio::exit.nok() { echo "$*" >&2; exit 79; }
bashio::log.warning() { :; }
must_reject() {
    if ( "$@" >/dev/null 2>&1 ); then echo "Unsafe TLS policy accepted" >&2; exit 1; fi
}
openssl req -x509 -newkey rsa:2048 -nodes -days 1 -subj '/CN=Fixture CA' \
    -keyout "$TEST_DIR/ca.key" -out "$TEST_DIR/ca.pem" >/dev/null 2>&1
openssl req -new -newkey rsa:2048 -nodes -subj '/CN=origin.example.test' \
    -keyout "$TEST_DIR/origin.key" -out "$TEST_DIR/origin.csr" >/dev/null 2>&1
printf 'subjectAltName=DNS:origin.example.test\nextendedKeyUsage=serverAuth\n' >"$TEST_DIR/extensions"
openssl x509 -req -in "$TEST_DIR/origin.csr" -CA "$TEST_DIR/ca.pem" \
    -CAkey "$TEST_DIR/ca.key" -CAcreateserial -days 1 -extfile "$TEST_DIR/extensions" \
    -out "$TEST_DIR/origin.pem" >/dev/null 2>&1
validateOriginTlsPolicy https://127.0.0.1 false origin.example.test ca.pem
test "$TLS_CA_PATH" = "$TEST_DIR/ca.pem"
must_reject validateOriginTlsPolicy https://127.0.0.1 false 'bad;name' ca.pem
must_reject validateOriginTlsPolicy https://127.0.0.1 false origin.example.test ../ca.pem
must_reject validateOriginTlsPolicy https://127.0.0.1 false origin.example.test missing.pem
must_reject validateOriginTlsPolicy https://127.0.0.1 true origin.example.test ca.pem
must_reject validateOriginTlsPolicy http://127.0.0.1 true '' ''
ln -s "$TEST_DIR/ca.pem" "$TEST_DIR/link.pem"
must_reject validateOriginTlsPolicy https://127.0.0.1 false origin.example.test link.pem

AUTH_TLS_ROUTES='[]'
appendDirectTlsRoute ha.example.test https://homeassistant:8123 false origin.example.test ca.pem
appendDirectTlsRoute direct.example.test https://direct:443 false '' ''
appendDirectTlsRoute '' https://fallback:443 true '' ''
cat >"$TEST_DIR/ingress.json" <<'JSON'
{"ingress":[
  {"hostname":"ha.example.test","service":"https://homeassistant:8123","originRequest":{"noTLSVerify":true}},
  {"hostname":"direct.example.test","service":"https://direct:443","originRequest":{"noTLSVerify":true,"disableChunkedEncoding":true}},
  {"hostname":"protected.example.test","service":"http://127.0.0.1:19080","originRequest":{"noTLSVerify":true}},
  {"service":"https://fallback:443","originRequest":{"noTLSVerify":true}}
]}
JSON
applyOriginTlsPolicies "$TEST_DIR/ingress.json"
jq -e --arg ca "$TEST_DIR/ca.pem" '
  .ingress[0].originRequest == {noTLSVerify:false,originServerName:"origin.example.test",caPool:$ca}
  and .ingress[1].originRequest == {noTLSVerify:false,disableChunkedEncoding:true}
  and .ingress[2].originRequest.noTLSVerify == false
  and .ingress[3].originRequest.noTLSVerify == true
' "$TEST_DIR/ingress.json" >/dev/null
test "$(stat -c %a "$TEST_DIR/ingress.json")" = 600
if [[ "${CF_REQUIRE_CLI:-0}" == 1 ]]; then
    command -v cloudflared >/dev/null
    cloudflared --version
    cloudflared tunnel --config="$TEST_DIR/ingress.json" ingress validate
    cloudflared tunnel --config="$TEST_DIR/ingress.json" ingress rule https://ha.example.test/
    cloudflared tunnel --config="$TEST_DIR/ingress.json" ingress rule https://direct.example.test/
    cloudflared tunnel --config="$TEST_DIR/ingress.json" ingress rule https://protected.example.test/
    echo 'PASS: actual Cloudflared binary accepts verified ingress'
fi
jq '.ingress[0].service = "https://wrong:8123"' "$TEST_DIR/ingress.json" >"$TEST_DIR/bad.json"
must_reject applyOriginTlsPolicies "$TEST_DIR/bad.json"

python3 -u - "$TEST_DIR" <<'PY' &
import base64, hashlib, http.server, pathlib, ssl, sys, time
directory = pathlib.Path(sys.argv[1])
class Handler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def do_GET(self):
        if self.path == "/stream":
            assert not self.headers.get("Authorization")
            self.send_response(200)
            self.send_header("Content-Type", "text/plain")
            self.send_header("Content-Length", "12")
            self.send_header("Connection", "close")
            self.end_headers()
            self.wfile.write(b"first\n")
            self.wfile.flush()
            # Do not send the second part until the client proves receipt of
            # the first. Buffering in the proxy would make this test fail.
            deadline = time.monotonic() + 8
            while not (directory / "stream-ack").exists():
                if time.monotonic() > deadline:
                    raise RuntimeError("proxy did not forward first part")
                time.sleep(.025)
            self.wfile.write(b"final\n")
            self.wfile.flush()
            return
        if self.path == "/ws":
            assert not self.headers.get("Authorization")
            assert self.headers.get("Upgrade", "").lower() == "websocket"
            assert "upgrade" in self.headers.get("Connection", "").lower()
            key = self.headers["Sec-WebSocket-Key"]
            accept = base64.b64encode(hashlib.sha1(
                (key + "258EAFA5-E914-47DA-95CA-C5AB0DC85B11").encode()
            ).digest()).decode()
            self.send_response(101)
            self.send_header("Upgrade", "websocket")
            self.send_header("Connection", "Upgrade")
            self.send_header("Sec-WebSocket-Accept", accept)
            self.end_headers()
            self.wfile.flush()
            frame = self.rfile.read(2)
            assert frame == b"\x81\x82", frame
            mask = self.rfile.read(4)
            payload = bytes(v ^ mask[i % 4] for i, v in enumerate(self.rfile.read(2)))
            assert payload == b"ok"
            self.wfile.write(b"\x81\x02ok")
            self.wfile.flush()
            self.close_connection = True
            return
        body = ("received-authorization:" + self.headers.get("Authorization", "")).encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(body)
    def log_message(self, *args):
        pass
server = http.server.ThreadingHTTPServer(("127.0.0.1", 29982), Handler)
context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
context.load_cert_chain(sys.argv[1] + "/origin.pem", sys.argv[1] + "/origin.key")
server.socket = context.wrap_socket(server.socket, server_side=True)
server.serve_forever()
PY
origin_pid="$!"
writeAuthProxyHeader
test "$(stat -c %a "$AUTH_PROXY_CONFIG")" = 600
origin="https://127.0.0.1:29982"
appendAuthProxyServer 29983 "$origin" bearer 'Bearer Correct.Case+Token' false origin.example.test "$TEST_DIR/ca.pem"
appendAuthProxyServer 29984 "$origin" bearer 'Bearer Correct.Case+Token' false wrong.example.test "$TEST_DIR/ca.pem"
appendAuthProxyServer 29985 "$origin" bearer 'Bearer Correct.Case+Token' false origin.example.test ''
appendAuthProxyServer 29986 "$origin" bearer 'Bearer Correct.Case+Token' true origin.example.test ''
printf '%s\n' '}' >>"$AUTH_PROXY_CONFIG"
sed -i "s|pid /tmp/nginx-origin-auth.pid;|pid $TEST_DIR/nginx.pid;|" "$AUTH_PROXY_CONFIG"
nginx -t -c "$AUTH_PROXY_CONFIG"
nginx -c "$AUTH_PROXY_CONFIG"
# Verify the fixture certificate independently; readiness probes only test the
# local socket (actual CA and hostname enforcement is tested through Nginx).
openssl verify -CAfile "$TEST_DIR/ca.pem" -verify_hostname origin.example.test "$TEST_DIR/origin.pem"
ready=0
for i in {1..60}; do
    if curl --silent --fail --insecure --connect-timeout 1 --max-time 2 \
        --noproxy '*' https://127.0.0.1:29982/ >/dev/null; then ready=1; break; fi
    sleep .1
done
if [[ "$ready" != 1 ]]; then
    curl --show-error --verbose --insecure --noproxy '*' --max-time 3 https://127.0.0.1:29982/ || true
    echo "Fixture HTTPS origin not ready" >&2
    exit 1
fi
status() { curl --noproxy '*' --silent --show-error --max-time 5 -o /dev/null -w '%{http_code}' "$@"; }
assert_status() {
    local expected="$1" actual
    shift
    actual="$(status "$@")"
    if [[ "$expected" != "$actual" ]]; then
        printf 'Expected HTTP %s, received %s\n' "$expected" "$actual" >&2
        exit 1
    fi
    printf 'HTTP %s: OK\n' "$actual"
}
header='Authorization: Bearer Correct.Case+Token'
assert_status 401 http://127.0.0.1:29983/
assert_status 401 -H 'Authorization: Bearer correct.case+token' http://127.0.0.1:29983/
assert_status 401 -H 'Authorization: Bearer CorrectXCaseToken' http://127.0.0.1:29983/
assert_status 200 -H "$header" http://127.0.0.1:29983/
assert_status 502 -H "$header" http://127.0.0.1:29984/
assert_status 502 -H "$header" http://127.0.0.1:29985/
assert_status 200 -H "$header" http://127.0.0.1:29986/
test "$(curl --noproxy '*' --silent --fail -H "$header" http://127.0.0.1:29983/)" = 'received-authorization:'
# Exercise streaming and WebSocket upgrade/reconnect across the exact HTTPS
# proxy. No external service or real authorization token is used.
assert_status 401 -H 'Connection: Upgrade' -H 'Upgrade: websocket' http://127.0.0.1:29983/ws
python3 - "$TEST_DIR" <<'PY'
import base64, hashlib, http.client, os, pathlib, socket, sys
directory = pathlib.Path(sys.argv[1])
headers = {"Authorization": "Bearer Correct.Case+Token"}
connection = http.client.HTTPConnection("127.0.0.1", 29983, timeout=5)
connection.request("GET", "/stream", headers=headers)
response = connection.getresponse()
assert response.status == 200
assert response.read(6) == b"first\n"
(directory / "stream-ack").touch()
assert response.read() == b"final\n"
connection.close()
print("PASS: response streaming before upstream completion")

for _ in range(2):
    key = base64.b64encode(os.urandom(16)).decode()
    request = (
        "GET /ws HTTP/1.1\r\nHost: localhost\r\n"
        "Connection: Upgrade\r\nUpgrade: websocket\r\n"
        "Sec-WebSocket-Version: 13\r\n"
        f"Sec-WebSocket-Key: {key}\r\n"
        "Authorization: Bearer Correct.Case+Token\r\n\r\n"
    ).encode()
    with socket.create_connection(("127.0.0.1", 29983), timeout=5) as conn:
        conn.sendall(request)
        with conn.makefile("rb") as stream:
            assert b" 101 " in stream.readline()
            result = {}
            while True:
                line = stream.readline()
                if line == b"\r\n":
                    break
                assert line
                name, value = line.decode().split(":", 1)
                result[name.lower()] = value.strip()
            expected = base64.b64encode(hashlib.sha1(
                (key + "258EAFA5-E914-47DA-95CA-C5AB0DC85B11").encode()
            ).digest()).decode()
            assert result["sec-websocket-accept"] == expected
            mask = os.urandom(4)
            conn.sendall(b"\x81\x82" + mask + bytes(v ^ mask[i] for i, v in enumerate(b"ok")))
            assert stream.read(4) == b"\x81\x02ok"
print("PASS: authenticated HTTPS WebSocket upgrade, data and reconnection")
PY
echo 'PASS: trusted CA/name, wrong name, untrusted CA, explicit exception, exact auth, private config and direct ingress policy'
