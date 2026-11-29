#!/usr/bin/env python3

"""Check the first boot security settings of the server images.

- overlay/boot/firmware/user-data, the cloud-init seed of the CIDATA
  partition, expires the default password and keeps SSH password logins on
  for boards without a key (they are turned off on the first boot when a key
  is given).
- The board configuration installs and enables the service that turns off
  password logins when a key is given.
- The file is valid for cloud-init, when cloud-init is installed.

Usage: .github/scripts/check-user-data.py
"""

import os
import shutil
import subprocess
import sys

import yaml

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
USER_DATA = os.path.join(ROOT, "overlay/boot/firmware/user-data")
BOARD = os.path.join(ROOT, "config/boards/rock-5b-plus.sh")
SERVICE = os.path.join(ROOT, "overlay/usr/lib/systemd/system/ubuntu-rockchip-ssh-key-only.service")
SCRIPT = os.path.join(ROOT, "overlay/usr/lib/ubuntu-rockchip/ssh-key-only")

errors = []


def check(condition, message):
    if not condition:
        errors.append(message)


with open(USER_DATA, encoding="utf-8") as f:
    text = f.read()
check(text.startswith("#cloud-config\n"), "user-data must start with #cloud-config")
data = yaml.safe_load(text)

users = [u for u in data.get("users", []) if isinstance(u, dict)]
check(any(u.get("name") == "ubuntu" for u in users), "user-data must create the ubuntu user")
check(data.get("chpasswd", {}).get("expire") is True, "user-data must expire the default password (chpasswd.expire: true)")
check(data.get("ssh_pwauth") is True, "user-data must keep SSH password logins for boards without a key (ssh_pwauth: true)")
check(not any(u.get("ssh_authorized_keys") for u in users) and not data.get("ssh_authorized_keys"),
      "user-data must not ship an SSH key")

with open(BOARD, encoding="utf-8") as f:
    board = f.read()
check("systemctl enable ubuntu-rockchip-ssh-key-only" in board, "the board configuration must enable ubuntu-rockchip-ssh-key-only")
check(os.access(SCRIPT, os.X_OK), "overlay/usr/lib/ubuntu-rockchip/ssh-key-only must be executable")
with open(SERVICE, encoding="utf-8") as f:
    service = f.read()
before = [line for line in service.splitlines() if line.startswith("Before=")]
check(any("ssh.socket" in line and "ssh.service" in line for line in before),
      "the service must run before sshd accepts connections (Before=ssh.socket ssh.service)")
with open(SCRIPT, encoding="utf-8") as f:
    script = f.read()
check("PasswordAuthentication no" in script, "ssh-key-only must write PasswordAuthentication no")

if shutil.which("cloud-init"):
    result = subprocess.run(["cloud-init", "schema", "-c", USER_DATA], capture_output=True, text=True)
    check(result.returncode == 0, "cloud-init schema: " + (result.stdout + result.stderr).strip())
else:
    print("cloud-init is not installed, schema not checked")

for error in errors:
    print("Error:", error)
if errors:
    sys.exit(1)
print("user-data and the SSH key-only service are fine")
