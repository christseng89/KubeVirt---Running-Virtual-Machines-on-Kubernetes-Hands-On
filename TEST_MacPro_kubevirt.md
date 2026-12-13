# 在 Apple M3 Max 用 Colima、Minikube 與 KubeVirt 啟動 Fedora ARM64

**驗證成功**　demo2vm 已進入 Fedora Linux 45（aarch64），QEMU 確認 KVM 已啟用。第 4 步的 useEmulation 設定是本次修復關鍵。

本次使用 macOS 27.2.1、Colima 0.10.3、Lima 2.3.1、Minikube 1.39.0、Kubernetes 1.37.0。測試環境與 Docker Desktop 分開，原本的 minikube 叢集可以保留。請將本文件和同附的 `demo2vm_mac.yaml` 放在同一個資料夾，在該目錄開啟 Terminal。以下指令使用 zsh。

**若測試環境仍在執行，直接從第 2 步設定終端機，再跳到第 6 步查看結果。** 同名 VM 可以存在不同叢集。請確認每次查詢都指定 minikube。

## 1. 建立支援巢狀虛擬化的 Linux VM

本機已有 Homebrew、Docker CLI、kubectl、minikube。可用 `which brew docker kubectl minikube` 檢查。需要支援巢狀虛擬化的 Mac，例如本次的 M3 Max。

```bash
brew install colima
colima start --profile kubevirt --vm-type vz --nested-virtualization \
  --cpu 6 --memory 12 --disk 60 --activate=false
colima ssh --profile kubevirt -- ls -l /dev/kvm
```

確認輸出包含字元裝置 `/dev/kvm`。若沒有，請先檢查 Colima 的 vz 和 nestedVirtualization 設定。這一步失敗時先不要建叢集。

## 2. 讓這個 Terminal 使用 Colima

```bash
unset DOCKER_CONTEXT
export DOCKER_HOST="unix://$HOME/.colima/kubevirt/docker.sock"
docker info --format '{{.Name}}'
kubectl config current-context
```

Docker 應回傳 `colima-kubevirt`。這只影響目前的 shell，另開 Terminal 後要再執行一次。未確認 Docker 目標前請勿繼續。

## 3. 建立獨立的 Minikube 叢集

```bash
minikube start -p minikube --driver=docker --cpus=4 --memory=8192 --keep-context --addons=kubevirt
kubectl --context=minikube wait --for=condition=Ready node/minikube --timeout=5m
minikube -p minikube ssh -- 'ls -l /dev/kvm; grep mtu /etc/cni/net.d/10-kindnet.conflist'
```

本次節點內有 `/dev/kvm`，Kindnet MTU 為 1500。若找不到裝置，請用 `docker --context colima-kubevirt ps --filter name=minikube` 確認節點確實在 Colima 內。若 MTU 是 65535，先確認是否連錯環境。

## 4. 等待 KubeVirt 部署

首次需要下載多個映像。先檢查安裝狀態，等到出現 kubevirt 資源再執行 wait。

```bash
kubectl --context=minikube -n kube-system logs kubevirt-install-manager --tail=15
kubectl --context=minikube -n kubevirt get kubevirt
kubectl --context=minikube -n kubevirt wait --for=condition=Available kubevirt/kubevirt --timeout=10m
kubectl --context=minikube -n kubevirt get pods
kubectl --context=minikube get nodes -o custom-columns='NAME:.metadata.name,KVM:.status.allocatable.devices\.kubevirt\.io/kvm'
```

KVM 欄位應大於 0，代表節點可分配 KVM 裝置。若出現 0 或 <none>，先檢查 virt-handler 和第 3 步。實際使用的加速方式要在 VM 啟動後確認。

### 關鍵設定：關閉這個測試叢集的軟體模擬

只有在上一步確認 KVM 資源大於 0 後才執行。此設定會影響 minikube 叢集的所有新 VM。不要對原本缺少 /dev/kvm 的 Docker Desktop 叢集執行。

```bash
kubectl --context=minikube -n kubevirt patch kubevirt kubevirt --type=merge -p '{"spec":{"configuration":{"developerConfiguration":{"useEmulation":false}}}}'
kubectl --context=minikube -n kubevirt get kubevirt kubevirt -o jsonpath='{.spec.configuration.developerConfiguration.useEmulation}{"\n"}'
```

