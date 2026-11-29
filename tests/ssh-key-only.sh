#!/bin/bash

# Test overlay/usr/lib/ubuntu-rockchip/ssh-key-only on fake root filesystems:
# password logins must only be turned off when a valid key is installed.
#
# Usage: tests/ssh-key-only.sh (needs ssh-keygen)

set -eu

cd "$(dirname -- "$(readlink -f -- "$0")")/.."
script="$(readlink -f overlay/usr/lib/ubuntu-rockchip/ssh-key-only)"
work="$(mktemp -d)"
trap 'rm -rf "${work}"' EXIT

ssh-keygen -q -t ed25519 -N '' -C test -f "${work}/key"
failed=0

# check NAME AUTHORIZED_KEYS_CONTENT EXPECTED (off: password logins turned off)
check() {
    local name="$1" content="$2" expected="$3" root="${work}/$1" result
    mkdir -p "${root}/home/ubuntu/.ssh"
    if [ -n "${content}" ]; then
        printf '%s\n' "${content}" > "${root}/home/ubuntu/.ssh/authorized_keys"
    fi
    UBUNTU_ROCKCHIP_ROOT="${root}" "${script}" > /dev/null

    if grep -qx 'PasswordAuthentication no' "${root}/etc/ssh/sshd_config.d/05-ubuntu-rockchip-key-only.conf" 2> /dev/null; then
        result=off
    else
        result=on
    fi
    if [ ! -e "${root}/var/lib/ubuntu-rockchip/ssh-key-only.done" ]; then
        echo "FAIL ${name}: the stamp was not written"
        failed=1
    elif [ "${result}" != "${expected}" ]; then
        echo "FAIL ${name}: password logins ${result}, expected ${expected}"
        failed=1
    else
        echo "ok   ${name}: password logins ${result}"
    fi
}

key="$(cat "${work}/key.pub")"
check no-key "" on
check empty-file " " on
check comments-only "# put your key here" on
check invalid-key "ssh-ed25519 not-a-key me@example" on
check valid-key "${key}" off
check valid-after-garbage "$(printf 'garbage\n%s' "${key}")" off
check valid-with-options "from=\"192.168.0.0/16\" ${key}" off

exit "${failed}"
