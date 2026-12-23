# TL-SG2005 Home Assistant 集成开发方案

## 1. 目标与架构

通过分析手机端 **TP-LINK 商云** App 的 HTTPS 请求，还原认证、设备发现、状态查询及（可选）端口控制接口，基于 Home Assistant 标准异步栈（`aiohttp` + `DataUpdateCoordinator`）封装为符合 HACS 规范的自定义集成 `tl_sg2005`。

```text
TP-LINK 商云 Cloud API
        │  (aiohttp 异步轮询，默认 30s)
        ▼
  TLSG2005Client (api.py)
        │  (异常分层: AuthError / ConnectionError / ApiError)
        ▼
  TLSG2005Coordinator (coordinator.py)
        │  (输出统一 SwitchState / PortState 数据模型)
        ├── binary_sensor: 设备在线、Port 1~5 Link 状态
        ├── sensor: 运行时长、Port 1~5 速率、RX/TX 字节数（及抓包发现的扩展字段）
        └── switch: Port 1~5 启停控制（若商云 API 支持）
```

## 2. 阶段规划

| 阶段 | 内容 | 产出 |
| :--- | :--- | :--- |
| **Phase 1：框架搭建** | Git 仓库、HACS 配置、HA 集成骨架与 ProxyPin 连通性验证 | 已完成 |
| **Phase 2：移动端抓包分析** | 通过 `proxypin_mobile` MCP 拉取流，定位域名、鉴权、签名/加密、核心接口 | API 协议文档（脱敏） |
| **Phase 3：API 客户端实现** | 在 `api.py` 实现登录/刷新 Token、设备列表、端口状态查询及可选控制接口 | 可独立测试的异步客户端 |
| **Phase 4：HA 实体与配置流完善** | 完善 `config_flow.py`（登录校验 + 自动选设备）、按实际字段扩展实体、中英文翻译 | 完整可用集成 |
| **Phase 5：验证与发布** | 单元测试 / 真机 HA 加载验证、清理敏感信息、提交推送至 GitHub | v0.1.0 |

## 3. 移动端抓包操作清单

为确保一次性抓全所需接口，请在手机上保持 ProxyPin 开启（已确认 `recording=true`、`sslInterception=true`），按顺序操作 **TP-LINK 商云** App：

1. **打开并刷新设备列表**（如果可以，先退出登录再重新登录一次，以便抓到完整登录与 Token 刷新流程）
2. **进入目标 `TL-SG2005` 设备详情页**，下拉刷新一次，停留几秒看是否有定时轮询请求
3. **点击查看端口状态 / 端口流量 / 速率信息**（如有「端口详情」「流量统计」「链路状态」页面，逐个点开刷新）
4. **（可选）测试一个无害的控制操作**，例如开关某个未接设备的端口，或切换 LED 指示灯，便于确定控制接口与参数
5. 完成后直接告诉我「**抓好了**」，我将立即通过 ProxyPin MCP 分析抓包数据。

> 提示：如果某台设备页面无法加载，可能是 App 启用了 SSL Pinning 或某些域名在黑名单中，到时候我们会在 MCP 里立刻看到现象并处理。

## 4. 安全与仓库规范

- 抓包原始文件、Cookie、Bearer Token、账号密码均不进入 Git（已配置 `.gitignore`）
- `scripts/proxypin_client.py` 仅通过环境变量 `PROXYPIN_URL` / `PROXYPIN_TOKEN` 读取连接信息
- 所有接口示例在写入文档前做脱敏处理
