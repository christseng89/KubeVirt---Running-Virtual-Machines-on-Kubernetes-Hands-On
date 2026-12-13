# 在 macOS 安裝 Minikube 與 KubeVirt

**只想使用 Kubernetes，選方案 A。要執行 Fedora ARM64 虛擬機器，選方案 B。** 兩個方案可獨立使用，請先完成共用準備，再選一個方案。已在 Colima 部署 `demo2vm` 的讀者可直接看 B6。

| 方案 | Docker 執行環境 | Minikube profile 與 kubectl context |
|---|---|---|
| A．一般 Kubernetes 開發 | Docker Desktop | `mk-desktop` |
| B．KubeVirt 硬體加速 | Colima，啟用巢狀虛擬化 | `minikube`（預設） |

## 共用準備

在 Mac 的 Terminal 使用 zsh。先安裝 [Homebrew](https://brew.sh/)，再執行以下指令補齊缺少的工具。每個方案請在同一個終端機視窗中依序操作。若指令失敗，先排除錯誤再繼續。

```bash
command -v minikube >/dev/null || brew install minikube
command -v kubectl >/dev/null || brew install kubectl
```

`minikube -p` 選擇要管理的叢集，`kubectl --context` 選擇要查詢的 Kubernetes API。切換 Docker 端點不會搬移既有叢集。若兩個方案都要使用，請保留表中的不同名稱。

## 方案 A．用 Docker Desktop 執行 Kubernetes

### A1. 啟動 Docker Desktop

請先安裝 [Docker Desktop for Mac](https://docs.docker.com/desktop/setup/install/mac-install/)，並為 Minikube 預留 4 核心、8 GiB 記憶體及系統運作空間。無須啟用 Docker Desktop 內建的 Kubernetes。

```bash
open -a Docker
```

等 Docker Desktop 顯示引擎已啟動，再執行以下指令。這裡只指定目前視窗的 Docker 端點。

```bash
unset DOCKER_CONTEXT
export DOCKER_HOST="$(docker context inspect desktop-linux --format '{{.Endpoints.docker.Host}}')"
docker info --format '{{.Name}}'
```

### A2. 建立並驗證叢集

```bash
minikube start -p mk-desktop --driver=docker --cpus=4 --memory=8192 --keep-context
kubectl --context=mk-desktop get nodes
```

節點應顯示 `Ready`。`--keep-context` 會保留原本的 kubectl 預設值。若只使用方案 A，可用 `kubectl config use-context mk-desktop` 將它設為預設。

本機的 Docker Desktop 節點沒有 `/dev/kvm`。若要執行下方的 ARM64 VM，請改用方案 B。

## 方案 B．用 Colima 和 KubeVirt 執行 Fedora ARM64

本方案在 Apple M3 Max 驗證。Mac 必須支援巢狀虛擬化。將 [demo2vm_mac.yaml](demo2vm_mac.yaml) 和本文件放在 `~/kubevirt1`。Colima 提供 Docker 引擎，使用此方案無須啟動 Docker Desktop。

### B1. 啟動 Colima

```bash
cd ~/kubevirt1
command -v docker >/dev/null || brew install docker
command -v colima >/dev/null || brew install colima
colima start --profile kubevirt --vm-type vz --nested-virtualization \
  --cpu 6 --memory 12 --disk 60 --activate=false
colima ssh --profile kubevirt -- ls -l /dev/kvm
```

確認有 `/dev/kvm`。若 Colima 回報已在執行，既有設定會保留。只有在裝置存在時才繼續。

### B2. 建立叢集並設為預設

若已有名為 `minikube` 的 profile，先用 `docker --context colima-kubevirt ps -a --filter "name=^/minikube$"` 確認同名容器在 Colima 內。若找不到同名容器，請先確認原叢集位置再繼續。切換 Docker 端點不會搬移叢集。

**選擇 Docker Context。** 新開 Terminal 後，若要執行 `minikube ssh`、`status` 或 `addons`，請先確認 `docker context show` 顯示 `colima-kubevirt`。若只執行 `kubectl get vm`，不需要切換 Docker。

若希望新視窗也預設使用 Colima，請執行一次以下指令。這會影響其他 Docker 專案。`unset` 只會清除目前 shell 的環境變數，`docker context use` 才會儲存預設值。

```bash
unset DOCKER_HOST DOCKER_CONTEXT
docker context use colima-kubevirt
docker context show
```

若要保留 Docker Desktop 為預設，改用以下指令。每次新開視窗操作此叢集前都要執行。

```bash
unset DOCKER_HOST
export DOCKER_CONTEXT=colima-kubevirt
docker context show
```

**首次建立叢集。** 兩種設定擇一即可。以下指令先核對 Docker 引擎，再將 kubectl 的預設 context 設為 `minikube`。已建立叢集的使用者不必重跑此段。

```bash
docker info --format '{{.Name}}' | grep -x colima-kubevirt &&
minikube start -p minikube --driver=docker --cpus=4 --memory=8192 --addons=kubevirt &&
kubectl config use-context minikube
```

若要將預設 Docker 引擎切回 Docker Desktop，執行 `unset DOCKER_HOST DOCKER_CONTEXT`，再執行 `docker context use desktop-linux`。這不會切換 kubectl 的 context。

### B3. 等待 KubeVirt 並確認 KVM 資源

```bash
DOCKER_CONTEXT=colima-kubevirt minikube -p minikube ssh -- 'ls -l /dev/kvm'
kubectl wait --for=condition=Ready node/minikube --timeout=5m
for i in {1..120}; do
  kubectl -n kubevirt get kubevirt kubevirt >/dev/null 2>&1 && break
  sleep 5
done
kubectl -n kubevirt wait --for=condition=Available kubevirt/kubevirt --timeout=10m
kubectl get nodes -o custom-columns='NAME:.metadata.name,KVM:.status.allocatable.devices\.kubevirt\.io/kvm'
```

首次安裝要等映像下載和 KubeVirt 資源建立。節點必須有 `/dev/kvm`，且 KVM 欄位大於 0。本次顯示 `1k`，代表可分配資源數量，與 CPU 核心數無關。

### B4. 讓 KubeVirt 使用硬體加速

```bash
kubectl -n kubevirt patch kubevirt kubevirt --type=merge \
  -p '{"spec":{"configuration":{"developerConfiguration":{"useEmulation":false}}}}'
kubectl -n kubevirt get kubevirt kubevirt \
  -o jsonpath='{.spec.configuration.developerConfiguration.useEmulation}{"\n"}'
```

確認輸出為 `false`，等約 10 秒再建立 VM。此設定影響整個叢集後續啟動的 VM。這版 Minikube 外掛預設啟用軟體模擬，會讓 ARM64 VM 因 `host-passthrough` 不相容而無法啟動。

### B5. 部署 demo2vm 並等待 Fedora 啟動

```bash
kubectl apply -f demo2vm_mac.yaml
kubectl wait --for=condition=Ready vm/demo2vm --timeout=10m
kubectl wait --for=jsonpath='{.status.guestOSInfo.machine}'=aarch64 vmi/demo2vm --timeout=5m
```

此範例使用 2 vCPU、2 GiB 記憶體與 Fedora ARM64 映像。系統磁碟為暫存的 containerDisk，停止 VM 或重建 VMI 會失去客體內的變更。

### B6. 驗證客體系統和 KVM

```bash
kubectl get vm,vmi
kubectl get vmi demo2vm -o jsonpath='{.status.guestOSInfo.prettyName}{" "}{.status.guestOSInfo.machine}{"\n"}'
POD=$(kubectl get pod -l vm.kubevirt.io/name=demo2vm \
  --field-selector=status.phase=Running -o jsonpath='{.items[0].metadata.name}')
kubectl exec "$POD" -c compute -- virsh qemu-monitor-command default_demo2vm '{"execute":"query-kvm"}'
```

驗證通過時，VM 和 VMI 都為 `Running`、`READY=True`，客體顯示 `Fedora Linux 45 (Cloud Edition) aarch64`，QEMU 回傳的 `enabled` 和 `present` 都是 `true`。

## 選用功能與日常操作

### 儲存、資源監控與 Dashboard

這些功能可視需要啟用。方案 B 的 Fedora 範例使用 containerDisk，不依賴 CSI。請在已設定對應 Docker 端點的視窗中，先執行方案 A 的 `PROFILE=mk-desktop` 或方案 B 的 `PROFILE=minikube`。

```bash
minikube -p "$PROFILE" addons enable csi-hostpath-driver
minikube -p "$PROFILE" addons enable metrics-server
```

要開啟 Dashboard 時，請另外執行下列指令。瀏覽器開啟後，保留終端機視窗。按 Ctrl+C 可結束連線。

```bash
minikube -p "$PROFILE" dashboard
```

### 常用指令

新開視窗後，若只使用 kubectl，可直接查詢。若要執行 minikube 指令，請先依 A1 或 B2 確認 Docker 端點，並指定 `PROFILE=mk-desktop` 或 `PROFILE=minikube`。

| 操作 | 指令 |
|---|---|
| 查看目前的 kubectl 目標 | `kubectl config current-context` |
| 查看節點與 Pod | `kubectl --context="$PROFILE" get nodes,pods -A` |
| 查看叢集狀態 | `minikube -p "$PROFILE" status` |
| 查看節點 IP | `minikube -p "$PROFILE" ip` |
| 登入節點 | `minikube -p "$PROFILE" ssh` |
| 停止叢集 | `minikube -p "$PROFILE" stop` |
| 再次啟動既有叢集 | `minikube -p "$PROFILE" start --keep-context` |
| 升級 Minikube CLI | `brew upgrade minikube` |
| **永久刪除指定叢集及其本機資料** | `minikube -p "$PROFILE" delete` |

若 Colima 也已停止，先執行 `colima start --profile kubevirt --activate=false`。方案 B 重新啟動後，依 B4 確認 `useEmulation` 仍為 `false`，再依 B6 驗證。

## 疑難排解

- **`No such container: minikube`**　先用 `docker --context colima-kubevirt ps -a --filter "name=^/minikube$"` 查詢。若容器是 `Up`，可直接執行 `DOCKER_CONTEXT=colima-kubevirt minikube -p minikube status`。若新視窗仍連錯引擎，檢查 `printenv DOCKER_HOST DOCKER_CONTEXT` 及 shell 啟動檔是否覆寫預設值。
- **看到其他叢集的 VM**　用 `kubectl config current-context` 檢查。若要回到方案 B，可執行 `kubectl config use-context minikube`。
- **節點持續 NotReady**　用 `kubectl -n kube-system logs ds/kube-proxy --tail=10` 查看原因。若有 `fsnotify watcher init: too many open files`，執行下方指令，再從 B3 繼續。這個調整只作用於 Colima Linux VM，重啟後可能要重做。

```bash
colima ssh --profile kubevirt -- sudo sysctl -w fs.inotify.max_user_instances=512
```

- **VM 未啟動**　用 `kubectl describe vmi demo2vm` 查看事件，確認 B3 有可用 KVM，且 B4 在建立 VM 前已完成。

## 驗證環境與參考資料

方案 B 使用 macOS 27.2.1、Colima 0.10.3、Minikube 1.39.0、Kubernetes 1.37.0 和 KubeVirt 1.9.0。其他版本的預設值可能不同。

[Minikube 安裝](https://minikube.sigs.k8s.io/docs/start/) · [Docker Driver](https://minikube.sigs.k8s.io/docs/drivers/docker/) · [Colima 設定](https://colima.run/docs/configuration/) · [KubeVirt ARM64](https://kubevirt.io/user-guide/cluster_admin/virtual_machines_on_Arm64/)
