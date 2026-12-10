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
virtctl --context=minikube create vm --name=demo4vm --user=fedora --password-file=./demo4password --volume-containerdisk=src:kubevirt/fedora-cloud-container-disk-demo | kubectl --context=minikube apply --dry-run=client -o yaml -f -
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
virtctl --context=minikube create instancetype --name=thinknyx.small --cpu=2 --memory=512Mi | kubectl --context=minikube apply --dry-run=client -o yaml -f -

virtctl --context=minikube create instancetype --name=thinknyx.small --cpu=2 --memory=512Mi | kubectl --context=minikube apply --dry-run=client -o yaml -f - > 05_instancetype.yaml

kubectl --context=minikube apply -f 05_instancetype.yaml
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
virtctl --context=minikube create preference --name=thinknyx.linux --cpu-topology=sockets | kubectl --context=minikube apply --dry-run=client -o yaml -f -

virtctl --context=minikube create preference --name=thinknyx.linux --cpu-topology=sockets | kubectl --context=minikube apply --dry-run=client -o yaml -f - > 05_preference.yaml

kubectl --context=minikube apply -f 05_preference.yaml
kubectl get virtualmachineclusterpreferences | grep thinknyx.linux

kubectl describe virtualmachineclusterpreferences thinknyx.linux
kubectl get virtualmachineclusterpreferences thinknyx.linux -o yaml
```

---
# Create a VM to use Custom instancetype and preference

```bash
virtctl create vm --help
virtctl create vm --name=demo5vm --password-file=./demo4password --instancetype=thinknyx.small --preference=thinknyx.linux --volume-containerdisk=src:kubevirt/fedora-cloud-container-disk-demo:latest | kubectl --context=minikube apply --dry-run=client -o yaml -f -

virtctl create vm --name=demo5vm --password-file=./demo4password --instancetype=thinknyx.small --preference=thinknyx.linux --volume-containerdisk=src:kubevirt/fedora-cloud-container-disk-demo:latest | kubectl --context=minikube apply -o yaml -f - > demo5vm.yaml

kubectl --context=minikube apply -f demo5vm.yaml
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
---

# KubeVirt: VirtualMachineInstanceReplicaSet (VMIRS) vs VirtualMachinePool (VMPool)

## 1. Overview

KubeVirt provides two mechanisms for managing multiple virtual machine instances:

- **VirtualMachineInstanceReplicaSet (VMIRS)**: Manages a specified number of VirtualMachineInstances (VMIs) directly.
- **VirtualMachinePool (VMPool)**: Manages a specified number of VirtualMachines (VMs), each of which creates and manages its own VMI.

The key difference is the management level:

- VMIRS manages VMI replicas.
- VirtualMachinePool manages VM replicas and their corresponding VMIs.

---

## 2. VirtualMachineInstanceReplicaSet (VMIRS)

VMIRS works similarly to a Kubernetes ReplicaSet. It maintains the desired number of VMIs based on a common VMI template.

### Key Characteristics

- **Interchangeable Replicas** - All replicas are created from the same VMI template and are generally treated as interchangeable instances.
- **Ephemeral or Configured Storage** - VMIs can use containerDisk, ephemeral storage, or configured persistent volumes. VMIRS does not automatically create an independent PVC for each replica.
- **No Per-Replica DataVolumeTemplates** - Unlike VirtualMachinePool, VMIRS does not provide automatic per-replica DataVolume/PVC provisioning.
- **Controller-Managed Lifecycle** - If a VMI is deleted or fails, the controller attempts to create a replacement to maintain the desired replica count.
- **No Independent VM Lifecycle** - VMIRS manages VMI replicas rather than individual VirtualMachine resources. It does not provide the same individual VM lifecycle management as a VM Pool.

### Storage Considerations

- containerDisk is suitable for immutable base images and temporary workloads.
- Ephemeral storage is suitable for workloads where local changes do not need to survive instance replacement.
- PVC volumes can also be configured in a VMI template.
- If multiple replicas reference the same PVC, storage access modes and backend capabilities must be considered. In particular, ReadWriteOnce (RWO) may prevent concurrent attachment from different nodes.
- VMIRS does not automatically provision a unique PVC for each replica.

### Typical Use Cases

- CI/CD and build runners
- Short-lived lab machines
- Stateless worker fleets
- Load and scale testing
- Disposable application instances

---

## 3. VirtualMachinePool (VMPool)

