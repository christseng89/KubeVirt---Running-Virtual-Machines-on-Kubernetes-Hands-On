# 在 Apple M3 Max 上用 Minikube 和 KubeVirt 啟動 Fedora ARM64

這份指南使用 Colima 的 `kubevirt` 虛擬機器，將 Minikube profile 和 kubectl 預設 context 都設為 **`minikube`**。完成後可直接執行 `kubectl get vm`。已部署的環境可直接看第 6 步。

適用於支援巢狀虛擬化的 Mac。請先安裝 Homebrew、Docker CLI、Minikube 和 kubectl，將 [demo2vm_mac.yaml](demo2vm_mac.yaml) 放在 `~/kubevirt`。依序在同一個 zsh 視窗執行各段。任一步驟報錯時先停下檢查。

## 0. 共用準備

在 Mac 的 Terminal 使用 zsh。先安裝 [Homebrew](https://brew.sh/)，再執行以下指令補齊缺少的工具。每個方案請在同一個終端機視窗中依序操作。若指令失敗，先排除錯誤再繼續。

```bash
command -v minikube >/dev/null || brew install minikube
```

## 1. 啟動 Colima

```bash
cd ~/kubevirt
command -v colima >/dev/null || brew install colima
colima start --profile kubevirt --vm-type vz --nested-virtualization \
  --cpu 6 --memory 12 --disk 60 --activate=false
colima ssh --profile kubevirt -- ls -l /dev/kvm
```

確認有 `/dev/kvm`。若 Colima 回報已在執行，既有設定會保留。只有在裝置存在時才繼續。

## 2. 建立叢集並設為預設

若已有名為 `minikube` 的 profile，先用 `docker --context colima-kubevirt ps -a --filter "name=^/minikube$"` 確認同名容器在 Colima 內。若同名容器屬於 Docker Desktop，請先保留原叢集並停止本流程，切換 Docker 端點不會搬移叢集。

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

## 3. 等待 KubeVirt 並確認 KVM 資源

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

## 4. 讓 KubeVirt 使用硬體加速

```bash
kubectl -n kubevirt patch kubevirt kubevirt --type=merge \
  -p '{"spec":{"configuration":{"developerConfiguration":{"useEmulation":false}}}}'
kubectl -n kubevirt get kubevirt kubevirt \
  -o jsonpath='{.spec.configuration.developerConfiguration.useEmulation}{"\n"}'
```

確認輸出為 `false`，等約 10 秒再建立 VM。此設定影響整個叢集後續啟動的 VM。這版 Minikube 外掛預設啟用軟體模擬，會讓 ARM64 VM 因 `host-passthrough` 不相容而無法啟動。

## 5. 部署 demo2vm 並等待 Fedora 啟動

```bash
kubectl apply -f demo2vm_mac.yaml
kubectl wait --for=condition=Ready vm/demo2vm --timeout=10m
kubectl wait --for=jsonpath='{.status.guestOSInfo.machine}'=aarch64 vmi/demo2vm --timeout=5m
```

此範例使用 2 vCPU、2 GiB 記憶體與 Fedora ARM64 映像。系統磁碟為暫存的 containerDisk，停止 VM 或重建 VMI 會失去客體內的變更。

## 6. 驗證客體系統和 KVM

```bash
kubectl get vm,vmi
kubectl get vmi demo2vm -o jsonpath='{.status.guestOSInfo.prettyName}{" "}{.status.guestOSInfo.machine}{"\n"}'
POD=$(kubectl get pod -l vm.kubevirt.io/name=demo2vm \
  --field-selector=status.phase=Running -o jsonpath='{.items[0].metadata.name}')
kubectl exec "$POD" -c compute -- virsh qemu-monitor-command default_demo2vm '{"execute":"query-kvm"}'
```

本次重測確認 VM 和 VMI 都為 `Running`、`READY=True`，客體顯示 `Fedora Linux 45 (Cloud Edition) aarch64`，QEMU 回傳的 `enabled` 和 `present` 都是 `true`。

## 7. 儲存、資源監控與 Dashboard

```bash
minikube addons enable csi-hostpath-driver
minikube addons enable metrics-server
```

要開啟 Dashboard 時，請另外執行下列指令。瀏覽器開啟後，保留終端機視窗。按 Ctrl+C 可結束連線。

```bash
minikube dashboard
```

## 疑難排解

- **`No such container: minikube`**　先用 `docker --context colima-kubevirt ps -a --filter "name=^/minikube$"` 查詢。若容器是 `Up`，可直接執行 `DOCKER_CONTEXT=colima-kubevirt minikube -p minikube status`。若新視窗仍連錯引擎，檢查 `printenv DOCKER_HOST DOCKER_CONTEXT` 及 shell 啟動檔是否覆寫預設值。
- **看到其他叢集的 VM**　用 `kubectl config current-context` 檢查。若已切換到其他叢集，可執行 `kubectl config use-context minikube`。
- **節點持續 NotReady**　用 `kubectl -n kube-system logs ds/kube-proxy --tail=10` 查看原因。若有 `fsnotify watcher init: too many open files`，執行下方指令，再從第 3 步繼續。這個調整只作用於 Colima Linux VM，重啟後可能要重做。

```bash
colima ssh --profile kubevirt -- sudo sysctl -w fs.inotify.max_user_instances=512
```

- **VM 未啟動**　用 `kubectl describe vmi demo2vm` 查看事件，確認第 3 步有可用 KVM，且第 4 步在建立 VM 前已完成。

本次沿用已啟動的 Colima，重新建立 minikube 叢集。因另有舊叢集在運行，實測時已將 inotify 上限調至 512。

測試環境為 macOS 27.2.1、Colima 0.10.3、Minikube 1.39.0、Kubernetes 1.37.0 和 KubeVirt 1.9.0。
