# Flowcharter TODO

## 当前状态快照

已存在文件：

- `flowcharter.py`
- `docs/SPEC.md`
- `docs/TODO.md`

`flowcharter.py` 当前更像一次性原型包装：它内嵌真正的 `flowchart_generator.py` 源码字符串、样例 CSV 字符串，并把文件写到 `/mnt/data` 后运行。它已经证明了 draw.io XML、MVP 节点、orthogonal edge、`if_return` 右侧 return 分支和虚线回主线这些核心视觉方向可行。

但它还没有满足项目目标入口和输出契约：

- 还没有读取 `input/macros.csv`、`input/functions.csv`、`input/flows.csv`。
- 还没有读取 `config/layout.yaml`。
- 还没有生成 `output/result.drawio` 和 `output/debug_layout.csv`。
- 还没有宏定义表格和函数基本信息框。
- 还没有稳定 diagram ID / modified 时间。

后续开发应优先把当前原型整理成项目内正式入口，再逐步补齐三大生成模块。

## 阶段 0：项目边界和规格文档

任务：

- 创建 `docs/SPEC.md`，明确项目目标、输入格式、输出格式、draw.io XML 生成原则和 MVP 范围。
- 创建 `docs/TODO.md`，拆分后续开发阶段和完成标准。

完成标准：

- 文档中明确三大生成模块：宏定义表格、函数基本信息框、flowchart 本体。
- 文档中明确 MVP 只支持 `title`、`start`、`process`、`if_return`、`end`。
- 文档中明确暂不实现 C 代码解析、GUI、复杂布局、自动避障和多页布局。
- 文档中记录当前 `flowcharter.py` 原型与目标规格的差异。

## 阶段 1：项目骨架和样例输入

任务：

- 将当前 `flowcharter.py` 从“写出另一个脚本再运行”的原型包装，整理为项目内直接运行的正式入口。
- 移除对 `/mnt/data` 的依赖，所有默认输入输出都使用项目相对路径。
- 建立基础目录结构：`input/`、`config/`、`output/`、源码目录和测试目录。
- 提供最小样例 `input/macros.csv`。
- 提供最小样例 `input/functions.csv`。
- 提供最小样例 `input/flows.csv`。
- 提供默认 `config/layout.yaml`。
- 确定命令行入口，例如生成命令读取固定路径并输出到 `output/`。

完成标准：

- `python flowcharter.py` 或约定命令可以在项目根目录运行。
- 程序不会向项目目录外写样例或输出文件。
- 新用户可以通过样例文件理解 CSV 字段含义。
- `layout.yaml` 包含 SPEC 中定义的主要尺寸和样式参数。
- 空输出目录不会导致程序失败。

## 阶段 2：输入读取和校验

任务：

- 实现 CSV 读取。
- 实现 YAML 配置读取。
- 校验必需列是否存在。
- 将当前原型 CSV 字段迁移到目标字段：`id` -> `node_id`，`yes_label` -> `yes_text`，`no_label` -> `no_text`。
- 校验 `function_id` 引用关系。
- 校验每个函数内 `node_id` 唯一。
- 校验 `seq` 可以按数字排序。
- 校验 `type` 是否属于 MVP 支持集合。

完成标准：

- 缺少必需列时给出明确错误。
- `flows.csv` 引用不存在的 `function_id` 时给出明确错误。
- 不支持的节点类型不会被静默忽略。
- 合法样例输入可以被完整读取为结构化数据。

## 阶段 3：draw.io XML 基础生成器

任务：

- 实现 `.drawio` 基础 XML 文档结构。
- 实现稳定 ID 生成策略。
- 移除或配置化当前原型中的随机 `diagram` ID。
- 移除或配置化当前原型中的当前时间 `modified` 值，避免不必要 diff。
- 实现 vertex 创建函数。
- 实现 edge 创建函数。
- 实现文本 XML 转义。
- 实现基础样式常量或样式构建函数。

完成标准：

- 可以生成一个只包含基础图形的 `.drawio` 文件。
- 文件可被 draw.io / diagrams.net 打开。
- 生成结果不包含图片和 Mermaid。
- 重复运行同一输入时输出顺序和对象 ID 稳定。

## 阶段 4：宏定义表格生成器

任务：