VirtualMachinePool works similarly to a Kubernetes Deployment at a conceptual level. It maintains a desired number of VirtualMachine resources, each with its own VirtualMachineInstance.

Unlike VMIRS, a VirtualMachinePool manages VMs rather than directly managing VMIs.

### Key Characteristics

- **Persistent Storage** - Each VM can have its own DataVolume and PVC through `dataVolumeTemplates`.
- **Unique Identity** - Each VM receives an individual name, such as `vm-pool-0`, `vm-pool-1`, and `vm-pool-2`.
- **Individual Configuration** - Each VM can use its own ConfigMaps and Secrets. Unique references can be generated using the pool's name-generation options.
- **Individual VM Resources** - Each replica is a separate VirtualMachine resource with its own VM specification.
- **Controller-Managed Replicas** - The pool controller attempts to maintain the desired number of ready VM replicas.
- **Independent Storage Lifecycle** - Each VM can have its own persistent disk, allowing its data to survive a VM restart or replacement, subject to the storage and deletion policies.

### Storage Considerations

Using `dataVolumeTemplates` within the VirtualMachinePool template creates unique DataVolumes for individual VMs.

For example:

| VM | DataVolume | PVC |
|---|---|---|
| vm-pool-0 | data-volume-0 | pvc-0 |
| vm-pool-1 | data-volume-1 | pvc-1 |
| vm-pool-2 | data-volume-2 | pvc-2 |

Each VM can therefore have its own persistent disk instead of sharing a single disk across all replicas.

### Lifecycle Considerations

- Each VM has its own VM resource and corresponding VMI.
- Stopping an individual VM does not automatically mean that the Pool will leave it stopped.
- The Pool Controller continuously reconciles the actual state against the desired number of ready replicas.
- If an individual VM is removed from pool management, it can be detached from the pool by removing its owner reference, subject to the appropriate management and selector considerations.
- A VirtualMachinePool is not a substitute for a complete StatefulSet or an independent VM management system.

### Typical Use Cases

- Groups of similar VMs requiring individual identities
- Application server fleets that maintain local persistent data
- Windows Server pools
- Virtual Desktop Infrastructure (VDI)
- Lab machines that students return to every week
- VM fleets requiring individual disk provisioning

---

## 4. VMIRS vs. VirtualMachinePool

| Comparison | VMIRS | VirtualMachinePool |
|---|---|---|
| Managed Resource | VMI | VM |
| Kubernetes Analogy | ReplicaSet | Deployment-like |
| Creates | VMI replicas | VM replicas, each creating a VMI |
| Replica Identity | Generally interchangeable | Individually named VMs |
| Persistent Storage | PVC can be configured, but no automatic per-replica provisioning | Supports per-VM DataVolume/PVC provisioning |
| DataVolumeTemplates | Not supported at the replica-set level | Supported in VM template |
| Individual VM Start/Stop | No independent VM resource lifecycle | Individual VM resources exist, but pool reconciliation applies |
| Storage Options | containerDisk, ephemeral, or configured PVC | PVC / DataVolume, including per-VM disks |
| Replica Management | Maintains desired VMI count | Attempts to maintain desired ready VM count |
| Best For | Disposable or interchangeable workloads | VM fleets requiring individual identity and persistent storage |

---

## 5. Architecture Comparison

### 5.1 VirtualMachineInstanceReplicaSet

VMIRS directly manages VMI replicas.

When a VMI is deleted, the controller attempts to create another VMI to maintain the desired replica count.

```mermaid
flowchart TB
    subgraph VMIRS["VirtualMachineInstanceReplicaSet"]
        direction TB

        R["VMIRS<br/>replicas: 3"]

        R --> V1["VMI 1"]
        R --> V2["VMI 2"]
        R --> V3["VMI 3"]

        V1 --> E1["Ephemeral"]
        V2 --> E2["Ephemeral"]
        V3 --> E3["Ephemeral"]
    end

    classDef replica fill:#30284d,stroke:#9274e8,color:#fff,stroke-width:1.5px
    classDef ephemeral fill:#303030,stroke:#777,color:#fff

    class R,V1,V2,V3 replica
    class E1,E2,E3 ephemeral
```

**Key Points:**

- VMIRS manages VMI resources directly.
- All replicas share the same template.
- Replicas are generally interchangeable.
- Ephemeral storage is suitable for disposable workloads.
- VMIRS does not automatically create a dedicated PVC for each replica.

