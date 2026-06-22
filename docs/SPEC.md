# Flowcharter Specification

## 1. 项目目标

本项目用于根据 CSV 和 YAML 配置自动生成 draw.io / diagrams.net 可打开的 `.drawio` XML 文件。

核心输入：

- `input/macros.csv`
- `input/functions.csv`
- `input/flows.csv`
- `config/layout.yaml`

核心输出：

- `output/result.drawio`
- `output/debug_layout.csv`

生成内容分为三大模块：

1. 宏定义表格生成器
2. 函数基本信息框生成器
3. flowchart 本体生成器

最终输出必须全部使用 draw.io 原生对象，也就是 `mxCell` 图形、文本和连线。不得把流程图渲染为图片，也不得把 Mermaid 作为输出主体。生成后的 `.drawio` 文件应能在 draw.io / diagrams.net 中继续手动编辑。

## 1.1 当前代码基线

当前仓库中已有 `flowcharter.py`。它可以作为 flowchart 本体生成器的参考原型，但还不是本项目目标形态。

当前原型特征：

- 文件顶部把真正的生成器代码放在 `script = r'''...'''` 字符串中。
- 运行时会把内嵌脚本写到 `/mnt/data/flowchart_generator.py`，把样例 CSV 写到 `/mnt/data/sample_flow.csv`，并生成 `/mnt/data/sample_output.drawio`。
- 内嵌生成器接受命令行参数：`input_csv` 和 `output_drawio`。
- 内嵌生成器只读取单个 flow CSV，字段为 `id,type,text,condition,return_text,yes_label,no_label`。
- 内嵌生成器已经包含 `title`、`start`、`process`、`if_return`、`end` 五类节点的初步布局逻辑。
- 内嵌生成器已经使用 draw.io XML、`mxCell`、orthogonal edge、非圆角连线和 return 虚线。

与目标规格的主要差距：

- 还没有读取 `input/macros.csv`。
- 还没有读取 `input/functions.csv`。
- 还没有读取目标版 `input/flows.csv`。
- 还没有读取 `config/layout.yaml`。
- 还没有生成 `output/debug_layout.csv`。
- 还没有宏定义表格生成器。
- 还没有函数基本信息框生成器。
- 还没有固定输出到 `output/result.drawio`。
- 还没有稳定的 diagram ID 和 modified 时间；当前使用 `uuid.uuid4()` 和当前时间，重复运行会产生差异。

因此，后续开发应把当前 `flowcharter.py` 视为“flowchart 样式和 XML 写法参考”，而不是最终入口契约。

## 2. 输入 CSV 格式

### 2.1 `input/macros.csv`

用于生成宏定义表格。

必需列：

| 列名 | 说明 |
| --- | --- |
| `macro_id` | 宏定义的稳定 ID。用于生成 draw.io 对象 ID，建议只使用字母、数字、下划线。 |
| `name` | 宏名，例如 `MAX_SIZE`。 |
| `value` | 宏值，例如 `128`。 |
| `description` | 宏含义说明。 |

可选列：

| 列名 | 说明 |
| --- | --- |
| `note` | 备注，不存在时按空字符串处理。 |

MVP 规则：

- 第一行必须是表头。
- 按 CSV 行顺序生成表格行。
- 不自动解析 C 代码中的 `#define`。
- 文本需要 XML 转义，并允许在 draw.io 中换行显示。

### 2.2 `input/functions.csv`

用于生成函数基本信息框。

必需列：

| 列名 | 说明 |
| --- | --- |
| `function_id` | 函数的稳定 ID。会被 `flows.csv` 引用。 |
| `function_name` | 函数名。 |
| `return_type` | 返回值类型。 |
| `arguments` | 参数列表文本。 |
| `summary` | 函数概要说明。 |

可选列：

| 列名 | 说明 |
| --- | --- |
| `file` | 函数所在文件名。 |
| `note` | 备注。 |

MVP 规则：

- 每一行生成一个函数基本信息框。
- `function_id` 必须唯一。
- `flows.csv` 中的 `function_id` 必须能在本文件中找到。