- 根据 `input/macros.csv` 生成表头。
- 根据 CSV 行顺序生成表格内容。
- 应用 `layout.yaml` 中的表格位置、行高和列宽。
- 将表格对象写入 draw.io XML。
- 将表格对象写入 `debug_layout.csv`。

完成标准：

- 宏名、宏值、说明和备注能正确显示。
- 表格每个单元格都是 draw.io 原生对象。
- 长文本在单元格中保持可读。
- `debug_layout.csv` 能定位每个主要单元格。

## 阶段 5：函数基本信息框生成器

任务：

- 根据 `input/functions.csv` 为每个函数生成基本信息框。
- 显示函数名、返回值、参数、概要、文件名和备注。
- 应用 `layout.yaml` 中的函数信息框位置和尺寸参数。
- 将对象写入 draw.io XML。
- 将对象写入 `debug_layout.csv`。

完成标准：

- 每个函数都有对应的信息框。
- `function_id` 和显示内容对应正确。
- 信息框使用 draw.io 原生文本和形状。
- 多函数输入时布局稳定且不覆盖宏定义表格。

## 阶段 6：MVP flowchart 本体生成器

任务：

- 按 `function_id` 分组读取 `flows.csv`。
- 每个函数内按 `seq` 升序生成主流程。
- 实现 `title` 节点。
- 实现 `start` 节点。
- 实现 `process` 节点。
- 实现 `if_return` 节点和右侧 return 框。
- 实现 `end` 节点。
- 生成主流程 orthogonal edge。
- 生成 `if_return` 的 YES、NO 分支连线。
- 生成 return 框下方虚线回主流程附近的连线。
- 将 flowchart 对象写入 `debug_layout.csv`。

完成标准：

- 主流程垂直向下排列。
- 普通处理框和判断框位于主流程中心线上。
- `if_return` 的 YES 分支固定向右，NO 分支固定向下。
- return 框位于判断框右侧。
- 连线使用 orthogonal edge 且不使用圆角。
- 输出风格接近学校报告式流程图。

## 阶段 7：输出目录、调试文件和集成命令

任务：

- 自动创建 `output/` 目录。
- 输出 `output/result.drawio`。
- 输出 `output/debug_layout.csv`。
- 增加统一生成命令。
- 保证错误时不会留下误导性的半成品，或在日志中明确标识失败。

完成标准：

- 一条命令可以从默认输入生成全部输出。
- `result.drawio` 可被 draw.io 打开。
- `debug_layout.csv` 包含主要对象的坐标、尺寸和来源。
- 重复运行会稳定覆盖输出文件。

## 阶段 8：测试和回归样例

任务：

- 增加输入校验测试。
- 增加 draw.io XML 结构测试。
- 增加稳定 ID 和稳定输出顺序测试。
- 增加 MVP flowchart 布局测试。
- 增加样例输入的端到端生成测试。

完成标准：

- 合法样例可以端到端生成。
- 常见非法输入有明确测试覆盖。
- 测试能确认输出没有图片和 Mermaid。
- 测试能确认关键 edge style 包含 `edgeStyle=orthogonalEdgeStyle` 和 `rounded=0`。

## 阶段 9：人工验收清单

任务：

- 用 draw.io / diagrams.net 打开 `output/result.drawio`。
- 检查对象是否可以单独选中和编辑。
- 检查主流程是否垂直向下。
- 检查 `if_return` 分支方向是否符合要求。
- 检查 return 框虚线是否清楚。
- 检查宏定义表格和函数信息框是否可读。

完成标准：

- draw.io 打开文件无报错。
- 所有主要图形都是可编辑对象。
- 图形没有明显重叠。
- MVP 视觉风格符合学校报告式流程图要求。

## 阶段 10：MVP 后再评估的功能

候选任务：

- 支持复杂 if / else。
- 支持 for / while / do-while。
- 支持自动避障。
- 支持多页布局。
- 支持从 C 代码中抽取宏、函数和流程草稿。
- 支持主题配置。
- 支持多个输出文件或按函数拆分。

进入标准：

- MVP 已能稳定生成可编辑 `.drawio`。
- 已有足够样例暴露真实布局需求。
- 新功能不会破坏 MVP 固定风格和稳定输出原则。