Note: The diagram illustrates the common ephemeral-storage scenario. PVC volumes can also be configured separately.

### 5.2 VirtualMachinePool

VirtualMachinePool manages VM resources, with each VM creating its own VMI.

Each VM can have an independent persistent disk provisioned through DataVolumeTemplates.

```mermaid
flowchart TB
    subgraph VMP["VirtualMachinePool"]
        direction TB

        P["VirtualMachinePool<br/>replicas: 3"]

        P --> M1["VM-0"]
        P --> M2["VM-1"]
        P --> M3["VM-2"]

        M1 --> I1["VMI-0"]
        M2 --> I2["VMI-1"]
        M3 --> I3["VMI-2"]

        I1 --> PVC1[("PVC-0")]
        I2 --> PVC2[("PVC-1")]
        I3 --> PVC3[("PVC-2")]
    end

    classDef replica fill:#30284d,stroke:#9274e8,color:#fff,stroke-width:1.5px
    classDef pool fill:#45391c,stroke:#d5a72d,color:#fff,stroke-width:1.5px
    classDef storage fill:#173e35,stroke:#269e7b,color:#fff,stroke-width:1.5px

    class P,M1,M2,M3 pool
    class I1,I2,I3 replica
    class PVC1,PVC2,PVC3 storage
```

**Key Points:**

- The Pool manages individual VM resources.
- Each VM creates its own VMI.
- Each VM can have its own DataVolume and PVC.
- Persistent data can survive VM restarts and replacement, provided the PVC is retained.
- Individual VM lifecycle operations must be considered together with Pool reconciliation.

---

## 6. Kubernetes vs. KubeVirt Resource Mapping

The following diagram illustrates the conceptual relationship between Kubernetes workload controllers and KubeVirt workload controllers.

```mermaid
flowchart TB
    subgraph K8S["Kubernetes"]
        A["Kubernetes Workload Controllers"]

        A --> B["ReplicaSet"]
        A --> C["StatefulSet"]

        B --> D["Pods"]
        C --> E["Pods + PVC"]
    end

    subgraph KV["KubeVirt"]
        F["KubeVirt Workload Controllers"]

        F --> G["VMIRS"]
        F --> H["VirtualMachinePool"]

        G --> I["VMIs"]

        H --> J["VMs"]
        J --> K["VMIs + PVC"]
    end

    classDef k8s fill:#254b70,stroke:#5b9bd5,color:#fff
    classDef kv fill:#45391c,stroke:#d5a72d,color:#fff

    class A,B,C,D,E k8s
    class F,G,H,I,J,K kv
```

**Important:** These are conceptual analogies, not exact equivalents.

- VMIRS is similar to ReplicaSet because both maintain a desired number of interchangeable instances.
- VirtualMachinePool is conceptually closer to a Deployment-like VM fleet manager.
- VirtualMachinePool does not provide all StatefulSet guarantees.
- Neither controller automatically provides database replication, data synchronization, or application-level clustering.

---

## 7. Practical Application Scenarios

| Application | Recommended Resource | Reason |
|---|---|---|
| Stateless Web Server | VMIRS | Interchangeable VMI replicas |
| Stateless Application Server | VMIRS | Easy replacement and scaling |
| CI/CD Build Runner | VMIRS | Disposable execution environments |
| Temporary Testing Environment | VMIRS | Short-lived instances |
| Windows Server Fleet | VirtualMachinePool | Individual VM identity and storage |
| Virtual Desktop Infrastructure | VirtualMachinePool | Individual user VM resources and disks |
| Linux Application Servers with Local Data | VirtualMachinePool | Independent persistent storage |
| Tenant-specific Database Server | VirtualMachine | Dedicated lifecycle and storage management |
| Kubernetes Worker VM Fleet | VirtualMachinePool | Similar VM specifications with individual VM resources |

---

## 8. Multi-Tenant SaaS Architecture Recommendations

For a multi-tenant SaaS environment where each tenant may have its own VM infrastructure, Kubernetes, applications, and databases, the following architecture can be considered.

### Recommended Resource Allocation