### 2.3 `input/flows.csv`

用于生成 flowchart 本体。MVP 只支持线性主流程和 `if_return` 的固定右侧 return 分支。

必需列：

| 列名 | 说明 |
| --- | --- |
| `function_id` | 所属函数 ID，必须存在于 `functions.csv`。 |
| `seq` | 节点顺序。每个函数内按数字升序排列。 |
| `node_id` | 节点稳定 ID。每个函数内唯一。 |
| `type` | 节点类型。MVP 支持 `title`、`start`、`process`、`if_return`、`end`。 |
| `text` | 节点内显示文本。 |

可选列：

| 列名 | 说明 |
| --- | --- |
| `yes_text` | `if_return` 右侧分支连线标签，默认 `YES`。 |
| `no_text` | `if_return` 下方主流程连线标签，默认 `NO`。 |
| `return_text` | `if_return` 自动生成的右侧 return 框文本，默认 `return`。 |
| `note` | 备注，不影响图形生成。 |

当前原型兼容说明：

- 现有原型字段 `id` 对应目标字段 `node_id`。
- 现有原型字段 `condition` 应合并进目标字段 `text`，或在实现阶段保留为 `if_return` 专用可选字段。
- 现有原型字段 `yes_label` 对应目标字段 `yes_text`。
- 现有原型字段 `no_label` 对应目标字段 `no_text`。
- 现有原型没有 `function_id` 和 `seq`，目标版必须补齐。

MVP 节点语义：

| 类型 | 生成规则 |
| --- | --- |
| `title` | 生成流程图标题文本，不参与主流程连线。通常每个函数最多一个。 |
| `start` | 生成开始节点，位于主流程中心线。 |
| `process` | 生成普通处理框，位于主流程中心线。 |
| `if_return` | 生成判断框，位于主流程中心线；YES 分支固定向右连接 return 框；NO 分支固定向下继续主流程。 |
| `end` | 生成结束节点，位于主流程中心线。 |

`if_return` 固定布局：

- 判断框放在主流程中心线上。
- YES 分支从判断框右侧出去。
- YES 分支连接右侧 return 框。
- NO 分支从判断框下方继续到下一个主流程节点。
- return 框下方使用虚线返回主流程附近，表示提前返回后流程结束或回到主线参考位置。

暂不支持：

- 任意 `goto` 式跳转。
- 多层嵌套 if。
- for / while / do-while 自动布局。
- 自动避障。
- 跨页流程图。

## 3. `config/layout.yaml` 参数说明

`layout.yaml` 用于控制页面、表格、图形尺寸和样式。MVP 建议采用以下结构。

```yaml
page:
  width: 1600
  height: 2200
  background: "#ffffff"

flow:
  origin_x: 760
  origin_y: 360
  vertical_gap: 100
  title_gap: 80
  return_offset_x: 300
  return_back_gap: 50

shapes:
  start_width: 160
  start_height: 48
  process_width: 260
  process_height: 64
  decision_width: 220
  decision_height: 90
  return_width: 180
  return_height: 56
  end_width: 160
  end_height: 48

tables:
  macro_x: 80
  macro_y: 80
  function_x: 80
  function_y: 360
  cell_height: 36
  header_height: 40
  macro_col_widths: [160, 160, 360, 180]
  function_col_widths: [180, 160, 260, 360, 180]

style:
  font_family: "Arial"
  font_size: 12
  title_font_size: 18
  stroke_color: "#000000"
  fill_color: "#ffffff"
  edge_color: "#000000"
  edge_width: 1
```

参数原则：

- 所有坐标和尺寸单位均使用 draw.io 默认像素单位。
- 主流程中心线由 `flow.origin_x` 决定。
- 主流程第一个非标题节点的顶部位置由 `flow.origin_y` 决定。
- 节点之间的垂直距离由 `flow.vertical_gap` 决定。
- `if_return` 的右侧 return 框横向位置由 `flow.return_offset_x` 决定。
- 样式参数应集中在 `style` 下，避免在代码中散落硬编码。
- 如果配置缺失，程序可以使用内置默认值，但应在后续校验阶段输出明确错误或警告。

