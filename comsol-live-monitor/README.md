# COMSOL Live Monitor

COMSOL Multiphysics 仿真后台求解全流程实时监控与诊断套件。

## 目录结构

```text
comsol-live-monitor/
├── SKILL.md                          # 技能主指令与全流程规范
├── README.md                         # 本说明文件
├── scripts/
│   ├── comsol_live_monitor.py        # 实时监控器（解析 BDF、残差、内存并生成看板/图表）
│   ├── Start-ComsolMonitored.ps1     # PowerShell 一键后台启动器
│   └── requirements-monitor.txt      # Python 依赖清单
├── templates/
│   └── run_template.py               # 求解 Worker 脚本模板（带质量门质检与快照保存）
└── references/
    ├── live-solve-monitoring.md      # 监控器详细设计与数据契约规范
    └── solve-acceptance-gates.md     # 稳态/瞬态物理推进验收门槛与分解台账
```

## 快速使用

1. 参考 `templates/run_template.py` 编写求解 Worker 脚本并后台启动。
2. 使用 `scripts/comsol_live_monitor.py watch` 挂载实时监控。
3. 打开 `solver_dashboard.html` 查看实时进度、残差对数曲线与步长演化。
