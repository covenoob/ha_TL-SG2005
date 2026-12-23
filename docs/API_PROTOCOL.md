# TP-LINK 商云 (TL-SG2005) API 协议分析（已脱敏）

通过 ProxyPin 抓取 iOS 端「TP-LINK 商云」App（`X-Terminal-Version: 8.4.5`）得到。

## 1. 基础信息

- **Base URL**: `https://smbcloud.tp-link.com.cn`
- **认证方式**: Cookie Session（登录后由服务端 `Set-Cookie` 下发，后续请求携带 Cookie）
- **通用请求头**:
  - `Content-Type: application/json;charset=UTF-8`
  - `Accept: application/json,text/plain`
  - `User-Agent: SMBApp_iOS`
  - `X-Terminal-Version: 8.4.5`
  - `Referer: https://smbcloud.tp-link.com.cn`
- **响应格式**: `{"error_code": 0, "result": ...}`（`error_code == 0` 表示成功）

## 2. 认证与发现接口

### 2.1 登录
- `POST /tums/account/v4/app/login`
- 请求体:
  ```json
  {
    "username": "<REDACTED>",
    "password": "<REDACTED>",
    "terminalUUID": "<UUID>",
    "appType": "SMBApp_iOS"
  }
  ```
- 响应体: `{"result": {"statusCode": 0, "message": "Normal.", "bindMobile": true, "accountType": 0}, "error_code": 0}`
- 说明：密码直接以 JSON 明文在 HTTPS 通道内传输，无需额外哈希或签名；响应通过 `Set-Cookie` 建立会话。

### 2.2 获取企业列表
- `POST /tums/resource/v2/getEnterpriseList`
- 请求体: `{}`
- 响应关键字段: `result[].enterpriseId`、`result[].enterpriseName`

### 2.3 获取项目列表
- `POST /tums/resource/v2/getAllProjectInfo`
- 请求体:
  ```json
  {
    "limit": 20,
    "sort": [{"topTime": "desc"}, {"createTime": "desc"}],
    "filterAnd": {
      "devMainTypeFilter": ["switch"],
      "devAuthList": [0, 1, 100],
      "enterpriseId": "<ENTERPRISE_ID>"
    },
    "start": 0
  }
  ```
- 响应关键字段: `result.list[].projectId`、`result.list[].projectName`

### 2.4 切换当前项目
- `POST /tums/resource/v2/setCurrentProject`
- 请求体: `{"projectId": "<PROJECT_ID>"}`

### 2.5 获取交换机设备列表
- `POST /tums/deviceManager/v2/getNmsDeviceWithRadioList`
- 请求体: `{"filterAnd": {"projectId": "<PROJECT_ID>"}, "start": 0, "limit": 50}`
- 响应关键字段（`result.list[]`）:
  - `deviceIndex`: 设备 ID
  - `deviceName`: 设备名称（如 `TL-SG2005-Example`）
  - `deviceType`: `SMARTSWITCH`
  - `deviceModel`: `TL-SG2005`
  - `deviceMac`: MAC 地址
  - `deviceIp`: 局域网 IP
  - `firmwareVer` / `hardwareVer`: 固件/硬件版本
  - `status`: `1` 在线
  - `upgradable`: 是否可升级固件

## 3. 状态与端口监控接口

### 3.1 获取设备详情
- `POST /tums/deviceManager/v2/getNmsDeviceDetails`
- 请求体: `{"projectId": "<PROJECT_ID>", "devId": "<DEVICE_INDEX>"}`

### 3.2 批量获取拓扑与所有端口链路/速率（推荐主轮询接口）
- `POST /tums/topo/v1/getPortInfo`
- 请求体: `{"projectId": "<PROJECT_ID>"}`
- 响应关键字段（一次返回项目下**所有交换机所有端口**）:
  ```json
  {
    "result": {
      "devicePortInfoList": [
        {
          "deviceIndex": "<DEVICE_INDEX>",
          "portInfo": [
            {
              "port": "1",
              "linkStatus": "on",
              "speed": "1000M",
              "portPos": "0,0",
              "portType": "copper",
              "portMedia": "RJ45"
            }
          ]
        }
      ]
    },
    "error_code": 0
  }
  ```

### 3.3 拓扑关系
- `POST /tums/topo/v3/getTopology`
- 请求体: `{"projectId": "<PROJECT_ID>"}`
- 返回 `devList`、`edgeList`（交换机互联关系）、`vlanList`。

### 3.4 端口备注信息
- `POST /tums/devConfig/v1/getPortInfoList`
- 请求体: `{"projectId": "<PROJECT_ID>", "deviceIndex": "<DEVICE_INDEX>", "portIdList": [1, 2, 3, 4, 5]}`

## 4. 设备指令透传接口 (SLP JSON-RPC)

- `POST /tums/devConfig/v1/passthroughWithTimeout`
- 通用请求体:
  ```json
  {
    "projectId": "<PROJECT_ID>",
    "devId": "<DEVICE_INDEX>",
    "param": { ... },
    "timeout": 10000
  }
  ```
- 已捕获的只读指令：

| 功能 | `param` | 响应示例（`result.responseData`） |
| :--- | :--- | :--- |
| 端口计数/状态表 `ps` | `{"method":"get","port":{"table":"ps","para":{"start":0,"end":10}}}` | `port.ps: [{"ps_1":"1,0,1"}, ...]`（两次采样 `1,0,1` → `1,2,3`） |
| 端口 VLAN/速率位图 `pv` | `{"method":"get","port":{"table":"pv"}}` | `port.pv: [{"pv_1":"0,0;98777"}, ...]` |
| 端口流控/隔离 `pl` | `{"method":"get","port":{"table":"pl","para":{"start":0,"end":10}}}` | `port.pl: [{"pl_1":"1;1;0;0;0;0;0;400256"}, ...]` |
| 环路检测全局开关 | `{"method":"get","network":{"name":"loopback_global"}}` | `network.loopback_global.enable: "off"` |
| VLAN 模式 | `{"method":"get","vlan":{"name":"vlan_mode"}}` | `vlan.vlan_mode.mode: "802.1q_vlan"` |
| 802.1Q VLAN 表 | `{"method":"get","vlan":{"table":"q","para":{"start":0,"end":32}}}` | `vlan.q: [{"q_1":"Default;1;27;0"}, ...]` |
| 管理 VLAN | `{"method":"get","vlan":{"name":"manage_vlan"}}` | `vlan.manage_vlan.vid: "1"` |
| 链路聚合 LAG 表 | `{"method":"get","lag":{"table":"lag","para":{"start":0,"end":8}}}` | `lag.lag: [{"lag_1":"1;0"}]` |

## 5. 待补充抓包（可选）

目前尚未捕获到以下控制/统计接口，若后续需要可扩展抓包：
1. **端口开关/禁用、速率强制、VLAN 修改**（`method: "set"` 透传包）
2. **重启设备 / LED 指示灯控制**
3. **`ps` 表第 2、3 个数值的精确含义确认**（对比 App 页面上显示的收/发包数或收/发字节数或速率）
