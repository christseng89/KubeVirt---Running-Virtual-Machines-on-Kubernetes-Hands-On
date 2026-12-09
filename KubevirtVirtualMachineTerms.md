# KubeVirt Terms

| 类型 | 说明 |
|---|---|
| VM | 虚拟机的持久化定义 |
| VMI | 正在运行的虚拟机**实例** |
| VirtualMachineReplicaSet | 管理多个相同 VMI **实例**的控制器 |
| VirtualMachinePool | 管理一组虚拟机的资源池 |
| VirtualMachineClusterInstancetype | 标准化的硬件配置文件 |
| VirtualMachineClusterPreference | 标准化的客户机设置 |
| DataVolume | 由系统管理的虚拟机磁盘映像 |
| VirtualMachineSnapshot | 虚拟机的时间点备份 |
| VirtualMachineRestore | 从快照恢复虚拟机 |

```text
my-vm-v1
  └── 安裝其他應用程式
        ↓
my-vm-v1-snapshot
        ↓ Restore
my-vm-v2

```
---
# VM Spec for Auto QA

KubeVirt 沒有單一 `runStrategy` 可以同時滿足這兩個需求。

建議使用以下方式：

**0. Default Halted**

```
spec:
  runStrategy: Halted
```

**1. Manual Start + Auto Restart on Failure**

```
spec:
  runStrategy: RerunOnFailure
```

**2. Manual Stop**

```
kubectl patch vm fedora-vm -n default --type merge -p '{"spec":{"runStrategy":"Halted"}}'
```

**3. Manual Start**

```
kubectl patch vm fedora-vm -n default --type merge -p '{"spec":{"runStrategy":"RerunOnFailure"}}'
```

**簡單來說：**

- Start：使用 `RerunOnFailure`，故障時自動 Restart。
- Stop：切換至 `Halted`，不再自動 Restart。

這是最簡單的實現方式。

```mermaid
flowchart TD
    A["Halted<br/>預設停止"] 
    B["Administrator Start"]
    C["RerunOnFailure<br/>VM Running"]
    D{"VM 是否發生 Failure?"}
    E["自動 Restart VMI"]
    F["Administrator Stop"]
    G["Halted<br/>停止，不再自動啟動"]
    H["正常完成<br/>不自動 Restart"]

    A --> B
    B --> C
    C --> D
    D -->|Yes| E
    E --> C
    D -->|No| H
    C --> F
    F --> G
    G --> B

```
---

# Kubuvirt images

- <https://hub.docker.com/search?q=kubevirt>

---

# Cloud-init

- demov2vm <https://docs.cloud-init.io/en/latest/explanation/format/cloud-config.html#user-data-formats-cloud-config>
- demov3vm 
```bash
sed -i 's/\r$//' demo3_cloudconfigfile
base64 -w 0 demo3_cloudconfigfile
echo '...' | base64 -d # Not secured
```

```yaml
userDataBase64: ...
```
- demov4vm

```bash
virtctl --context=minikube create vm --name=demo4vm --user=fedora --password-file=./demo4password --volume-containerdisk=src:kubevirt/fedora-cloud-container-disk-demo | kubectl apply --dry-run=client -o yaml -f -
```

---
# Instance Types and Preferences
- <https://kubevirt.io/user-guide/user_workloads/instancetypes/>

## Instance Type
- VM resources
  - CPU / vCPUs
  - Memory
  - Optional GPUs or host devices

> KubeVirt provides two CRDs for instance types, a cluster wide VirtualMachineClusterInstancetype and a namespaced VirtualMachineInstancetype.

## Preference
- Preferred VM hardware and runtime settings
  - Firmware: BIOS/UEFI
  - Disk bus: virtio, SATA, or SCSI
  - Network interface model: virtio, etc.
  - CPU topology

> KubeVirt also provides two preference based CRDs, a cluster wide VirtualMachineClusterPreference and namespaced VirtualMachinePreference.  

# Define Custom Instance Type

```bash
kubectl get crd | grep instancetype.kubevirt
# virtualmachineclusterinstancetypes.instancetype.kubevirt.io   2026-12-03T11:15:05Z
# virtualmachineclusterpreferences.instancetype.kubevirt.io     2026-12-03T11:15:05Z
# virtualmachineinstancetypes.instancetype.kubevirt.io          2026-12-03T11:15:05Z
# virtualmachinepreferences.instancetype.kubevirt.io            2026-12-03T11:15:05Z

kubectl get virtualmachineclusterinstancetypes
kubectl get virtualmachineclusterinstancetypes cx1.2xlarge -o yaml

virtctl --context=minikube create instancetype --help
virtctl --context=minikube create instancetype --name=thinknyx.small --cpu=2 --memory=512Mi | kubectl apply --dry-run=client -o yaml -f -

virtctl --context=minikube create instancetype --name=thinknyx.small --cpu=2 --memory=512Mi | kubectl apply --dry-run=client -o yaml -f - > 05_instancetype.yaml

kubectl apply -f 05_instancetype.yaml
kubectl get virtualmachineclusterinstancetypes | grep thinknyx.small

kubectl describe virtualmachineclusterinstancetypes thinknyx.small
kubectl get virtualmachineclusterinstancetypes thinknyx.small -o yaml
```

---

## Custom Preference

