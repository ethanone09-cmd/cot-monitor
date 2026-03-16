# COT Monitor — 多产品 1H + 5M 实时结构监控系统

## 系统目标

持续运行的实时监控程序，同时监控多个交易产品的 1H 和 5M K线结构。

功能：
- 拉取 iTick K线数据
- ZigZag (左2右2) 识别摆动点，标注 HH/HL/LH/LL
- 识别 COT (Change of Trend) 突破（只认收盘，不认影线）
- 1H 定主方向（含 failed COT 过滤 + LH/HL 恢复机制）
- 5M 同方向 COT 触发 WATCH 状态（5M 最新 COT 必须是同方向）
- 状态变化时 Slack Webhook 推送
- 每轮扫描后推送汇总消息

不负责：自动下单、挂单、持仓管理、止损止盈、出场逻辑

## 快速开始

```bash
pip install -r requirements.txt
cp .env.example .env
# 编辑 .env 填入真实 token 和 webhook url
python main.py
```

## 项目结构

```
cot_monitor/
├── main.py              # 入口 + 5M对齐调度
├── config.yaml          # 产品列表 & 参数配置
├── requirements.txt     # 依赖
├── .env.example         # 环境变量模板
├── README.md            # 说明文档
├── data_fetcher.py      # iTick API 数据拉取 + 翻页
├── zigzag.py            # ZigZag 左2右2 + HH/HL/LH/LL 标签
├── cot_detector.py      # COT 检测 + failed COT 过滤 + LH/HL 恢复
├── strategy.py          # 1H方向判定 + 5M触发 + 状态计算
├── notifier.py          # Slack Webhook 推送
└── utils.py             # 配置加载 + 辅助函数
```

## 核心策略规则

### 总原则
- 1H 定方向，5M 做触发
- 只认结构，只认收盘突破，不认影线刺穿
- 不使用未来数据，不提前确认未完成结构点
- 同周期只保留最新信号

### ZigZag 规则
- 摆动高点：当前 K 线 high >= 左2右2 high
- 摆动低点：当前 K 线 low <= 左2右2 low
- 结构确认天然滞后2根K线

### 结构标签
- 高点：首个=HH，后续高于前高=HH，否则=LH
- 低点：首个=LL，后续高于前低=HL，否则=LL

### COT 定义
- COT_UP：收盘价突破最近 LH 的最高价
- COT_DOWN：收盘价跌破最近 HL 的最低价

### 1H failed COT
- COT_UP 后3根K线内任意收盘跌破该COT K最低价 → failed
- COT_DOWN 后3根K线内任意收盘突破该COT K最高价 → failed
- **failed 后 LH/HL 恢复有效**，等待下次突破

### 1H 主方向
- 使用最近 200 根 K 线
- 取最近一笔未 failed 的 COT 方向
- UP / DOWN / NONE

### 5M 触发
- 使用最近 800 根 K 线
- 5M 最新的 COT 必须与 1H 同方向才触发
- 如果 5M 最新 COT 是反方向 → 信号失效
- 5M COT 必须在最近 50 根 K 线内

### 状态定义
| 状态 | 含义 |
|------|------|
| NEUTRAL | 1H方向不明确，或5M未出现同向COT，或5M最新COT为反方向 |
| WATCH_LONG | 1H=UP 且 5M 最新 COT 为 COT_UP |
| WATCH_SHORT | 1H=DOWN 且 5M 最新 COT 为 COT_DOWN |

## 扫描频率
- 每 5 分钟扫描一次，对齐5M K线收盘时间
- 丢弃最后一根K线（可能未收盘）
- 支持热重载 config.yaml

## 推送规则
- 状态变化且变为 WATCH 时推送信号
- 每轮扫描完推送汇总消息
- 时间显示为 UTC

## 配置说明
- 产品列表在 config.yaml 的 products 下增删
- 扫描频率通过 scan_interval_seconds 调整
- API token / Webhook URL 放 .env
- m5_cot_max_age_bars 控制5M COT 有效期（默认50根≈4小时）