| Component | Recommended Resource | Purpose |
|---|---|---|
| Tenant-specific VM | VirtualMachine | Dedicated VM lifecycle |
| Stateless VMI workloads | VMIRS | Interchangeable compute resources |
| Similar VM fleets | VirtualMachinePool | Manage groups of similar VMs |
| Persistent VM disks | PVC / DataVolume | Store VM operating system and application data |
| Tenant database | Dedicated VM or database service | Persistent tenant data |
| Tenant Kubernetes Worker Nodes | VirtualMachinePool | Provision similar worker VMs |

### Example Architecture

```mermaid
flowchart TB
    A["KubeVirt Cluster"]

    A --> B["Tenant A"]
    A --> C["Tenant B"]

    B --> D["Tenant A VM Pool"]
    B --> E["Tenant A Dedicated DB VM"]

    C --> F["Tenant B VM Pool"]
    C --> G["Tenant B Dedicated DB VM"]

    D --> H["Application VMs"]
    F --> I["Application VMs"]

    E --> J[("Tenant A DB PVC")]
    G --> K[("Tenant B DB PVC")]

    classDef tenant fill:#254b70,stroke:#5b9bd5,color:#fff
    classDef vm fill:#45391c,stroke:#d5a72d,color:#fff
    classDef storage fill:#173e35,stroke:#269e7b,color:#fff

    class B,C tenant
    class D,E,F,G,H,I vm
    class J,K storage
```

### Recommendations

1. Use VirtualMachinePool when multiple VMs share the same configuration but require individual identities and persistent disks.
2. Use standalone VirtualMachine resources when each tenant requires independent lifecycle management, especially for database servers.
3. Use VMIRS for disposable or interchangeable VMI workloads.
4. Use PVC and DataVolume to manage persistent VM disks.
5. Keep tenant data isolated through separate storage resources, namespaces, RBAC, network policies, and appropriate storage access controls.

A VirtualMachinePool does not automatically provide tenant isolation. Multi-tenant security must be designed at the Kubernetes, storage, network, and KubeVirt levels.

---

## 9. Environment Verification

Check whether the current Kubernetes cluster supports VirtualMachinePool.

### 9.1 Check API Resources

```bash
kubectl --context=minikube api-resources | grep -i pool
```

Expected resource:

```text
virtualmachinepools   vmpool,vmpools   pool.kubevirt.io
```

### 9.2 Check API Version

```bash
kubectl --context=minikube get crd virtualmachinepools.pool.kubevirt.io \
  -o jsonpath='{.spec.versions[*].name}'
```

The current KubeVirt API documentation includes:

```text
v1alpha1
v1beta1
```

The actual served and storage versions depend on the installed KubeVirt release.

### 9.3 Inspect VirtualMachinePool Schema

```bash
kubectl --context=minikube explain vmpool.spec \
  --api-version=pool.kubevirt.io/v1beta1
```

### 9.4 List VirtualMachinePools

```bash
kubectl --context=minikube get vmpool -A
```

### 9.5 Inspect VM and VMI Resources

```bash
kubectl --context=minikube get vm,vmi -A
```

---

## 10. Conclusion

The fundamental difference is the management level and lifecycle model.

- **VMIRS** manages interchangeable VMI replicas. It is suitable for disposable or stateless workloads, although persistent volumes can still be configured.
- **VirtualMachinePool** manages a fleet of individual VM resources. It supports per-VM persistent storage and individual VM identities, but its controller continues to reconcile the desired pool state.

For a multi-tenant SaaS environment, a combination of VirtualMachinePool, standalone VirtualMachine, VMIRS, and PVC/DataVolume provides flexibility to manage different VM workloads.

**The recommended design principle is:**

- VMIRS = Interchangeable Compute
- VirtualMachinePool = Managed VM Fleet
- VirtualMachine = Independent VM Lifecycle
- PVC / DataVolume = Persistent VM Storage

```text
VirtualMachinePool
  └─ VirtualMachine
       └─ VirtualMachineInstance (VMI)

VirtualMachineInstanceReplicaSet
  └─ VirtualMachineInstance (VMI)
```

---

## Hands on VMIRS

