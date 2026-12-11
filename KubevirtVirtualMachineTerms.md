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
kubectl patch vm fedora-vm --type merge -p '{"spec":{"runStrategy":"Halted"}}'
```

**3. Manual Start**

```
kubectl patch vm fedora-vm --type merge -p '{"spec":{"runStrategy":"RerunOnFailure"}}'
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
kubectl --context=minikube get crd | grep instancetype.kubevirt
# virtualmachineclusterinstancetypes.instancetype.kubevirt.io   2026-12-03T11:15:05Z
# virtualmachineclusterpreferences.instancetype.kubevirt.io     2026-12-03T11:15:05Z
# virtualmachineinstancetypes.instancetype.kubevirt.io          2026-12-03T11:15:05Z
# virtualmachinepreferences.instancetype.kubevirt.io            2026-12-03T11:15:05Z

kubectl --context=minikube get virtualmachineclusterinstancetypes
kubectl --context=minikube get virtualmachineclusterinstancetypes cx1.2xlarge -o yaml

virtctl --context=minikube create instancetype --help
virtctl --context=minikube create instancetype --name=thinknyx.small --cpu=2 --memory=512Mi | kubectl --context=minikube apply --dry-run=client -o yaml -f -

virtctl --context=minikube create instancetype --name=thinknyx.small --cpu=2 --memory=512Mi | kubectl --context=minikube apply --dry-run=client -o yaml -f - > 05_instancetype.yaml

kubectl --context=minikube apply -f 05_instancetype.yaml
kubectl --context=minikube get virtualmachineclusterinstancetypes | grep thinknyx.small

kubectl --context=minikube describe virtualmachineclusterinstancetypes thinknyx.small
kubectl --context=minikube get virtualmachineclusterinstancetypes thinknyx.small -o yaml
```

---

## Custom Preference

```bash
kubectl --context=minikube get crd | grep instancetype.kubevirt
# virtualmachineclusterinstancetypes.instancetype.kubevirt.io   2026-12-03T11:15:05Z
# virtualmachineclusterpreferences.instancetype.kubevirt.io     2026-12-03T11:15:05Z
# virtualmachineinstancetypes.instancetype.kubevirt.io          2026-12-03T11:15:05Z
# virtualmachinepreferences.instancetype.kubevirt.io            2026-12-03T11:15:05Z

kubectl --context=minikube get virtualmachineclusterpreferences
kubectl --context=minikube get virtualmachineclusterpreferences centos.stream10 -o yaml
kubectl --context=minikube get virtualmachineclusterpreferences linux -o yaml
kubectl --context=minikube get virtualmachineclusterpreferences windows.11 -o yaml

virtctl --context=minikube create preference --help
virtctl --context=minikube create preference --name=thinknyx.linux --cpu-topology=sockets | kubectl --context=minikube apply --dry-run=client -o yaml -f -

virtctl --context=minikube create preference --name=thinknyx.linux --cpu-topology=sockets | kubectl --context=minikube apply --dry-run=client -o yaml -f - > 05_preference.yaml

kubectl --context=minikube apply -f 05_preference.yaml
kubectl --context=minikube get virtualmachineclusterpreferences | grep thinknyx.linux

kubectl --context=minikube describe virtualmachineclusterpreferences thinknyx.linux
kubectl --context=minikube get virtualmachineclusterpreferences thinknyx.linux -o yaml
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

kubectl --context=minikube create svc nodeport demo6vmsvc --node-port=31000 --tcp=22:22 --dry-run=client -o yaml > demo6vmsvc.yaml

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

virtctl --context=minikube console demo6vm
  ip -br addr
  ip route
  nmcli device status
  sudo ss -lntp '( sport = :22 )'
  sudo ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub

```

```bash
ssh-keygen -R vm.demo6vm.default
ssh -o 'ProxyCommand=virtctl --context=minikube port-forward --stdio=true vm/demo6vm 22' fedora@vm.demo6vm.default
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
virtctl --context=minikube restart demo6vm
virtctl --context=minikube console demo6vm
# cannot login now ...

ssh-keygen -R vm.demo6vm.default
ssh -i "$env:USERPROFILE\.ssh\id_rsa" -o IdentitiesOnly=yes -o StrictHostKeyChecking=ask -o 'ProxyCommand=virtctl --context=minikube port-forward --stdio=true vm/demo6vm 22' user1@vm.demo6vm.default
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

kubectl --context=minikube get vmpool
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
virtctl --context=minikube console demo11vm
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
virtctl --context=minikube port-forward vmi/demo11vm 2222:22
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
MSYS2_ARG_CONV_EXCL='*' virtctl.exe --context=minikube ssh   -i "$(cygpath -w ~/.ssh/demo11vm_ed25519)"   --local-ssh-opts='-o IdentitiesOnly=yes'   --local-ssh-opts='-o HostKeyAlias=[127.0.0.1]:2222'   --local-ssh-opts='-o StrictHostKeyChecking=yes'   ubuntu@vmi/demo11vm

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
minikube -p minikube service demo11vmsvc --url
  # http://127.0.0.1:51082
