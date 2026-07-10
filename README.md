# 期货展期收益回测

这个目录提供一个基于 Wind API 的期货展期收益回测框架，支持：

- 从 Wind 获取历史合约列表和日行情；
- 按固定日期、成交量或持仓量规则换月；
- 计算每次换月的展期收益；
- 输出 Excel、累计展期收益曲线和年度展期收益柱状图。

## 安装依赖

```powershell
pip install -r requirements.txt
```

WindPy 需要本机已安装 Wind 金融终端或 Wind API，并能正常执行：

```python
from WindPy import w
w.start()
```

## 配置文件

主要参数放在 [config.json](</D:/工作相关_杂杂杂/期货相关/期货展期/config.json>)：

```json
{
  "symbols": ["RB.SHF", "CU.SHF", "TA.CZC"],
  "start": "2015-01-01",
  "end": "2026-07-10",
  "rule": "fixed",
  "roll_days": 5,
  "confirm_days": 3,
  "price_field": "settle",
  "output_excel": "output/roll_yield_report.xlsx",
  "refresh": false,
  "plots": {
    "roll_nav": "output/roll_yield_nav.png",
    "annual": "output/annual_roll_yield.png"
  }
}
```

`symbols` 也可以写成 `"all"`，表示内置常用中国期货品种。

## 运行

直接使用配置文件：

```powershell
python .\run_roll_yield.py
```

指定另一个配置文件：

```powershell
python .\run_roll_yield.py --config .\my_config.json
```

命令行参数可以覆盖配置文件，例如：

```powershell
python .\run_roll_yield.py --symbols RB.SHF,CU.SHF --start 2018-01-01 --end 2026-07-10 --rule volume
```

## 展期规则

`fixed`：在当前合约最后交易日前 `roll_days` 个交易日换到下一合约。

`volume`：下一合约成交量连续 `confirm_days` 天大于当前合约时换月。

`oi`：下一合约持仓量连续 `confirm_days` 天大于当前合约时换月。

## 展期收益口径

默认按多头展期口径计算：

```text
roll_yield = old_price / new_price - 1
```

旧合约换到更贵的新合约时，展期收益为负；换到更便宜的新合约时，展期收益为正。

## 输出

默认输出：

- `output/roll_yield_report.xlsx`：回测表格；
- `output/roll_yield_nav.png`：累计展期收益净值曲线；
- `output/annual_roll_yield.png`：年度展期收益柱状图。

Excel 包含：

- `summary`：各品种累计、年化、胜率、平均单次展期收益等；
- `roll_events`：每一次换月明细；
- `daily_positions`：每日持仓合约；
- `daily_nav`：每日累计展期收益净值；
- `annual`：按年份统计。