```bash
kubectl --context=minikube delete -f demo6vm.yaml
kubectl --context=minikube delete -f demo8vm.yaml
kubectl --context=minikube get vmirs

kubectl --context=minikube apply -f demo9vmirs.yaml

kubectl --context=minikube get vmi,vmirs
  # NAME                                                 AGE     PHASE     IP            NODENAME   READY
  # virtualmachineinstance.kubevirt.io/demo9vmirsqf884   7m19s   Running   10.244.0.67   minikube   True
  # virtualmachineinstance.kubevirt.io/demo9vmirsvbd8g   7m19s   Running   10.244.0.68   minikube   True
  # virtualmachineinstance.kubevirt.io/fedora-vm         4d2h    Running   10.244.0.53   minikube   True
  # virtualmachineinstance.kubevirt.io/testvm            4d2h    Running   10.244.0.54   minikube   True

  # NAME                                                      DESIRED   CURRENT   READY   AGE
  # virtualmachineinstancereplicaset.kubevirt.io/demo9vmirs   2         2         2       7m19s

virtctl --context=minikube console demo9vmirsqf884
  pwd
  whoami
  free -h
  exit

kubectl --context=minikube delete vmi demo9vmirsvbd8g
kubectl --context=minikube get vmi
  # NAME              AGE    PHASE     IP            NODENAME   READY
  # demo9vmirsckw7q   29s    Running   10.244.0.69   minikube   True
  # demo9vmirsqf884   10m    Running   10.244.0.67   minikube   True
  # fedora-vm         4d2h   Running   10.244.0.53   minikube   True
  # testvm            4d2h   Running   10.244.0.54   minikube   True

kubectl --context=minikube delete -f demo9vmirs.yaml
```

---
# Hands on Virtual Machine Pool

```bash
kubectl --context=minikube apply -f demo10vmp.yaml
kubectl --context=minikube get vm,vmi,vmpool
  # NAME                                     AGE     STATUS    READY
  # virtualmachine.kubevirt.io/demo10vmp-0   61s     Running   True
  # virtualmachine.kubevirt.io/demo10vmp-1   61s     Running   True
  # virtualmachine.kubevirt.io/fedora-vm     5d22h   Running   True
  # virtualmachine.kubevirt.io/testvm        5d23h   Running   True

  # NAME                                                 AGE    PHASE     IP            NODENAME   READY
  # virtualmachineinstance.kubevirt.io/demo10vmp-0       61s    Running   10.244.0.70   minikube   True
  # virtualmachineinstance.kubevirt.io/demo10vmp-1       61s    Running   10.244.0.71   minikube   True
  # virtualmachineinstance.kubevirt.io/demo9vmirsckw7q   7m4s   Running   10.244.0.69   minikube   True
  # virtualmachineinstance.kubevirt.io/demo9vmirsqf884   17m    Running   10.244.0.67   minikube   True
  # virtualmachineinstance.kubevirt.io/fedora-vm         4d2h   Running   10.244.0.53   minikube   True
  # virtualmachineinstance.kubevirt.io/testvm            4d2h   Running   10.244.0.54   minikube   True

  # NAME                                            DESIRED   CURRENT   READY   AGE
  # virtualmachinepool.pool.kubevirt.io/demo10vmp   2         2         2       62s

virtctl --context=minikube stop demo10vmp-1
kubectl --context=minikube get vm
  # NAME          AGE     STATUS    READY
  # demo10vmp-0   8m51s   Running   True
  # demo10vmp-1   37m     Stopped   False
kubectl --context=minikube get vmi
  # NAME          AGE     PHASE     IP            NODENAME   READY
  # demo10vmp-0   9m27s   Running   10.244.0.73   minikube   True

kubectl get vmpool
  # NAME        DESIRED   CURRENT   READY   AGE
  # demo10vmp   2         2         1       51m

virtctl --context=minikube console demo10vmp-0
  free -h
  pwd
  vi test
  exit

```
---
# Containerized Data Importer (CDI) - Persistence Root Disk

- <https://kubevirt.io/user-guide/storage/containerized_data_importer/>

## ** 1. What is Containerized Data Importer (CDI)?**

**Containerized Data Importer（CDI）是 KubeVirt
的一個儲存管理擴充元件，主要負責將 VM Disk Image 匯入、複製或上傳至
Kubernetes Persistent Volume Claim（PVC）。**

簡單來說：

-   **CDI**：負責將資料放進持久化儲存。
-   **DataVolume（DV）**：定義資料從哪裡來，以及要放到哪個儲存空間。
-   **PVC**：向 Kubernetes 申請持久化儲存空間。
-   **PV**：代表實際提供儲存的 Volume。
-   **StorageClass**：決定使用哪一種 Storage Provider 及配置方式。
-   **KubeVirt VM**：使用 PVC 作為 VM 的 Virtual Disk。

CDI 本身不是 Storage，也不是 Database，更不是 Backup System。