```

---
# Creating and allocating persistent root disk using virtctl CLI

## Create dv - demo12dv

```bash
curl -fLO 'https://cloud-images.ubuntu.com/minimal/releases/noble/release/ubuntu-24.04-minimal-cloudimg-amd64.img'
ls *.img -l | grep ubuntu

kubectl --context=minikube get svc -n cdi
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

---
# Feature Gates

- <https://kubevirt.io/user-guide/cluster_admin/activating_feature_gates/>
- <https://github.com/kubevirt/kubevirt/blob/main/pkg/virt-config/featuregate/active.go>
- Snapshot => https://kubevirt.io/user-guide/storage/snapshot_restore_api/#snapshot-feature-gate

---

# VM Snapshot

- <https://kubevirt.io/user-guide/storage/snapshot_restore_api/#snapshot-a-virtualmachine>

```bash
kubectl --context=minikube create -f - <<'EOF'
apiVersion: snapshot.kubevirt.io/v1beta1
kind: VirtualMachineSnapshot
metadata:
  name: demo11vm-snap1
spec:
  source:
    apiGroup: kubevirt.io
    kind: VirtualMachine
    name: demo11vm
EOF

kubectl --context=minikube wait vmsnapshot/demo11vm-snap1 --for=condition=Ready --timeout=5m
kubectl --context=minikube get vmsnapshot

kubectl --context=minikube get vmsnapshot demo11vm-snap1 -o jsonpath='{.status.snapshotVolumes.includedVolumes}{"\n"}'
```
---

# Restore VM Snapshot

- <https://kubevirt.io/user-guide/storage/snapshot_restore_api/#restoring-a-virtualmachine>

```bash
# 確認快照就緒，並停止 VM
kubectl --context=minikube wait vmsnapshot/demo11vm-snap1 --for=condition=Ready --timeout=2m
virtctl --context=minikube stop demo11vm 
kubectl --context=minikube wait --for=delete vmi/demo11vm --timeout=5m

# 建立還原資源，等待完成後啟動 VM
kubectl --context=minikube create -f - <<'EOF'
apiVersion: snapshot.kubevirt.io/v1beta1
kind: VirtualMachineRestore
metadata:
  name: demo11vm-restore1
spec:
  target:
    apiGroup: kubevirt.io
    kind: VirtualMachine
    name: demo11vm
  virtualMachineSnapshotName: demo11vm-snap1
EOF

kubectl --context=minikube wait vmrestore/demo11vm-restore1 --for=condition=Ready --timeout=10m 
virtctl --context=minikube start demo11vm
kubectl --context=minikube get vm
kubectl --context=minikube get vmrestore
```
---
# Live HotPlug（即時熱插拔）

- Hotplug Volume 
  - <https://kubevirt.io/user-guide/storage/hotplug_volumes/>
- Hotplug Network Interface 
  - <https://kubevirt.io/user-guide/network/hotplug/interfaces/>
  - <https://kubevirt.io/user-guide/network/hotplug/nad_reference/>

**Live HotPlug（即時熱插拔）**是在 KubeVirt VM 持續運行時新增或移除裝置，無需重啟客體作業系統。

| 裝置 | 什麼時候用 | 怎麼確認成功 |
|---|---|---|
| **磁碟（Disk）** | 新增資料碟、掛載備份磁碟，或暫時提供額外儲存空間 | 在客體執行 `lsblk`，確認磁碟在掛接後出現、卸除後消失 |
| **網卡（NIC）** | 把 VM 接到第二個網段，例如備份網路或隔離的測試網路 | 在客體執行 `ip -br link`，確認介面出現。若要驗證連線，再測試能否連到次要網路上的主機 |


## 1. 測試磁碟熱插拔

