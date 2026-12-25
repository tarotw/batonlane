#!/bin/sh
# start.sh FOLDER URL: load the made-up people into FOLDER and serve them at URL.
# DEMO_LDAP_TLS may name a folder with cert.pem and key.pem, for ldaps:// and STARTTLS.
set -e
here=$(dirname "$0"); dir=$1; url=$2
rm -rf "$dir/data"; mkdir -p "$dir/data"
{
  [ -z "$DEMO_LDAP_TLS" ] || printf 'TLSCertificateFile %s/cert.pem\nTLSCertificateKeyFile %s/key.pem\n' "$DEMO_LDAP_TLS" "$DEMO_LDAP_TLS"
  sed "s|@DIR@|$dir|g" "$here/slapd.conf"
} > "$dir/slapd.conf"
/usr/sbin/slapadd -f "$dir/slapd.conf" -l "$here/people.ldif"
exec /usr/sbin/slapd -f "$dir/slapd.conf" -h "$url" -d 0