它的核心功能是：**負責將 VM Disk Image 匯入、複製或上傳至 PVC，供 KubeVirt VM 使用持久化磁碟。讓 KubeVirt VM
使用持久化磁碟。** 

## ** 2. CDI、DataVolume、PVC、PV 的關係**

這是最重要的概念。

| Component                       | Function / Description                                      | 負責甚麼？                      |
| ------------------------------- | ----------------------------------------------------------- | -------------------------- |
| **CDI Controller**              | Import / Upload / Clone                                     | 執行 VM Disk Image 匯入、上傳及複製  |
| **DataVolume (DV)**             | Declarative Disk Provisioning and Population                | 描述及追蹤磁碟資料填充流程              |
| **PVC (PersistentVolumeClaim)** | Requests Persistent Storage                                 | 向 Kubernetes 申請持久化儲存空間     |
| **PV (PersistentVolume)**       | Actual Provisioned Storage                                  | 對應實際提供的儲存資源                |
| **StorageClass**                | Storage Provisioning Configuration                          | 定義儲存配置方式及 Storage Provider |
| **Storage Backend**             | Ceph / Longhorn / NFS / Cloud Block Storage / Local Storage | 真正保存 VM Disk 資料            |

**Data Flow:**

```text
CDI Controller
      |
      v
DataVolume (DV)
      |
      v
PVC (PersistentVolumeClaim)
      |
      v
PV (PersistentVolume)
      |
      v
Storage Backend
(Ceph / Longhorn / NFS / etc.)
```

**重點：** CDI 負責資料匯入與磁碟配置流程；真正保存 VM Disk 資料的是 Storage Backend。

注意：PV 不一定是另一份實體磁碟，而是 Kubernetes 對底層儲存資源的表示。

## ** 3. How CDI keeps persistent data**

這是你問題的核心。

假設你建立一台 Fedora VM，安裝了 Application，並在 VM 裡面寫入資料。

資料流如下：

``` mermaid
flowchart TB
    A["Fedora QCOW2 Image"]
    B["CDI Import"]
    C["DataVolume"]
    D["PVC"]
    E["PV"]
    F[("Persistent Storage")]
    G["KubeVirt VM"]
    H["VMI / Guest OS"]
    I["Application Data"]

    A --> B --> C --> D --> E --> F
    F --> G
    G --> H --> I
    I --> F
```

實際上 VM 啟動時，KubeVirt 會將 PVC 對應的磁碟掛載給 VM 使用。

Guest OS 讀寫磁碟時，資料會透過 VM 的虛擬磁碟及 Kubernetes Storage，寫入
PVC 背後的持久化儲存。

### **情境 A：VM Stop**

Data Preserved

``` text
VM Running
    |
    | Write Data
    v
PVC / PV
    |
    v
Persistent Storage

---

VM Stop
    |
    v
VMI Terminated
    |
    v
PVC / PV remains
```

VM 停止後，VMI 結束，但只要 PVC 沒有被刪除，資料仍然保留。

### **情境 B：VM Restart**

Data Preserved

``` text
VM Stop
   |
   v
VM Start
   |
   v
New VMI
   |
   v
Attach Existing PVC
   |
   v
Boot Existing OS Disk
   |
   v
Previous Data Available
```

VM 重新啟動後，會重新使用原本的 PVC，因此 Guest OS
裡面的檔案、安裝的軟體及資料庫檔案都可以保留。

### **情境 C：VM 被刪除**

Depends on Storage Lifecycle

這裡必須特別小心：

**刪除 VM 不代表 PVC 一定會保留。**

例如：

-   如果 VM 使用獨立建立的 PVC，並且沒有被其他清理機制刪除，PVC
    可以繼續存在。
-   如果 VM 使用 `dataVolumeTemplates`，DataVolume 與 VM 之間可能存在
    Owner Reference；刪除 VM 時可能連帶刪除 DataVolume 和 PVC。
-   PV 的 `reclaimPolicy` 會影響 PVC 刪除後底層儲存資源的處理，但不應把
    `Retain` 當成完整備份。

因此，Production 必須明確設計 VM、DataVolume、PVC
的生命週期及資料保留政策。

---

# Install CDI

