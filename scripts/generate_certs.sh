#!/usr/bin/env bash
set -euo pipefail

if [[ $# -gt 1 || ( $# -eq 1 && $1 != --force ) ]]; then
    echo 'Usage: bash scripts/generate_certs.sh [--force]' >&2
    exit 2
fi
if [[ ! -f scripts/openssl.cnf ]]; then
    echo 'Run this script from the repository root.' >&2
    exit 2
fi
if [[ -e certs || -L certs ]]; then
    if [[ ${1:-} != --force ]]; then
        echo 'Refusing: certs/ already exists. --force regenerates keys and invalidates captures.' >&2
        exit 1
    fi
    echo 'Regenerating certificates: rerun certificate tests and captures.'
fi

umask 077
mkdir -p certs ca-work/newcerts
: > ca-work/index.txt
echo 'unique_subject = no' > ca-work/index.txt.attr
echo 1000 > ca-work/serial

openssl genpkey -algorithm RSA -pkeyopt rsa_keygen_bits:2048 -out certs/ca.key
openssl req -new -x509 -config scripts/openssl.cnf -section ca_req \
    -key certs/ca.key -sha256 -days 3650 -out certs/ca.crt
openssl genpkey -algorithm RSA -pkeyopt rsa_keygen_bits:2048 -out certs/server.key
openssl req -new -config scripts/openssl.cnf -key certs/server.key -out certs/server.csr
openssl ca -batch -notext -config scripts/openssl.cnf -extensions server_extensions \
    -in certs/server.csr -out certs/server.crt
openssl ca -batch -notext -config scripts/openssl.cnf -extensions server_extensions \
    -startdate 20200101000000Z -enddate 20200102000000Z \
    -in certs/server.csr -out certs/expired.crt
openssl req -new -config scripts/openssl.cnf -section mismatch_req \
    -key certs/server.key -out ca-work/mismatched.csr
openssl ca -batch -notext -config scripts/openssl.cnf -extensions mismatch_extensions \
    -in ca-work/mismatched.csr -out certs/mismatched.crt

for cert in server expired mismatched; do
    openssl x509 -in "certs/$cert.crt" -noout -subject -issuer -dates \
        -ext basicConstraints,keyUsage,extendedKeyUsage,subjectAltName
    cmp <(openssl pkey -in certs/server.key -pubout) \
        <(openssl x509 -in "certs/$cert.crt" -noout -pubkey)
    echo "$cert.crt: public key matches server.key"
done

expect_verify_error() {
    local cert=$1 code=$2 result
    if result=$(openssl verify -CAfile certs/ca.crt -purpose sslserver \
        -verify_hostname localhost "certs/$cert.crt" 2>&1); then
        echo "Unexpected verification success: $cert.crt" >&2
        exit 1
    fi
    printf '%s\n' "$result"
    if [[ $result != *"error $code at 0 depth"* ]]; then
        echo "Unexpected verification error: $cert.crt" >&2
        exit 1
    fi
}

openssl verify -CAfile certs/ca.crt -purpose sslserver -verify_hostname localhost certs/server.crt
expect_verify_error expired 10
expect_verify_error mismatched 62
openssl verify -CAfile certs/ca.crt -purpose sslserver -verify_hostname localhost \
    -no_check_time certs/expired.crt
openssl verify -CAfile certs/ca.crt -purpose sslserver -verify_hostname wrong.local certs/mismatched.crt
echo 'Certificate checks passed (expected expiry and hostname failures confirmed).'
