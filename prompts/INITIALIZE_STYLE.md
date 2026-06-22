# 初始化风格提示词

将至少一对 code/flowchart 放入 `sample/` 后，把下面内容发送给接管文件夹的 AI Agent：

```text
你负责初始化这个 Flowcharter Agent 工作区。

请先完整阅读 AGENTS.md、README.md、sample/README.md、
style/STYLE_PROFILE.md 和 docs/CSV_GENERATION_RULES.md，然后运行
python src/main.py agent-status。

我已经把至少一对由我认可的 code 和 flowchart 放入 sample/。
请自动发现同目录同名配对；如果文件名不同，则根据我指定的路径配对，
并写入 sample/reference_pairs.csv。

你的任务不是只总结参考图，而是：
1. 同时分析源码和 draw.io XML，归纳我的语义取舍、节点文案、页面、形状、
   布局、分支、循环、连线、字体和间距风格；
2. 保留现有 code -> source_tags.csv -> 四份语义 CSV -> drawio 的总体框架；
3. 更新 style/STYLE_PROFILE.md、docs/CSV_GENERATION_RULES.md、
   config/layout.yaml，并只在必要时修改 src/；
4. 用参考 code 生成候选结果到 output/_reference/<案例名>/，
   不得覆盖 sample 中的参考 flowchart；
5. 审阅并修订启发式 CSV，运行 validate、build 和 XML 检查；
6. 把单个案例无法确定的内容记录为未决事项；
7. 全部完成后将 profile 状态改为 initialized，并运行
   python src/main.py agent-status --require-ready。

请直接完成初始化和验证，最后告诉我修改了哪些可复用规则、候选结果在哪里，
以及还有哪些地方需要我确认。
```