```bash
kubectl get crd | grep instancetype.kubevirt
# virtualmachineclusterinstancetypes.instancetype.kubevirt.io   2026-12-03T11:15:05Z
# virtualmachineclusterpreferences.instancetype.kubevirt.io     2026-12-03T11:15:05Z
# virtualmachineinstancetypes.instancetype.kubevirt.io          2026-12-03T11:15:05Z
# virtualmachinepreferences.instancetype.kubevirt.io            2026-12-03T11:15:05Z

kubectl get virtualmachineclusterpreferences
kubectl get virtualmachineclusterpreferences centos.stream10 -o yaml
kubectl get virtualmachineclusterpreferences linux -o yaml
kubectl get virtualmachineclusterpreferences windows.11 -o yaml

virtctl --context=minikube create preference --help
virtctl --context=minikube create preference --name=thinknyx.linux --cpu-topology=sockets | kubectl apply --dry-run=client -o yaml -f -

virtctl --context=minikube create preference --name=thinknyx.linux --cpu-topology=sockets | kubectl apply --dry-run=client -o yaml -f - > 05_preference.yaml

kubectl apply -f 05_preference.yaml
kubectl get virtualmachineclusterpreferences | grep thinknyx.linux

kubectl describe virtualmachineclusterpreferences thinknyx.linux
kubectl get virtualmachineclusterpreferences thinknyx.linux -o yaml
```

---
# Create a VM to use Custom instancetype and preference

```bash
virtctl create vm --help
virtctl create vm --name=demo5vm --password-file=./demo4password --instancetype=thinknyx.small --preference=thinknyx.linux --volume-containerdisk=src:kubevirt/fedora-cloud-container-disk-demo:latest | kubectl apply --dry-run=client -o yaml -f -

virtctl create vm --name=demo5vm --password-file=./demo4password --instancetype=thinknyx.small --preference=thinknyx.linux --volume-containerdisk=src:kubevirt/fedora-cloud-container-disk-demo:latest | kubectl apply -o yaml -f - > demo5vm.yaml

kubectl apply -f demo5vm.yaml
kubectl --context=minikube get vm
kubectl --context=minikube get vm demo5vm -o yaml
kubectl --context=minikube get vmi demo5vm -o yaml

virtctl --context=minikube console demo5vm
# id fedora, password ...
```
---
# Expose VM via Service SSH

```bash
kubectl --context=minikube apply -f demo6vm.yaml
kubectl --context=minikube get vm

kubectl create svc nodeport demo6vmsvc --node-port=31000 --tcp=22:22 --dry-run=client -o yaml > demo6vmsvc.yaml

notepad demo6msvc.yaml
```

```yaml
...
  selector:
    app: demo6app

```

```bash
kubectl --context=minikube apply -f demo6vmsvc.yaml
kubectl --context=minikube get svc
kubectl --context=minikube get ep

virtctl --context=minikube -n default console demo6vm
  ip -br addr
  ip route
  nmcli device status
  sudo ss -lntp '( sport = :22 )'
  sudo ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub

```

```bash
ssh-keygen -R vm.demo6vm.default
ssh -o 'ProxyCommand=virtctl --context=minikube -n default port-forward --stdio=true vm/demo6vm 22' fedora@vm.demo6vm.default
  uptime
  ip addr
  whoami
  pwd
  uname -a

  ip -br addr
  ip route
  nmcli device status
  sudo ss -lntp '( sport = :22 )'
```

## Using RSA without entering password

```bash
ssh-keygen -t rsa
cat .ssh/id_rsa.pub

cp demo6vm.yaml demo6vm_ssh.yaml
notepad demo6vm_ssh.yaml

```

```yaml
          userData: |
            #cloud-config
            users:
              - name: user1
                ssh_authorized_keys: 
                  - ssh-rsa ...

```

```powershell
kubectl --context=minikube apply -f demo6vm_ssh.yaml
virtctl --context=minikube -n default restart demo6vm
virtctl --context=minikube -n default console demo6vm
# cannot login now ...

ssh-keygen -R vm.demo6vm.default
ssh -i "$env:USERPROFILE\.ssh\id_rsa" -o IdentitiesOnly=yes -o StrictHostKeyChecking=ask -o 'ProxyCommand=virtctl --context=minikube -n default port-forward --stdio=true vm/demo6vm 22' user1@vm.demo6vm.default
  free -h
  exit

```

---
# Persistence Volume demo8vm.yaml

```bash
kubectl --context=minikube delete -f demo5vm.yaml
kubectl --context=minikube get sc
kubectl --context=minikube -n kube-system get pod storage-provisioner

cat <<EOF | kubectl --context=minikube apply -f -
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: test-pvc
spec:
  storageClassName: standard
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: 1Gi
EOF

kubectl --context=minikube get pv,pvc

cat <<EOF | kubectl --context=minikube delete -f -
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: test-pvc
spec:
  storageClassName: standard
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: 1Gi
EOF

kubectl --context=minikube get pv,pvc
kubectl --context=minikube get sc
notepad pvcdemo8.yaml
  storageClassName: standard

kubectl --context=minikube apply -f pvcdemo8.yaml
kubectl --context=minikube get pv,pvc

kubectl --context=minikube apply -f demo8vm.yaml
kubectl --context=minikube get vm,vmi

virtctl --context=minikube console demo8vm
  free -h
  sudo lsblk
  sudo fdisk -l
```