確認輸出為 `false`，等約 10 秒讓控制器取得設定。本次 KubeVirt v1.9.0 安裝程式預設設為 true，導致 virt-launcher 沒有申請 KVM，並發生 host-passthrough 錯誤。改成 false 後，新 Pod 成功申請 1 個 KVM 裝置。無須啟用 Sidecar，也無須指定 CPU 型號 max。

**只有先前已啟動失敗的測試 VM 才需要這段。** 若是首次建立，直接跳到第 5 步。以下指令會停止測試 VM，請確認沒有要保留的暫存資料。

```bash
kubectl --context=minikube -n default patch vm demo2vm --type=merge -p '{"spec":{"runStrategy":"Halted"}}'
kubectl --context=minikube -n default wait --for=delete vmi/demo2vm --timeout=60s
```

若 VMI 已不存在，直接進入第 5 步。附檔的 runStrategy 為 Always，重新套用會啟動 VM。

## 5. 建立 demo2vm

請使用本文件附帶的 ARM64 測試版，避免誤用原先同名的 AMD64 範例。

```bash
kubectl --context=minikube -n default apply -f demo2vm_mac.yaml
kubectl --context=minikube -n default wait --for=condition=Ready vm/demo2vm --timeout=5m
```

本檔指定 2 vCPU、2 GiB 記憶體，使用固定映像摘要的 Fedora 多架構 containerDisk。保留 KubeVirt 預設 CPU 模式，透過 cloud-init 將開機結果寫入主控台。測試檔沒有設定共用登入密碼。containerDisk 為暫存磁碟，停止 VM 或重建 VMI 後會失去客體寫入的資料。

## 6. 驗證啟動結果

```bash
kubectl --context=minikube -n default get vm,vmi
POD=$(kubectl --context=minikube -n default get pod -l vm.kubevirt.io/name=demo2vm -o jsonpath='{.items[0].metadata.name}')
kubectl --context=minikube -n default exec "$POD" -c compute -- virsh qemu-monitor-command default_demo2vm '{"execute":"query-kvm"}'
kubectl --context=minikube -n default logs "$POD" -c guest-console-log | grep -a DEMO2VM_BOOT_OK
```

VM 的 Ready 可能早於 Fedora 開機完成。首次請等候 cloud-init 執行完畢再查日誌。日誌輪替後可能看不到先前的開機訊息。

本次實測輸出的關鍵內容如下。QEMU 回傳的 id 每次可能不同。

```text
demo2vm   Running   True
{"return":{"enabled":true,"present":true},"id":"libvirt-79"}
DEMO2VM_BOOT_OK aarch64 Fedora release 45 (Forty Five)
```

也可以直接讀取來自 guest agent 的作業系統資訊。若剛開機時尚未顯示內容，等一分鐘再查。

```bash
kubectl --context=minikube -n default get vmi demo2vm -o jsonpath='{.status.guestOSInfo.prettyName}{" "}{.status.guestOSInfo.machine}{"\n"}'
```

本次結果為 `Fedora Linux 45 (Cloud Edition) aarch64`。若只有 Running 卻沒有客體資訊，檢查事件與主控台最後 30 行。

```bash
kubectl --context=minikube -n default get events --sort-by=.lastTimestamp | tail -12
kubectl --context=minikube -n default logs "$POD" -c guest-console-log --tail=30
```

## 7. 暫停與再次啟動

使用同一個 Terminal，或先執行第 2 步。以下操作會中斷測試 VM，請先確認無需保留暫存資料。

```bash
minikube stop -p minikube
colima stop --profile kubevirt
unset DOCKER_HOST
```

下次啟動時執行以下指令，再依第 4 步確認 useEmulation 仍為 false，最後執行第 6 步。

```bash
colima start --profile kubevirt --activate=false
unset DOCKER_CONTEXT
export DOCKER_HOST="unix://$HOME/.colima/kubevirt/docker.sock"
minikube start -p minikube --keep-context
```

只想回到 Docker Desktop 時，關閉這個 Terminal 或執行 `unset DOCKER_HOST` 即可。使用 `docker context show` 和 `kubectl config current-context` 核對目標。