```bash
export TAG=$(curl -fsS -o /dev/null -w '%{redirect_url}' https://github.com/kubevirt/containerized-data-importer/releases/latest)
export VERSION=${TAG##*/}

echo $VERSION

# Install CDI Operator
kubectl --context=minikube apply -f https://github.com/kubevirt/containerized-data-importer/releases/download/$VERSION/cdi-operator.yaml

# Wait for CDI CRD to be established
kubectl --context=minikube wait --for=condition=Established crd/cdis.cdi.kubevirt.io --timeout=120s

# Create CDI Custom Resource
kubectl --context=minikube apply -f https://github.com/kubevirt/containerized-data-importer/releases/download/$VERSION/cdi-cr.yaml

# Verify CDI Installation
kubectl --context=minikube get cdi
kubectl --context=minikube get pods -n cdi
kubectl --context=minikube get storageprofile
kubectl --context=minikube wait --for=condition=Available cdi/cdi --timeout=300s

kubectl --context=minikube get crd | grep cdi

```
# Hands on CDI 

## Create DV

- <https://kubevirt.io/cdi-api-reference/>
- <https://cloud-images.ubuntu.com/minimal/releases/noble/release/>
  - URL: https://cloud-images.ubuntu.com/minimal/releases/noble/release/ubuntu-24.04-minimal-cloudimg-amd64.img

```bash
kubectl --context=minikube delete -f demo10vmp.yaml
kubectl --context=minikube apply -f demo11dv.yaml
kubectl --context=minikube get dv,pv,pvc
```

> In KubeVirt's Containerized Data Importer (CDI), the binding annotation is cdi.kubevirt.io/storage.bind.immediate.requested: "true". In case of needed

## Create a CDI VM

```bash
kubectl --context=minikube apply -f demo11vm.yaml
kubectl --context=minikube get vm,vmi
virtctl --context=minikube console demo11vm # ubuntu/fedora
  sudo apt update -y
  sudo apt upgrade -y
  sudo apt autoremove -y
  exit

virtctl --context=minikube stop demo11vm
kubectl --context=minikube get vm

virtctl --context=minikube start demo11vm
virtctl --context=minikube console demo11vm # ubuntu/fedora
  sudo apt update -y

```

---

## SSH access for `demo11vm`

Your current VM already has the public key installed. **Go straight to step 2.** Step 1 is for a fresh setup.

### 1. Install the public key once

In **Git Bash**, create the key only if it doesn’t already exist:

```bash
if [ ! -f ~/.ssh/demo11vm_ed25519 ]; then
  ssh-keygen -t ed25519 -f ~/.ssh/demo11vm_ed25519
fi
cat ~/.ssh/demo11vm_ed25519.pub
  # ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIFLANAG8oh7GS5bghQIMUNeBiEkT2+PW+IkFCb6uMrVa chris@Windows11-Chris
```

Copy the entire public key line, then open the serial console:

```bash
virtctl --context=minikube -n default console demo11vm
```

Log in as `ubuntu` with the console password `fedora`. **Inside the VM**, replace the placeholder with the copied line and run:

```bash
install -d -m 700 ~/.ssh
printf '\n%s\n' 'ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIFLANAG8oh7GS5bghQIMUNeBiEkT2+PW+IkFCb6uMrVa' >> ~/.ssh/authorized_keys
chmod 600 ~/.ssh/authorized_keys
cat ~/.ssh/authorized_keys
exit

```

### 2.1 Start the tunnel and connect
**Git Bash, Terminal 1.** Leave this running:

```bash
virtctl --context=minikube -n default port-forward vmi/demo11vm 2222:22
```

**Git Bash, Terminal 2.** Connect with the matching private key:

```bash
ssh -i ~/.ssh/demo11vm_ed25519 -o IdentitiesOnly=yes -p 2222 ubuntu@127.0.0.1
  cat ~/.ssh/authorized_keys
  free -h
  exit

```

### 2.2. virtctl ssh way