## 4. 输出文件说明

### 4.1 `output/result.drawio`

主输出文件。必须能被 draw.io / diagrams.net 直接打开。

内容应包含：

- 宏定义表格。
- 函数基本信息框。
- MVP flowchart 本体。
- draw.io 原生 shape、text、edge。

### 4.2 `output/debug_layout.csv`

布局调试文件。用于检查每个生成对象的坐标、尺寸和来源。

建议列：

| 列名 | 说明 |
| --- | --- |
| `object_id` | draw.io 对象 ID。 |
| `module` | 生成模块，例如 `macros`、`functions`、`flowchart`。 |
| `function_id` | 所属函数 ID；非函数对象可为空。 |
| `source_file` | 来源 CSV 文件。 |
| `source_row` | 来源 CSV 行号，从 2 开始表示第一条数据。 |
| `type` | 对象类型，例如 `process`、`edge`、`table_cell`。 |
| `x` | 左上角 X 坐标。 |
| `y` | 左上角 Y 坐标。 |
| `width` | 宽度。 |
| `height` | 高度。 |
| `text` | 显示文本或连线标签。 |

MVP 规则：

- 每个主要 vertex 对象必须出现在 `debug_layout.csv`。
- edge 对象也建议记录；没有固定宽高时可留空。
- 输出顺序应稳定，便于 diff。

## 5. draw.io XML 生成原则

MVP 应直接生成 draw.io 可识别的 XML 结构：

- 根元素使用 `mxfile`。
- 每个页面使用一个 `diagram`。
- 图内容使用 `mxGraphModel`。
- `mxGraphModel/root` 下必须包含基础 `mxCell id="0"` 和 `mxCell id="1" parent="0"`。
- 图形节点使用 `mxCell vertex="1"`，并包含 `mxGeometry as="geometry"`。
- 连线使用 `mxCell edge="1"`，并包含 `mxGeometry relative="1" as="geometry"`。

对象原则：

- 所有可见内容都应是 draw.io 原生对象。
- 对象 ID 必须稳定、可预测，建议由模块名、`function_id`、`node_id`、对象角色组合而成。
- 文本必须做 XML 转义。
- CSV 中的换行和特殊符号应保留为可读文本。
- 生成顺序应稳定，方便版本管理和人工 review。
- 不输出图片。
- 不输出 Mermaid。
- 不依赖 draw.io 插件才能打开。

连线原则：

- flowchart 本体连线使用 draw.io orthogonal edge。
- 不使用圆角。
- 主流程连线垂直向下。
- `if_return` 的 YES 连线从右侧出去，NO 连线从下方出去。
- return 框下方回主流程附近的连线使用虚线。

建议 edge style：

```text
edgeStyle=orthogonalEdgeStyle;rounded=0;orthogonalLoop=1;jettySize=auto;html=1;
```

建议虚线 edge style：

```text
edgeStyle=orthogonalEdgeStyle;rounded=0;dashed=1;orthogonalLoop=1;jettySize=auto;html=1;
```

## 6. MVP 功能范围

第一阶段只实现以下节点类型：

- `title`
- `start`
- `process`
- `if_return`
- `end`

第一阶段只保证：

- 从固定 CSV 和 YAML 路径读取输入。
- 生成一个 `.drawio` 文件。
- 生成一个 `debug_layout.csv` 文件。
- 使用固定学校报告式流程图风格。
- 主流程垂直向下排列。
- `if_return` 使用固定右侧 return 分支布局。
- 输出图形可在 draw.io 中继续编辑。

## 7. 暂不实现功能

以下功能明确不属于 MVP：

- 自动解析 C 代码。
- GUI。
- Web 服务。
- Mermaid 输出。
- 图片输出。
- 复杂 if / else 自动布局。
- for / while / do-while 自动布局。
- 自动避障。
- 多页布局。
- 交互式编辑器。
- draw.io 文件反向解析。
- 复杂主题系统。
- 自动压缩或美化已有 `.drawio` 文件。
