# Sample Reference Pairs

`sample/` 用于存放用户风格初始化资料和待转换源码。初始化至少需要一对：

```text
code + 由用户认可的 flowchart
```

`sample/` 中的实际资料默认被 `.gitignore` 排除，不会随 GitHub 提交上传；只有本说明和空的 `reference_pairs.csv` 模板会进入仓库。所有可能包含姓名、业务逻辑、设备信息或客户资料的源文件都应放在 `sample/`、`private/`、`local_data/` 或 `workspace/`，不要放进项目源码目录。

## 推荐目录与命名

把同一对文件放在同一目录，并使用相同主文件名：

```text
sample/user_style/my_device.c
sample/user_style/my_device.drawio
```

也支持 `.drawio.xml`：

```text
sample/user_style/my_device.c
sample/user_style/my_device.drawio.xml
```

这样 `python src/main.py agent-status` 可以自动发现配对。

若文件名不同，先复制公开模板，再在本地的 `sample/reference_pairs.csv` 中添加相对于 `sample/` 的路径：

```bash
cp sample/reference_pairs.example.csv sample/reference_pairs.csv
```

```csv
code,flowchart
user_style/device_source.c,user_style/approved_style.drawio
```

`reference_pairs.csv` 会被 Git 忽略，避免文件名或目录名泄露；只有空的 `reference_pairs.example.csv` 会进入仓库。初始化 Agent 应同时把实际采用的配对写入本地 style profile。

## 文件职责

- 参考 code：让 Agent 理解图中每个节点对应的真实代码和语义。
- 参考 flowchart：让 Agent 学习信息粒度、文案、页面、形状、布局与连线风格。
- 新 code：初始化完成后等待转换的源码，不要与参考 flowchart 混淆。

参考文件是只读资料。Agent 的候选图必须写到 `output/_reference/`，正式新代码的结果写到 `output/<源码名>/`。

仓库可能包含框架开发时使用的样例；它们不会自动代表下载者的偏好。初始化时以用户明确放入或明确指定的参考对为准。