```bash
export PATH="/c/Windows/System32/OpenSSH:$PATH"
MSYS2_ARG_CONV_EXCL='*' virtctl.exe --context=minikube -n default ssh   -i "$(cygpath -w ~/.ssh/demo11vm_ed25519)"   --local-ssh-opts='-o IdentitiesOnly=yes'   --local-ssh-opts='-o HostKeyAlias=[127.0.0.1]:2222'   --local-ssh-opts='-o StrictHostKeyChecking=yes'   ubuntu@vmi/demo11vm

  df -h
    # Filesystem      Size  Used Avail Use% Mounted on
    # /dev/root       8.7G  828M  7.9G  10% /
    # tmpfs           217M     0  217M   0% /dev/shm
    # tmpfs            87M  700K   87M   1% /run
    # tmpfs           5.0M     0  5.0M   0% /run/lock
    # /dev/vda16      881M  107M  712M  14% /boot
    # /dev/vda15      105M  6.2M   99M   6% /boot/efi
    # tmpfs            44M  8.0K   44M   1% /run/user/1000

  sudo fdisk -l    
    # Disk /dev/vda: 10 GiB, 10737418240 bytes, 20971520 sectors
    # Units: sectors of 1 * 512 = 512 bytes
    # Sector size (logical/physical): 512 bytes / 512 bytes
    # I/O size (minimum/optimal): 512 bytes / 512 bytes
    # Disklabel type: gpt
    # Disk identifier: 07B6B6E7-5B43-442F-B6D5-4FEF8B548B5D

    # Device       Start      End  Sectors  Size Type
    # /dev/vda1  2099200 20971486 18872287    9G Linux filesystem
    # /dev/vda14    2048    10239     8192    4M BIOS boot
    # /dev/vda15   10240   227327   217088  106M EFI System
    # /dev/vda16  227328  2097152  1869825  913M Linux extended boot

```

---
# Install WEB Server

```bash
sudo apt install apache2 -y
sudo systemctl status apache2
exit

```

```bash
virtctl --context=minikube expose vm demo11vm --port=80 --target-port=80 --name=demo11vmsvc --type=NodePort
kubectl --context=minikube get vm,vmi,svc
minikube -p minikube service demo11vmsvc -n default --url
  # http://127.0.0.1:51082
```

---
# Creating and allocating persistent root disk using virtctl CLI

## Create dv - demo12dv

```bash
curl -fLO 'https://cloud-images.ubuntu.com/minimal/releases/noble/release/ubuntu-24.04-minimal-cloudimg-amd64.img'
ls *.img -l | grep ubuntu

kubectl get svc -n cdi
  # NAME                     TYPE        CLUSTER-IP       EXTERNAL-IP   PORT(S)    AGE
  # cdi-api                  ClusterIP   10.99.168.223    <none>        443/TCP    6d23h
  # cdi-prometheus-metrics   ClusterIP   10.108.125.220   <none>        8443/TCP   6d23h
  # cdi-uploadproxy          ClusterIP   10.107.178.203   <none>        443/TCP    6d23h

# Terminal 1
kubectl --context=minikube -n cdi port-forward svc/cdi-uploadproxy 8443:443

# Terminal 2
pwd
  # /c/Users/chris.EXIMBILLS
virtctl --context=minikube image-upload dv demo12dv --size=10Gi --image-path=/c/Users/chris.EXIMBILLS/ubuntu-24.04-minimal-cloudimg-amd64.img  --storage-class=standard --uploadproxy-url=https://127.0.0.1:8443 --insecure

kubectl --context=minikube get dv | grep demo12dv
kubectl --context=minikube get pv,pvc | grep demo12dv
```

## Create VM demo12vm

```bash
# virtctl --context=minikube create vm --name demo12vm --memory=512Mi --volume-pvc=src:demo12dv | kubectl --context=minikube apply -f -
# virtctl --context=minikube create vm --name demo12vm --memory=512Mi --volume-pvc=src:demo12dv | kubectl patch --local -f - --type=merge -o yaml -p '{"spec":{"template":{"spec":{"domain":{"devices":{"disks":[{"name":"demo12dv","disk":{"bus":"virtio"}}]}}}}}}' | kubectl --context=minikube -n default apply -f -

# virtctl --context=minikube create vm --name demo12vm --memory=512Mi --preference=linux --volume-pvc=src:demo12dv --password=fedora | kubectl --context=minikube -n default apply -f -

password_file=$(mktemp)
read -rsp 'Console password: ' vm_password
printf '\n'
printf '%s' "$vm_password" > "$password_file"
unset vm_password

virtctl --context=minikube create vm \
  --name demo12vm \
  --memory=512Mi \
  --preference=linux \
  --volume-pvc=src:demo12dv \
  --user=ubuntu \
  --password-file="$(cygpath -w "$password_file")" |
  kubectl --context=minikube apply -f -

rm -f "$password_file"

kubectl --context=minikube get vm,vmi | grep demo12vm

virtctl --context=minikube console demo12vm
```
