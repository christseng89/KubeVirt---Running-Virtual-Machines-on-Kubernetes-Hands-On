# Surface Pro 12（ARM64）在 WSL 內安裝 Minikube

## 1. 方案

本筆記依 [Stack Overflow 原始方案](https://stackoverflow.com/questions/76030206/running-minikube-on-windows-with-hyperv-enabled-with-wsl2) 整理，並針對 ARM64 修正：Minikube、kubectl 與 Docker Engine 都在 WSL2 Ubuntu 內執行；Docker Desktop 的 WSL integration 保持關閉；Minikube 使用 WSL 內的原生 Docker Engine。

原文中的 AMD64 套件不可直接套用到 Surface Pro 12。本次實測：Ubuntu 24.04、`arm64`、WSL2、Minikube v1.39.0、Kubernetes v1.34.1。

## 2. 前置檢查

PowerShell：

```powershell
wsl --status
wsl -l -v
```

確認發行版為 WSL 2。Docker Desktop 設定維持：

- `Enable integration with my default WSL distro`：關閉
- `Enable integration with additional distros`：不選取任何發行版

本方案不依賴 Docker Desktop 的 `desktop-linux` context。

## 3. 啟用 WSL systemd

在 Ubuntu WSL 執行：

```bash
ps -p 1 -o comm=
systemctl is-system-running
```

若 PID 1 不是 `systemd`，編輯 `/etc/wsl.conf`：

```ini
[boot]
systemd=true
```

回到 PowerShell 執行 `wsl --shutdown` 後重新開啟 Ubuntu。參考：[Microsoft WSL systemd](https://learn.microsoft.com/en-us/windows/wsl/systemd/)。本次實測 systemd 已正常運作，不需要修改 `.wslconfig` 或啟用 nested virtualization。

## 4. 安裝原生 ARM64 Docker Engine

在 Ubuntu WSL 執行。架構由 `dpkg --print-architecture` 自動取得：

```bash
sudo apt-get update
sudo apt-get install -y ca-certificates curl
sudo install -m 0755 -d /etc/apt/keyrings
sudo curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
sudo chmod a+r /etc/apt/keyrings/docker.asc
printf '%s\n' \
  "Types: deb" \
  "URIs: https://download.docker.com/linux/ubuntu" \
  "Suites: $(. /etc/os-release && echo \"$VERSION_CODENAME\")" \
  "Components: stable" \
  "Architectures: $(dpkg --print-architecture)" \
  "Signed-By: /etc/apt/keyrings/docker.asc" | sudo tee /etc/apt/sources.list.d/docker.sources > /dev/null
sudo apt-get update
sudo apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
sudo systemctl enable --now docker
sudo usermod -aG docker "$USER"
```

重新開啟 WSL shell，或執行 `newgrp docker`。驗證：

```bash
dpkg --print-architecture
docker version --format '{{.Server.Os}}/{{.Server.Arch}}'
docker run --rm hello-world
```

預期包含 `arm64`、`linux/arm64` 與 `Hello from Docker!`。參考：[Docker Engine on Ubuntu](https://docs.docker.com/engine/install/ubuntu/)。

## 5. 確認 Docker context

```bash
docker context ls
docker context use default
```

應使用 `default *` 及 `unix:///var/run/docker.sock`，不要使用 `desktop-linux`。

## 6. 確認 Minikube

```bash
dpkg --print-architecture
minikube version
```

ARM64 不要直接安裝原文標示為 `amd64` 的 `.deb`。本次使用 Minikube v1.39.0；重新安裝時請從 [Minikube 官方安裝頁](https://minikube.sigs.k8s.io/docs/start/) 選 Linux ARM64 版本。

## 7. 建立 Minikube

```bash
minikube start \
  -p minikube \
  --driver=docker \
  --cni=flannel \
  --container-runtime=containerd \
  --kubernetes-version=v1.35.0 \
  --cpus=4 \
  --memory=8192 \
  --disk-size=40g \
  --wait=apiserver \
  --delete-on-failure=false \
  --preload=false

docker pull ghcr.io/flannel-io/flannel-cni-plugin:v1.9.1-flannel3
docker pull ghcr.io/flannel-io/flannel:v0.28.9

minikube image load ghcr.io/flannel-io/flannel-cni-plugin:v1.9.1-flannel3
minikube image load ghcr.io/flannel-io/flannel:v0.28.9

kubectl delete pod -n kube-flannel -l app=flannel
kubectl get nodes  
```

`--driver=docker` 使用 WSL 原生 Docker；`--container-runtime=containerd` 適用於本次 ARM64 環境；`--preload=false` 避免初次啟動使用不合適的預載快取。

需要清除並重建時：

```bash
minikube delete -p minikube --purge
```

## 8. 驗證

```bash
minikube status -p minikube
kubectl config use-context minikube
kubectl get nodes -o wide
kubectl get pods -A
kubectl get --raw=/readyz
```

成功標準：Minikube 節點為 `Ready`、核心 Pod 正常、`/readyz` 回傳 `ok`。

## 9. 本次實測結果

```text
Architecture:       arm64
Docker Server:      linux/arm64
Docker context:     default -> unix:///var/run/docker.sock
Minikube:           v1.39.0
Driver:             docker
Runtime:            containerd
Kubernetes:         v1.35.0
Node:               minikube Ready
API readiness:      ok
```

etcd、API Server、Controller Manager、Scheduler、CoreDNS、kube-proxy 與 storage-provisioner 均通過檢查。

## 10. KubeVirt 限制

上述結果代表 WSL 內 ARM64 Minikube/Kubernetes 控制平面成功，不等同於 KubeVirt VM 可執行。KubeVirt VM 通常需要 `/dev/kvm`：

```bash
ls -l /dev/kvm
```

若不存在，KubeVirt controller 與 CDI 可能可以安裝，但 VM 啟動仍可能失敗；手冊應分開判定 Kubernetes 安裝與 KubeVirt VM 啟動。

## 11. 故障排除

```bash
systemctl status docker
sudo systemctl enable --now docker
sudo usermod -aG docker "$USER"
newgrp docker
minikube status -p minikube
minikube profile list
minikube logs -p minikube
```

Windows PowerShell 與 WSL 內的 Minikube 是不同執行環境；本方案的 `minikube`、`kubectl`、`docker` 命令都應在 Ubuntu WSL 內執行。

## 12

```bash
docker pull docker.io/bitnami/kubectl:latest
minikube image load docker.io/bitnami/kubectl:latest
docker pull quay.io/kubevirt/virt-api:v1.9.0
minikube image load quay.io/kubevirt/virt-api:v1.9.0
docker pull quay.io/kubevirt/virt-controller:v1.9.0
minikube image load quay.io/kubevirt/virt-controller:v1.9.0
docker pull quay.io/kubevirt/virt-exportproxy:v1.9.0
minikube image load quay.io/kubevirt/virt-exportproxy:v1.9.0
docker pull quay.io/kubevirt/virt-template-apiserver:v0.2.2
minikube image load quay.io/kubevirt/virt-template-apiserver:v0.2.2
docker pull quay.io/kubevirt/virt-template-controller:v0.2.2
minikube image load quay.io/kubevirt/virt-template-controller:v0.2.2
docker pull quay.io/kubevirt/virt-launcher:v1.9.0
minikube image load quay.io/kubevirt/virt-launcher:v1.9.0
docker pull quay.io/kubevirt/virt-handler:v1.9.0
minikube image load quay.io/kubevirt/virt-handler:v1.9.0

minikube addons enable kubevirt

kubectl get po -n kubevirt
kubectl get kubevirt.kubevirt.io/kubevirt -n kubevirt -o=jsonpath="{.status.phase}"
# Deployed

kubectl --context=minikube -n kubevirt get kubevirt kubevirt -o jsonpath='{.spec.configuration.developerConfiguration.useEmulation}{"\n"}'
# true

docker pull quay.io/kubevirt/cirros-container-disk-demo:latest
minikube image load quay.io/kubevirt/cirros-container-disk-demo:latest
virtctl version

# kubectl apply -f https://kubevirt.io/labs/manifests/vm.yaml

nano vm.yaml
#  image: quay.io/kubevirt/cirros-container-disk-demo:20261204_edf7dff0cc-arm64

kubectl apply -f vm_arm.yaml

kubectl get vm
kubectl describe vm testvm
kubectl get vm -o yaml testvm

virtctl start testvm
kubectl get vmi
kubectl describe vmi testvm

virctl console testvm
```