單節點 Minikube 就能測試。讓 `demo11vm` 保持運行，確認叢集已啟用該版本所需的磁碟熱插拔功能，並能透過預設 StorageClass 建立 PVC。[KubeVirt 磁碟熱插拔文件](https://kubevirt.io/user-guide/storage/hotplug_volumes/)

### 1.1 Add 磁碟熱插拔 Volume
```bash
kubectl --context=minikube apply -f - <<'EOF'
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: demo11-hotplug
spec:
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: 1Gi
EOF

kubectl --context=minikube get pvc

virtctl --context=minikube addvolume demo11vm --volume-name=demo11-hotplug --serial=demo11-hotplug
kubectl --context=minikube get vmi demo11vm -o 'custom-columns=NAME:.metadata.name,VOLUME:.status.volumeStatus[*].name,PHASE:.status.volumeStatus[*].phase,TARGET:.status.volumeStatus[*].target'
  # NAME       VOLUME                                      PHASE            TARGET
  # demo11vm   containerinitdisk,demo11-hotplug,rootdisk   AttachedToNode   vdb,,vda
```
### 1.2 Remove 磁碟熱插拔 Volume

在客體 Linux 執行 `lsblk -o NAME,SIZE,SERIAL,MOUNTPOINT`，確認序號 `demo11-hotplug` 出現。如果有掛載磁碟，先在客體卸載，再從 Bash 執行下列指令。最後再跑一次 `lsblk` 確認磁碟消失。

```bash
virtctl --context=minikube removevolume demo11vm --volume-name=demo11-hotplug
kubectl --context=minikube get vmi demo11vm -o 'custom-columns=NAME:.metadata.name,VOLUME:.status.volumeStatus[*].name,PHASE:.status.volumeStatus[*].phase,TARGET:.status.volumeStatus[*].target'
```

### 1.3 Virtctl

```bash
virtctl --help | grep volu
  # addvolume         add a volume to a running VM
  # removevolume      remove a volume from a running VM
```
---

## 2. 測試網卡熱插拔

### 2.1 安裝並確認multus元件

```bash
kubectl --context=minikube apply -f https://raw.githubusercontent.com/k8snetworkplumbingwg/multus-cni/master/deployments/multus-daemonset-thick.yml
kubectl --context=minikube apply -f https://raw.githubusercontent.com/k8snetworkplumbingwg/multus-dynamic-networks-controller/main/manifests/dynamic-networks-controller.yaml

kubectl --context=minikube wait --for=condition=Established --timeout=60s crd/network-attachment-definitions.k8s.cni.cncf.io
kubectl --context=minikube get daemonsets -A | grep -Ei 'multus|dynamic-networks'

```
### 2.2 建立測試用的次要網路

```bash
kubectl --context=minikube apply -f - <<'EOF'
apiVersion: k8s.cni.cncf.io/v1
kind: NetworkAttachmentDefinition
metadata:
  name: demo11-secondary
spec:
  config: '{"cniVersion":"0.3.1","type":"bridge","bridge":"br-demo11"}'
EOF

kubectl --context=minikube get network-attachment-definitions demo11-secondary
  # NAME               AGE
  # demo11-secondary   29s

kubectl --context=minikube -n kube-system rollout status daemonset/kube-multus-ds --timeout=30m 
kubectl --context=minikube -n kube-system rollout status daemonset/dynamic-networks-controller-ds --timeout=30m  
```

### 2.3 重啟測試 VM 並記下初始網卡

```bash
kubectl --context=minikube get daemonsets -A | grep -Ei 'multus|dynamic-networks'
  # kube-system    dynamic-networks-controller-ds   1         1         0       1            0           6m59s
  # kube-system    kube-multus-ds                   1         1         0       1            0           7m

virtctl --context=minikube console demo11vm  
  ip -br link
    # lo               UNKNOWN        00:00:00:00:00:00 <LOOPBACK,UP,LOWER_UP>
    # enp1s0           UP             3e:eb:21:da:79:4e <BROADCAST,MULTICAST,UP,LOWER_UP>

virtctl --context=minikube restart demo11vm
kubectl --context=minikube get vmi demo11vm -w

```

### 2.4 用 Bash 掛接 demo11-secondary

```bash
(
  set -e
  k=(kubectl --context=minikube )

  vm=$(kubectl --context=minikube get vm demo11vm -o json)
  vmi=$(kubectl --context=minikube get vmi demo11vm -o json)

  patch=$(jq -n --argjson vm "$vm" --argjson vmi "$vmi" '
    def add_hotplug($entry):
      map(select(.name != $entry.name)) + [$entry];

    $vm.spec.template.spec as $spec
    | $vmi.spec as $live
    | {
        spec: {template: {spec: {
          domain: {devices: {interfaces: (
            ($spec.domain.devices.interfaces // $live.domain.devices.interfaces)
            | add_hotplug({name: "hotplug-net", model: "virtio", bridge: {}})
          )}},
          networks: (
            ($spec.networks // $live.networks)
            | add_hotplug({name: "hotplug-net", multus: {networkName: "demo11-secondary"}})
          )
        }}}
      }
  ')

  kubectl --context=minikube patch vm demo11vm --type=merge --patch "$patch"
)
```

### 2.5 確認網卡熱插成功

```bash
kubectl --context=minikube get vmi demo11vm -o jsonpath='{.status.interfaces}{"\n"}'
virtctl --context=minikube console demo11vm
  ip -br link
  sudo ip link set dev enp2s0 up
  ip -br link show enp2s0
    # lo               UNKNOWN        00:00:00:00:00:00 <LOOPBACK,UP,LOWER_UP>
    # enp1s0           UP             76:28:32:1e:96:21 <BROADCAST,MULTICAST,UP,LOWER_UP>
    # enp2s0           UP             ba:25:28:c0:9a:78 <BROADCAST,MULTICAST,UP,LOWER_UP>

```

### 2.6 熱拔除測試網卡

在 Git Bash 用 `kubectl patch` 將 `demo11vm` 的 `hotplug-net` 設成 `state: absent`。以下指令需要 `jq`，會依名稱找出網卡，並在套用前確認該位置仍是 `hotplug-net`。保留對應的 `demo11-secondary` 網路設定。[KubeVirt 網卡熱拔除文件](https://kubevirt.io/user-guide/network/hotplug/interfaces/#removing-an-interface-from-a-running-vm)

```bash
(
  set -e
  k=(kubectl --context=minikube )

  patch=$(kubectl --context=minikube get vm demo11vm -o json | jq -ce '
    .spec.template.spec.domain.devices.interfaces
    | map(.name) | index("hotplug-net")
    | if . == null then error("找不到 hotplug-net") else . end
    | "/spec/template/spec/domain/devices/interfaces/\(.)" as $path
    | [
        {op: "test", path: ($path + "/name"), value: "hotplug-net"},
        {op: "add", path: ($path + "/state"), value: "absent"}
      ]
  ')

  kubectl --context=minikube patch vm demo11vm --type=json --patch "$patch"
)
```

接著登入客體確認：

```bash
virtctl --context=minikube console demo11vm
  ip -br link
    # lo               UNKNOWN        00:00:00:00:00:00 <LOOPBACK,UP,LOWER_UP>
    # enp1s0           UP             76:28:32:1e:96:21 <BROADCAST,MULTICAST,UP,LOWER_UP>
```

在客體內執行 `ip -br link`。如果 `enp2s0` 消失，原本的 `enp1s0` 仍在，而且 VM 持續運行，就代表**熱拔除成功**。單純在客體把 `enp2s0` 設為 `DOWN` 時，該介面仍會出現在清單中。

---

# **Live Migration（即時遷移）

> 要測試完整流程，至少需要兩個 Node，且目標 Node 必須能存取 VM 的磁碟。

- 把正在執行的 KubeVirt 虛擬機從一個 Kubernetes 節點移到另一個節點。客體作業系統和應用程式在遷移期間繼續運作，切換時可能有短暫延遲。[KubeVirt 即時遷移文件](https://kubevirt.io/user-guide/operations/live_migration/)
- 什麼時候用 => 適合在節點維護、升級或調整負載時使用，例如在重開節點前先把 VM 移走。若原節點已經故障，則需要透過故障復原機制在其他節點重啟 VM。

### 用 Bash 測試 `demo11vm`

先確認 VM 正在執行，且叢集有另一個可排程的節點。你的 VM 使用 `demo11dv` PVC 作為根磁碟。在一般的共用儲存遷移中，這個 PVC 需要支援 `ReadWriteMany`（RWX）。[KubeVirt 遷移條件](https://kubevirt.io/user-guide/operations/live_migration/#limitations)

```bash
kubectl --context=minikube get nodes
kubectl --context=minikube get pvc demo11dv
kubectl --context=minikube get vmi demo11vm -o wide

kubectl --context=minikube wait vmi/demo11vm --for=condition=LiveMigratable --timeout=30s
virtctl --context=minikube migrate demo11vm
```

遷移開始後，觀察 VM 所在節點和遷移狀態。

```bash
kubectl --context=minikube get vmi demo11vm -o wide --watch
```

看到 `NODE` 換成另一個節點後，按 `Ctrl+C`，再確認這次遷移的結果。

```bash
kubectl --context=minikube get vmi demo11vm -o jsonpath='{.status.migrationState}{"\n"}'
```

成功時，`sourceNode` 和 `targetNode` 應不同，且 `completed` 應為 `true`、`failed` 不應為 `true`。

---
# Readiness & Liveness Probes for VMs

- <https://kubevirt.io/user-guide/user_workloads/liveness_and_readiness_probes/>

> 要檢查的是 **VM 裡的客體作業系統是否有回應**，請用 `guestAgentPing`。選用這種探針時，必須在 VM 裡安裝並啟動 `qemu-guest-agent`。

- **Readiness Probe**：Guest Agent 能回應時，VMI 可被標記為就緒；探針失敗會讓 VMI 變成未就緒。
- **Liveness Probe**：Guest Agent 連續無法回應並達到失敗門檻時，KubeVirt 會終止目前的 VMI。你的 `demo11vm` 使用 `runStrategy: Always`，因此會重新啟動。

> 如果你只想確認 **VMI 是否處於 `Running` 狀態**，用 `kubectl get vmi demo11vm` 即可，這項狀態查詢不需要 Guest Agent。

在 `demo11vm` 的 VM 範本加入兩個 `guestAgentPing` 探針，檢查客體內的 **QEMU Guest Agent 是否有回應**。這個設定不需要應用程式端點。

### 1. 確認 Guest Agent 已連線

在 Git Bash 執行：

```bash
kubectl --context=minikube wait vmi/demo11vm --for=condition=AgentConnected --timeout=60s
```

如果逾時，先登入 Fedora 客體，安裝並啟動 Agent，再回到 Git Bash 重跑檢查。

```bash
vertctl --context-minikube console demo11vm
  sudo apt-get update -y
  sudo apt-get install qemu-guest-agent -y

  sudo systemctl start qemu-guest-agent
  sudo systemctl status qemu-guest-agent
  sudo systemctl is-active qemu-guest-agent
    # active
```

### 2.1 用 `kubectl patch` 加入readinessProbe探針

```bash
kubectl --context=minikube patch vm demo11vm --type=json --patch '[
  {
    "op": "add",
    "path": "/spec/template/spec/readinessProbe",
    "value": {
      "guestAgentPing": {},
      "initialDelaySeconds": 15,
      "periodSeconds": 10,
      "timeoutSeconds": 5,
      "failureThreshold": 3
    }
  }
]'


kubectl --context=minikube wait vmi/demo11vm --for=condition=AgentConnected --timeout=60s 
kubectl --context=minikube wait vmi/demo11vm --for=condition=Ready --timeout=60s
```

這組範例設定讓 Readiness 較早開始檢查，並給 Liveness 較長的啟動寬限期。若已有探針，這個 patch 會替換原設定。

### 2.2 重啟 VM 並驗證

重啟會短暫中斷 VM，讓新 VMI 採用探針設定。

```bash
virtctl --context=minikube restart demo11vm
kubectl --context=minikube get vmi demo11vm --watch
```

等新 VMI 顯示 `Running`、`READY=True`，按 `Ctrl+C`，再確認兩個探針都出現在新 VMI：

# 3 用 `kubectl patch` 加入livenessProbe探針

```bash
kubectl --context=minikube patch vm demo11vm --type=json  --patch='[{"op":"add","path":"/spec/template/spec/livenessProbe","value":{"guestAgentPing":{},"initialDelaySeconds":120,"periodSeconds":10,"timeoutSeconds":5,"failureThreshold":6}}]'

kubectl --context=minikube wait vmi/demo11vm --for=condition=AgentConnected --timeout=60s
kubectl --context=minikube wait vmi/demo11vm --for=condition=Ready --timeout=60s

virtctl --context=minikube restart demo11vm
kubectl --context=minikube get vmi demo11vm --watch
```

# 4 Verify readinessProbe and livenessProbe
```bash
kubectl --context=minikube get vmi demo11vm -o jsonpath='{.spec.readinessProbe}{"\n"}{.spec.livenessProbe}{"\n"}'
  # {"failureThreshold":3,"guestAgentPing":{},"initialDelaySeconds":15,"periodSeconds":10,"successThreshold":1,"timeoutSeconds":5}
  # {"failureThreshold":6,"guestAgentPing":{},"initialDelaySeconds":120,"periodSeconds":10,"successThreshold":1,"timeoutSeconds":5}

kubectl --context=minikube wait vmi/demo11vm --for=condition=Ready --timeout=60s
  # virtualmachineinstance.kubevirt.io/demo11vm condition met
```

`READY=True` 表示就緒檢查已通過。Liveness 持續失敗達到門檻時，KubeVirt 會終止該 VMI，而 `demo11vm` 的 `runStrategy: Always` 會讓 VM 再次啟動。

---

# Disk Expansion

- <https://kubevirt.io/user-guide/storage/disks_and_volumes/#disk-expansion>

# KubeVirt 磁碟擴容（Disk Expansion）學習筆記

## 1. 概述（Overview）

KubeVirt Disk Expansion 的目的是增加 Virtual
Machine（VM）可使用的磁碟容量。

整個流程分為兩個主要部分：

1.  **基礎儲存與虛擬磁碟擴容（Infrastructure / Virtual Disk
    Expansion）：** 增加 PVC 的儲存需求容量，再由 KubeVirt
    偵測容量變更並擴大虛擬磁碟。
2.  **Guest OS 擴容（Guest OS Expansion）：** 在 VM 內部延伸
    Partition（磁碟分割區）並調整
    Filesystem（檔案系統），讓作業系統真正使用新增的空間。

> **重要：** PVC 和 Virtual Disk 容量增加後，不代表 Guest OS 內部的
> Partition 和 Filesystem 也已自動擴大。這是兩個不同的階段。

------------------------------------------------------------------------

## 2. KubeVirt 磁碟擴容的運作方式

以下流程圖呈現磁碟擴容的主要步驟。

``` mermaid
flowchart LR
    A["VM 正在運行<br/>磁碟維持目前容量"]
    B["增加 PVC 儲存需求容量"]
    C["PVC 完成擴容"]
    D["KubeVirt 偵測到<br/>容量變更"]
    E["KubeVirt 通知 VM<br/>底層磁碟容量已增加"]
    F["擴大 Disk Image<br/>（Filesystem PVC）"]
    G["預留檔案系統<br/>所需的額外空間"]

    A --> B --> C --> D --> E --> F --> G
```

### 逐步說明（Step-by-step）

1.  **VM 正在運行（VM Running）**
    -   VM 使用由 PVC 提供儲存空間的 Virtual Disk。
    -   PVC 目前具有既定的儲存容量。
2.  **增加 PVC 的儲存需求（Increase PVC Request）**
    -   提高 PVC 所要求的儲存容量。
    -   Kubernetes 依照 StorageClass 及底層 Storage Provisioner
        的支援能力執行 Volume Expansion。
3.  **PVC 完成擴容（PVC Expanded）**
    -   PVC 反映增加後的儲存容量。
4.  **KubeVirt 偵測容量變更（KubeVirt Detects Size Change）**
    -   KubeVirt 偵測底層 Volume 的容量已增加。
    -   KubeVirt 通知 VM，底層磁碟容量已經變更。
5.  **擴大 Disk Image（Disk Image Expansion）**
    -   如果磁碟是由 **Filesystem PVC** 提供，KubeVirt 會擴大 Disk Image
        檔案，以使用新增的空間。
    -   KubeVirt 會預留一部分空間供底層檔案系統使用。

### Filesystem PVC 與 Filesystem Overhead

當使用 Filesystem PVC 時，Virtual Disk Image 是一個儲存在 PVC
檔案系統中的檔案。

因此，Disk Image 不能使用 PVC
的全部容量，必須保留部分空間給底層檔案系統使用，以避免檔案系統本身沒有足夠的可用空間。

預留的實際容量取決於相關設定；原始示意圖並沒有指定固定的百分比。

------------------------------------------------------------------------

## 3. VM 內部仍需要執行的操作（What You Still Need to Do Inside the VM）

KubeVirt 擴大 Virtual Disk 後，Guest OS 仍需要延伸 Partition，並調整
Filesystem，才能使用新增的磁碟空間。

``` mermaid
flowchart TD
    A["KubeVirt 擴大 Virtual Disk"]
    B["Guest OS 偵測到磁碟容量增加"]
    C{"Guest OS 作業系統"}

    A --> B --> C

    C -->|"Linux"| L1["延伸 Partition"]
    L1 --> L2["調整 Filesystem 容量"]
    L2 --> L3["Linux 可以使用新增空間"]

    C -->|"Windows"| W1["延伸 Partition"]
    W1 --> W2["延伸 Volume / Filesystem"]
    W2 --> W3["Windows 可以使用新增空間"]
```

### 3.1 Linux 操作範例

原始示意圖提供以下指令：

``` bash
# 延伸 /dev/vda 上的第 1 個 Partition
sudo growpart /dev/vda 1

# 調整該 Partition 上的 Filesystem 容量
sudo resize2fs /dev/vda1
```

**指令說明**

  -------------------------------------------------------------------------
  指令                                用途
  ----------------------------------- -------------------------------------
  `growpart /dev/vda 1`               延伸 `/dev/vda` 上的第 1 個
                                      Partition，使其使用新增的磁碟空間。

  `resize2fs /dev/vda1`               調整 ext2/ext3/ext4 Filesystem
                                      的容量，以使用 Partition
                                      中可用的空間。
  -------------------------------------------------------------------------

**注意事項：**

以上指令是假設磁碟名稱為 `/dev/vda`、Partition 為 `/dev/vda1`，且使用
ext 系列 Filesystem。

實際操作前，必須先確認 VM 的磁碟名稱、Partition 編號及 Filesystem
類型。其他 Filesystem 必須使用相應的擴容工具。

### 3.2 Windows 操作範例

對於 Windows VM，即使 KubeVirt 已經擴大 Virtual Disk，新增的容量也不代表
Windows 可以立即使用。

需要在 Windows Guest OS 內執行以下操作：

1.  開啟 **Disk Management（磁碟管理）**。
2.  確認磁碟已顯示增加後的容量。
3.  找出新增的 Unallocated Space（未配置空間）。
4.  對需要擴大的 Partition / Volume 執行 Extend Volume。
5.  確認 Windows 顯示的 Volume 容量已增加。

``` mermaid
flowchart TD
    A["KubeVirt 擴大 Virtual Disk"]
    B["Windows 偵測到較大的磁碟"]
    C["開啟 Disk Management"]
    D["確認 Unallocated Space"]
    E["執行 Extend Volume"]
    F["確認新的 Volume 容量"]

    A --> B --> C --> D --> E --> F
```

------------------------------------------------------------------------

## 4. 磁碟擴容的必要條件（Requirements）

原始資料指出兩項主要要求。

``` mermaid
flowchart TD
    A["開始執行 Disk Expansion"]
    B{"StorageClass 是否支援<br/>Volume Expansion？"}
    C{"VM Disk 是否由<br/>PVC 提供儲存？"}
    D["StorageClass 必須設定<br/>allowVolumeExpansion: true"]
    E["VM Disk 必須由 PVC 提供"]
    F["符合必要條件<br/>可以進行擴容"]
    X["不符合條件<br/>無法依照此擴容流程執行"]

    A --> B
    B -->|"否"| X
    B -->|"是"| C
    C -->|"否"| X
    C -->|"是"| F

    D -.-> B
    E -.-> C
```

### 條件一：StorageClass 必須支援 Volume Expansion

StorageClass 必須設定：

``` yaml
allowVolumeExpansion: true
```

設定範例：

``` yaml
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: expandable-storage
provisioner: example.csi.driver
allowVolumeExpansion: true
```

> `example.csi.driver` 是示意用的 Provisioner 名稱。實際使用時，應替換成
> Kubernetes Cluster 中已配置的 CSI Driver。

### 條件二：VM Disk 必須由 PVC 提供儲存

VM 的 Disk 必須使用 PersistentVolumeClaim（PVC）作為儲存來源。

概念架構如下：

``` mermaid
flowchart TD
    VM["KubeVirt VirtualMachine"]
    VMI["VirtualMachineInstance"]
    DISK["Virtual Disk"]
    PVC["PersistentVolumeClaim"]
    PV["PersistentVolume"]
    STORAGE["底層 Storage"]

    VM --> VMI
    VMI --> DISK
    DISK --> PVC
    PVC --> PV
    PV --> STORAGE
```

PVC 提供持久性儲存容量，也是執行此類擴容操作的重要基礎。

------------------------------------------------------------------------

## 5. 完整端到端擴容流程（End-to-End Expansion Workflow）

以下流程整合必要條件、PVC 擴容、KubeVirt Virtual Disk 擴容，以及 Guest
OS 內部的操作。

``` mermaid
flowchart TD
    START(["開始 Disk Expansion"])
    R1{"StorageClass 是否設定<br/>allowVolumeExpansion: true？"}
    R2{"VM Disk 是否由<br/>PVC 提供儲存？"}
    STOP(["停止：不符合必要條件"])

    PVC["增加 PVC 儲存需求容量"]
    EXPAND["Kubernetes 擴大 PVC"]
    DETECT["KubeVirt 偵測容量變更"]
    DISK["KubeVirt 擴大 Virtual Disk"]
    FS["Filesystem PVC？<br/>擴大 Disk Image 並預留 Overhead"]
    GUEST["Guest OS 偵測到較大的磁碟"]
    OS{"Guest OS 類型"}

    LINUX["Linux：<br/>growpart + Filesystem Resize"]
    WINDOWS["Windows：<br/>Extend Partition / Volume"]
    VERIFY["確認 Partition 與 Filesystem 容量"]
    DONE(["新增磁碟空間可以使用"])

    START --> R1
    R1 -->|"否"| STOP
    R1 -->|"是"| R2
    R2 -->|"否"| STOP
    R2 -->|"是"| PVC
    PVC --> EXPAND --> DETECT --> DISK --> FS
    FS --> GUEST --> OS
    OS -->|"Linux"| LINUX
    OS -->|"Windows"| WINDOWS
    LINUX --> VERIFY
    WINDOWS --> VERIFY
    VERIFY --> DONE
```

------------------------------------------------------------------------

## 6. 各層的責任（Responsibility by Layer）

  --------------------------------------------------------------------------------------
  Layer                   Component               負責工作
  ----------------------- ----------------------- --------------------------------------
  Storage Configuration   StorageClass            透過 `allowVolumeExpansion: true` 允許
                                                  Volume Expansion。

  Persistent Storage      PVC / PV                提供擴大後的持久性儲存容量。

  Virtualization          KubeVirt                偵測容量變更並擴大 Virtual Disk。對於
                                                  Filesystem PVC，擴大 Disk Image
                                                  檔案，同時預留底層檔案系統所需空間。

  Guest Operating System  Linux / Windows         延伸 Partition，並調整 Filesystem
                                                  容量。
  --------------------------------------------------------------------------------------

------------------------------------------------------------------------

## 7. 重點整理（Key Takeaways）

1.  **先擴大 PVC。** 必須先增加底層 Persistent Storage 的容量。
2.  **KubeVirt 負責 Virtual Disk Expansion。** KubeVirt 偵測 Volume
    容量增加；如果磁碟由 Filesystem PVC 提供，則會擴大 Disk Image 檔案。
3.  **必須預留 Filesystem Overhead。** Disk Image 不應使用 PVC
    檔案系統的全部空間。
4.  **Guest OS 仍需要執行擴容操作。** Linux 或 Windows 必須延伸
    Partition 並調整 Filesystem，應用程式才能使用新增容量。
5.  **確認擴容必要條件。** StorageClass 必須支援 Volume Expansion，而且
    VM Disk 必須由 PVC 提供儲存。

### 最重要的觀念

**PVC Expansion → KubeVirt Virtual Disk Expansion → Guest OS Partition /
Filesystem Expansion**

這是三個不同的階段。完成其中一個階段，不代表後續階段也已經完成。

## Wrapping Up
- Risize the PVC, KubeVirt detects and propagates the change
- Extend the filesystem inside the VM
- No downtime, no complex steps

---

# Hands on Disk Expansion

> 用 Minikube 的 **CSI HostPath driver** 建立一個允許擴容的 StorageClass，讓 `demo13vm` 掛上一顆 **1 GiB 的測試資料碟**，再把同一個 PVC 擴到 **2 GiB**。PV 會由 CSI driver 自動建立。這個測試不需要碰 `demo11vm` 的根磁碟。

- [Minikube CSI HostPath 文件](https://minikube.sigs.k8s.io/docs/tutorials/volume_snapshots_and_csi/) · 
- [Kubernetes PVC 擴容文件](https://kubernetes.io/docs/concepts/storage/persistent-volumes/#expanding-persistent-volumes-claims)

### 1. 啟用 CSI driver 並建立 StorageClass

在 Git Bash 執行：

```bash
minikube -p minikube addons enable csi-hostpath-driver

kubectl --context=minikube get csidriver hostpath.csi.k8s.io
kubectl --context=minikube -n kube-system get pods | grep -i hostpath
```

等 CSI Pod 就緒後，建立測試用 StorageClass 和 PVC：

```bash
kubectl --context=minikube apply -f - <<'EOF'
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: csi-expand-sc
provisioner: hostpath.csi.k8s.io
allowVolumeExpansion: true
volumeBindingMode: WaitForFirstConsumer
---
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: demo13-pvc
spec:
  storageClassName: csi-expand-sc
  accessModes:
    - ReadWriteOnce
  volumeMode: Block
  resources:
    requests:
      storage: 1Gi
EOF
```

這裡用 `Block` 資料碟，讓你直接在客體確認磁碟容量變化，無需先處理分割區或檔案系統。

### 2. 建立 `demo13vm` 並記錄初始磁碟大小

用 CirrOS 啟動測試 VM，並把 `demo13-pvc` 掛成第二顆磁碟：

```bash
kubectl --context=minikube apply -f - <<'EOF'
apiVersion: kubevirt.io/v1
kind: VirtualMachine
metadata:
  name: demo13vm
spec:
  runStrategy: Always
  template:
    spec:
      domain:
        resources:
          requests:
            memory: 512Mi
        devices:
          disks:
            - name: boot
              bootOrder: 1
              disk:
                bus: virtio
            - name: data
              disk:
                bus: virtio
      volumes:
        - name: boot
          containerDisk:
            image: quay.io/kubevirt/cirros-container-disk-demo:latest
        - name: data
          persistentVolumeClaim:
            claimName: demo13-pvc
EOF

kubectl --context=minikube get pvc demo13-pvc -w
```

PVC 顯示 `Bound` 後按 `Ctrl+C`。`VOLUME` 欄位就是自動建立的 PV。登入 VM 後執行 `cat /proc/partitions`，記下第二顆磁碟的大小，通常是 `vdb`。

```bash
virtctl --context=minikube console demo13vm
  # login as 'cirros' user. default password: 'gocubsgo'. use 'sudo' for root.
```

### 3. 將同一個 PVC 從 1 GiB 擴到 2 GiB

按 `Ctrl+]` 回到 Git Bash，保持 VM 運行：

```bash
kubectl --context=minikube patch pvc demo13-pvc --type=merge --patch '{"spec":{"resources":{"requests":{"storage":"2Gi"}}}}'
kubectl --context=minikube wait pvc/demo13-pvc --for=jsonpath='{.status.capacity.storage}'=2Gi --timeout=5m

pv=$(kubectl --context=minikube get pvc demo13-pvc -o jsonpath='{.spec.volumeName}')
kubectl --context=minikube get pvc demo13-pvc
kubectl --context=minikube get pv "$pv"
```

再回到客體執行 `cat /proc/partitions`。**同一個 PVC 和 PV 都顯示 `2Gi`，而且客體在未重啟的情況下看到第二顆磁碟變大**，才算通過線上擴容測試。[KubeVirt 磁碟擴容文件](https://kubevirt.io/user-guide/storage/disks_and_volumes/#disk-expansion)

```text
cat /proc/partitions
major minor  #blocks  name

   1        0      65536 ram0
   1        1      65536 ram1
   1        2      65536 ram2
   1        3      65536 ram3
   1        4      65536 ram4
   1        5      65536 ram5
   1        6      65536 ram6
   1        7      65536 ram7
   1        8      65536 ram8
   1        9      65536 ram9
   1       10      65536 ram10
   1       11      65536 ram11
   1       12      65536 ram12
   1       13      65536 ram13
   1       14      65536 ram14
   1       15      65536 ram15
 253        0      45056 vda
 253        1      35823 vda1
 253       15       8192 vda15
 253       16    1048576 vdb
$ [  179.623661] random: nonblocking pool is initialized
[  290.345218] virtio_blk virtio4: new size: 2097152 512-byte logical blocks (1.07 GB/1.00 GiB)

```

- **PVC 容量一直停在 `1Gi`**：執行 `kubectl --context=minikube describe pvc demo13-pvc` 查看 `Events`。Minikube addon 的驅動設定會因版本而異。如果事件指出驅動未啟用擴容，要檢查 `csi-resizer` 和驅動的 `--enable-volume-expansion` 設定。單靠 StorageClass 的欄位無法啟用驅動功能。[Minikube addon 擴容議題](https://github.com/kubernetes/minikube/issues/19999)
- **PVC 已是 `2Gi`，客體仍看到 `1Gi`**：CSI 擴容已完成。先確認你目前的 KubeVirt 版本是否需要啟用 `ExpandDisks`。如果重啟後才看到 `2Gi`，這次驗證的是離線擴容。[KubeVirt 功能開關文件](https://kubevirt.io/user-guide/cluster_admin/activating_feature_gates/)

---
