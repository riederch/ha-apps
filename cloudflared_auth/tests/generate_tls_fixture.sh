#!/usr/bin/env bash
# Generate a one-use, synthetic local CA and server certificate.
set -euo pipefail
cert_dir="$1"
test -d "$cert_dir"
umask 077
openssl req -x509 -newkey rsa:2048 -nodes -days 1 -subj '/CN=Fixture CA' \
    -keyout "$cert_dir/ca.key" -out "$cert_dir/ca.pem" >/dev/null 2>&1
openssl req -new -newkey rsa:2048 -nodes -subj '/CN=origin.example.test' \
    -keyout "$cert_dir/origin.key" -out "$cert_dir/origin.csr" >/dev/null 2>&1
printf 'subjectAltName=DNS:origin.example.test\nextendedKeyUsage=serverAuth\n' >"$cert_dir/extensions"
openssl x509 -req -in "$cert_dir/origin.csr" -CA "$cert_dir/ca.pem" \
    -CAkey "$cert_dir/ca.key" -CAcreateserial -days 1 -extfile "$cert_dir/extensions" \
    -out "$cert_dir/origin.pem" >/dev/null 2>&1
openssl verify -CAfile "$cert_dir/ca.pem" -verify_hostname origin.example.test "$cert_dir/origin.pem"
