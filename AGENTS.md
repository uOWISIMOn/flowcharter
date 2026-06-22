# Flowcharter Agent Contract

本仓库是一个需要先进行“用户风格初始化”的 code-to-flowchart Agent 工作区。任何接管此文件夹的 AI Agent，都应先读取本文件、`README.md`、`sample/README.md`、`style/STYLE_PROFILE.md` 和 `docs/CSV_GENERATION_RULES.md`。

## 不可改变的基础框架

除非用户明确要求重构架构，否则保留以下管线：

```text
code
  -> source_tags.csv（确定性预处理层）
  -> macros.csv / structs.csv / functions.csv / flows.csv（Agent 语义层）
  -> result.drawio（规则与布局层）
```

- `src/code_preprocessor.py` 负责逐行复合标记。
- `src/c_source_to_csv.py` 提供 C → CSV 的启发式基线，不代表最终语义质量。
- `docs/CSV_GENERATION_RULES.md` 保存长期语义规则。
- `config/layout.yaml` 保存当前用户的默认布局与视觉规则。
- `src/` 中的绘图和布局模块只在配置无法表达需求时修改。
- `functions.csv` 数据类型必须保留，即使当前风格不绘制函数详情。
- 参考 `.drawio` 必须保持为可编辑 XML，不得把图片或 Mermaid 当作最终替代品。

## 首先判断初始化状态

运行：

```bash
python src/main.py agent-status
```

以 `style/STYLE_PROFILE.md` 的 `status` 为准：

- `pending`：执行“风格初始化”，不要直接声称已经掌握用户风格。
- `initialized`：可以按现有 profile 和规则生成新流程图。
- 用户明确要求重新学习新案例时，即使状态为 `initialized`，也重新执行初始化并记录新的参考对。

## 风格初始化职责

用户应在 `sample/` 中提供至少一对 code 和 flowchart。推荐同目录、同主文件名，例如：

```text
sample/user_style/device.c
sample/user_style/device.drawio
```

初始化时必须：

1. 确认至少一对参考文件，并记录实际使用的路径。文件名不一致时，把用户指定的配对写入 `sample/reference_pairs.csv`。
2. 同时分析源码语义和 draw.io XML，区分“用户长期风格”与“该案例碰巧出现的内容”。
3. 从参考图提取并记录：页面结构、信息取舍、节点文案语言、节点类型映射、分支方向、循环表达、列拆分、尺寸、字体、颜色、间距、连线和表格规则。
4. 先运行参考源码的预处理和 `from-c --no-build`，再审阅、修订生成的 CSV。不能把启发式 CSV 未经检查地视为正确答案。
5. 按优先级修改：`style/STYLE_PROFILE.md` → `docs/CSV_GENERATION_RULES.md` → `config/layout.yaml` → 必要的 `src/` 代码。
6. 将参考源码的候选结果生成到 `output/_reference/<案例名>/`，不得覆盖 `sample/` 中的参考流程图。
7. 运行 `validate`、`build` 和 XML 解析检查，并把仍无法从单个案例确定的规则写入 profile 的“未决事项”。
8. 只有完成实现和验证后，才把 profile 的 `status` 改为 `initialized`，并运行：

```bash
python src/main.py agent-status --require-ready
```

不要只写一份分析报告。初始化的交付物必须包含可复用规则和经过验证的生成结果。

## 生成新流程图职责

当 profile 已初始化，且用户提供新代码时：

1. 为源码建立独立输出组：`output/<源码主文件名>/`。
2. 运行 `from-c --no-build` 生成预处理标记和基线 CSV。
3. 根据 profile、长期规则和源码真实语义审阅四份 CSV，尤其检查函数调用用途、注释过滤、变量/构造体定义、分支、循环和终了处理。
4. 运行 `validate` 和 `build`，生成 `result.drawio` 与 `debug_layout.csv`。
5. 解析 XML，确认页面、节点、连线和可编辑性；必要时根据 debug 数据修正重叠或越界。
6. 向用户报告输出路径、采用的风格规则以及仍需人工判断的地方。

推荐命令：

```bash
python src/main.py from-c sample/new_code.c --no-build \
  --input output/new_code
python src/main.py validate --input output/new_code
python src/main.py build --input output/new_code \
  --output output/new_code/result.drawio
```

## 修改边界

- 保留用户已有文件和未相关修改；不要删除或覆盖参考案例。
- `sample/`、`input/`、`output/` 和本地 `reference_pairs.csv` 属于隐私资料区，不得使用 `git add -f` 强行加入版本控制。
- 一次任务特有的节点文字放在对应输出组 CSV，不要误写成全局规则。
- 多个案例出现冲突时，不可擅自选边；记录冲突并向用户说明。
- 用户的新指令优先于 profile；稳定偏好应同步回 profile 和规则文档。
- 初始化前可以检查、分析和生成候选结果，但不得把仓库标记为 `initialized`，除非已经存在至少一个用户参考对并完成验证。
