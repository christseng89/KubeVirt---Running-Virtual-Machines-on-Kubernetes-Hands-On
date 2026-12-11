在 KubeVirt 中，增加網卡（Network Interface Card，NIC）的主要目的，是讓**同一台 VM 可以同時連接不同的網路，將不同用途的網路流量分開管理**。

您目前閱讀的 KubeVirt 官方文件 [Hotplug Network Interfaces](https://kubevirt.io/user-guide/network/hotplug/interfaces/?utm_source=chatgpt.com)，更進一步支援在 VM 運行期間增加或移除虛擬網卡，而不需要關閉 VM。

## **1. 單一網卡 vs. 多個網卡**

#### **單一網卡（Default Network）**

```mermaid
flowchart TD
    NET["Kubernetes Pod Network"]
    NET <--> NIC["eth0 - Default NIC"]

    subgraph VM["Virtual Machine"]
        NIC <--> APP["Application"]
        NIC <--> DB["Database"]
        NIC <--> MGMT["Management"]
    end
```
所有網路流量共用同一個網路介面。

#### **多個網卡（Multiple Networks）**

```mermaid
flowchart TD
    NET1["Pod Network<br/>10.244.0.0/16"]
    NET2["Database Network<br/>172.16.10.0/24"]
    NET3["Management Network<br/>192.168.1.0/24"]

    NET1 <--> NIC1
    NET2 <--> NIC2
    NET3 <--> NIC3

    subgraph VM["Virtual Machine"]
        NIC1["eth0"] <--> APP["Application"]
        NIC2["eth1"] <--> DB["Database"]
        NIC3["eth2"] <--> MGMT["Management"]
    end

    classDef app fill:#dbeafe,stroke:#2563eb,color:#1e40af
    classDef db fill:#dcfce7,stroke:#16a34a,color:#166534
    classDef mgmt fill:#fef3c7,stroke:#d97706,color:#92400e

    class NET1,NIC1,APP app
    class NET2,NIC2,DB db
    class NET3,NIC3,MGMT mgmt
```

不同網卡連接不同網段，配合路由、防火牆及存取控制實現網路隔離。IP 僅為示例。

## **2. 為什麼需要多個網卡？**

| 使用情境                | 目的                   |
| ------------------- | -------------------- |
| Application Network | 處理應用程式及使用者請求         |
| Database Network    | 隔離資料庫存取流量            |
| Management Network  | 專門提供 SSH、RDP 等管理服務   |
| Backup Network      | 避免大量備份流量影響業務網路       |
| Tenant Network      | 隔離不同租戶的網路            |
| Legacy Network      | 連接原有 VMware 或實體伺服器網路 |
| SR-IOV Network      | 提供高效能、低延遲的網路存取       |

## **3. 實例：Multi-Tenant Trade Finance SaaS**

以您正在研究的 KubeVirt 多租戶 SaaS 架構為例，可以讓每個 Tenant 的 Application VM 同時連接 Kubernetes Network 和自己的 Private Network。

共用 Kubernetes 基礎設施，但透過獨立網路及安全策略隔離各租戶的 Database 流量。

這樣就可以讓 Bank A 和 Bank B 共用 Kubernetes Cluster，但各自擁有獨立的 Application、Database 及 Private Network。

## **4. 為什麼需要 Hotplug（熱插拔）？**

假設一台 Trade Finance VM 正在 Production 運行，現在需要增加一個專用的 Backup Network。

不使用 Hotplug：

```mermaid
graph TD
 A[停止 VM] --> B[增加網卡]
 B --> C[重新啟動 VM]
 C --> D[恢復業務服務]
```

使用 Hotplug：

```mermaid
graph TD
 A[VM 持續運行] --> B[更新 VM Specification]
 B --> C[Multus 新增網路介面]
 C --> D[KubeVirt 掛載虛擬網卡]
 D --> E[設定 Backup Network]
 E --> F[開始備份]
```

主要優點是無須關閉 VM。實際上仍需要考慮 Guest OS 的 IP、路由設定，以及網路變更可能造成的短暫影響。

## **5. KubeVirt 如何實現？**

| Component                          | 功能                      |
| ---------------------------------- | ----------------------- |
| Default CNI                        | 提供預設 Kubernetes Network |
| Multus CNI                         | 支援附加多個網路                |
| NetworkAttachmentDefinition（NAD）   | 定義額外的網路                 |
| Multus Dynamic Networks Controller | 動態增加或移除 Pod 網路介面        |
| KubeVirt                           | 將網路介面提供給 VM             |
| Kube-OVN（選用）                       | 提供進階網路隔離、Subnet、VPC 等功能 |

根據目前的官方文件，若未部署 Multus 動態網路控制器等必要元件，也可以透過 Live Migration 實現特定網卡的熱插拔，但須符合遷移條件。

## **6. 是否一定需要多個網卡？**

**不一定。** 如果只是一般 Kubernetes Application 或簡單的 KubeVirt VM，單一網卡配合 Service、NetworkPolicy 及防火牆可能已經足夠。

但對於 VMware Migration、銀行系統、Multi-Tenant SaaS 或需要獨立管理及備份網路的企業環境，多網卡是一項很有價值的功能。

需要注意的是，**增加網卡不等於自動實現網路安全隔離**，仍然需要配合 CNI、Subnet、ACL、Routing 及 Firewall 等安全設計。

---
