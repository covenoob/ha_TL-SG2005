# ha_TL-SG2005

面向 Home Assistant 的 **TP-LINK TL-SG2005**（商云管理版）自定义集成。

> 当前状态：**v0.1.0 已在 Home Assistant 2026.11.1 实测可用（自动纳管项目下所有 TL-SG2005）。**

## 目录结构

```text
custom_components/tl_sg2005/
├── __init__.py          # 集成入口与 Coordinator 注册
├── api.py               # TP-LINK 商云异步 API 客户端
├── binary_sensor.py     # 设备在线、固件可升级、环路检测、端口 Link 状态
├── brand/
│   ├── icon.png         # 集成图标 (256x256)
│   └── icon@2x.png      # 集成高清图标 (512x512)
├── config_flow.py       # UI 配置流
├── const.py             # 常量与默认配置
├── coordinator.py       # DataUpdateCoordinator 定时轮询
├── entity.py            # 实体基类与 DeviceInfo
├── manifest.json        # Home Assistant 集成清单
├── sensor.py            # IP、管理 VLAN、端口速率、端口 ps 诊断计数
└── translations/
    └── zh-Hans.json     # 中文界面翻译
docs/
└── API_PROTOCOL.md      # TP-LINK 商云 API 协议分析（已脱敏）
scripts/
└── proxypin_client.py   # ProxyPin MCP 命令行辅助脚本
PLAN.md                  # 架构方案与开发记录
```

## 后续安装方式（HACS 自定义仓库）

1. 完成 API 适配并推送到 GitHub：`https://github.com/covenoob/ha_TL-SG2005`
2. 在 HACS 中添加自定义仓库，类别选择 `Integration`
3. 安装并重启 Home Assistant，在「设置 → 设备与服务」中添加 `TP-LINK TL-SG2005`
