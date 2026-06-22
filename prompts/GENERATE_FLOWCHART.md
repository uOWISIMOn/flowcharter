# 生成新流程图提示词

风格初始化完成后，把新代码放入 `sample/`，再发送下面内容：

```text
请读取 AGENTS.md 和 style/STYLE_PROFILE.md，确认状态为 initialized。

根据已经初始化的用户风格，把 sample/<新代码文件> 转换为可编辑的 draw.io 流程图。
请把全部中间文件和最终文件放在 output/<新代码主文件名>/：

- source_tags.csv
- macros.csv
- structs.csv
- functions.csv
- flows.csv
- result.drawio
- debug_layout.csv

先运行 from-c --no-build 得到基线数据，再根据源码真实语义、style profile 和
CSV_GENERATION_RULES 审阅并修订 CSV；不要把注释单独生成处理框，也不要用空泛的
函数用途说明。随后运行 validate 和 build，并解析 XML 检查页面、节点、连线和
可编辑性。不要修改或覆盖 sample 中的参考 flowchart。

完成后告诉我 result.drawio 的路径、这次采用的主要风格规则，以及任何仍需人工确认的地方。
```
