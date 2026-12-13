# Fedora ARM64 QEMU TCG login test

This test was verified on WSL2 ARM64 without `/dev/kvm`.
It uses QEMU TCG software emulation. Boot is slow; on this environment
the Fedora login prompt appeared after several minutes.

## File roles

- The commands in this document are Bash commands and must be run inside WSL.
- `fedora-arm64-base.qcow2` is the downloaded, immutable Fedora base image.
- `fedora-arm64.qcow2` is the VM's writable virtual hard disk. It is not a
  Bash script or a Bash command. Keep this file to preserve the VM after
  rebooting or exiting QEMU.
- `seed.img` is the cloud-init configuration disk used during first boot.

## Install tools ONCE

```bash
sudo apt install -y qemu-system-aarch64 qemu-efi-aarch64 cloud-image-utils curl
```

## Download the Fedora 44 ARM64 base image once

You do not need to download the image on every run. Keep the downloaded
image immutable as a base image, then create a new qcow2 overlay for each
clean cloud-init test. Cloud-init normally applies the seed only during the
first boot.

```bash
cd ~

if [ ! -f "$HOME/fedora-arm64-base.qcow2" ]; then
  curl -L -o "$HOME/fedora-arm64-base.qcow2" \
    https://download.fedoraproject.org/pub/fedora/linux/releases/44/Cloud/aarch64/images/Fedora-Cloud-Base-Generic-44-1.7.aarch64.qcow2
fi

rm -f "$HOME/fedora-arm64.qcow2"
qemu-img create -f qcow2 -F qcow2 \
  -b "$HOME/fedora-arm64-base.qcow2" \
  "$HOME/fedora-arm64.qcow2"
```

## Create the cloud-init seed

The explicit `chpasswd.list` entry is required for the console password.

```bash
cat > user-data <<'EOF'
#cloud-config
users:
  - name: fedora
    groups: wheel
    sudo: ALL=(ALL) NOPASSWD:ALL
    shell: /bin/bash
    lock_passwd: false

chpasswd:
  list: |
    fedora:fedora
  expire: false

ssh_pwauth: true
EOF

cat > meta-data <<'EOF'
instance-id: fedora-arm64-login-test
local-hostname: fedora-arm64
EOF

rm -f seed.img
cloud-localds --disk-format=raw seed.img user-data meta-data
```

Do not reuse an older `seed.img` or overlay disk after changing the
credentials. Keep the base image, but recreate the overlay. If another QEMU
process is still running, stop it first:

```bash
pgrep -af qemu-system-aarch64
kill <PID>
rm -f seed.img
```

The seed must contain the explicit `chpasswd.list` entry shown above. An
old seed containing only `chpasswd: expire: false` will not set the
`fedora` password.

## Boot Fedora with software emulation

Two GiB of RAM, two vCPUs, and virtio RNG reduce the startup delay under
TCG. Do not add `-enable-kvm`; WSL2 ARM64 does not provide `/dev/kvm`.

```bash
qemu-system-aarch64 \
  -machine virt \
  -cpu max \
  -accel tcg \
  -m 2G \
  -smp 2 \
  -bios /usr/share/qemu-efi-aarch64/QEMU_EFI.fd \
  -drive file="$HOME/fedora-arm64.qcow2",if=virtio,format=qcow2 \
  -drive file="$PWD/seed.img",if=virtio,format=raw \
  -object rng-random,filename=/dev/urandom,id=rng0 \
  -device virtio-rng-pci,rng=rng0 \
  -nographic
```

## Verified login

```text
login: fedora
password: fedora
```

Verified result:

```text
[fedora@fedora-arm64 ~]$
```

The password was verified on 2026-12-13 using Fedora 44, kernel
`6.19.10-300.fc44.aarch64`, and QEMU TCG.

If boot stops with `Failed to start up manager` or `Freezing execution`,
stop the old QEMU process and repeat the test from a newly downloaded clean
qcow2 image. TCG boot is CPU-intensive and should not be run concurrently
with another QEMU instance using the same disk.

## Exit QEMU

Press `Ctrl+C`, or press `Ctrl+A`, release both keys, then press lowercase
`x`. If the terminal does not pass the escape sequence, stop QEMU from a
second WSL terminal:

```bash
pgrep -af qemu-system-aarch64
kill <PID>
```

## Re-enter the same VM

After `fedora/fedora` succeeds, keep the same `fedora-arm64.qcow2` overlay.
Do not download the base image or recreate the overlay again. For the safest
shutdown, run this inside Fedora first:

```bash
sudo poweroff
```

After QEMU exits, run the same QEMU command again. The VM will boot from the
existing overlay and the login will still work:

```text
login: fedora
password: fedora
```

If QEMU was exited with `Ctrl+A`, `x` while Fedora was still running, simply
run the same command again; however, a normal `sudo poweroff` is preferred to
avoid an unclean filesystem shutdown. The seed disk may remain attached, but
it is not needed after the first successful cloud-init boot.

## NOTES

可以在 WSL 上使用 QEMU，但不能直接把這個 QEMU 指令套用到目前的 KubeVirt。

差異是：

- 你手動執行 QEMU 使用：

```text
-cpu max -accel tcg
```

也就是純軟體模擬。

- KubeVirt 會在 `virt-launcher` Pod 裡自行產生 QEMU/libvirt 設定。
- 目前你的 ARM64 KubeVirt 預設產生 `host-passthrough`。
- WSL 沒有 `/dev/kvm`，所以 KubeVirt 仍會失敗。

因此：

```text
WSL + 直接 QEMU TCG：可以
WSL + 目前 KubeVirt ARM64：不能直接使用同一套 QEMU 參數
```

要讓 KubeVirt 正常執行，建議使用：

1. 有 `/dev/kvm` 的原生 ARM64 Linux 主機；或
2. AMD64 KubeVirt node，加上 KubeVirt v1.9 的 `CrossArchitectureVirtualization`；或
3. 自訂/修改 KubeVirt，使 ARM64 TCG 使用 `-cpu max`，但這不是標準設定。

你現在已證明 WSL 可以透過 QEMU TCG 執行 Fedora ARM64；尚未證明 KubeVirt 可以在同一環境執行。

---
