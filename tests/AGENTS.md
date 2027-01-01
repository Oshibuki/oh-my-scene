# oh-my-scene/tests/
> L2 | 父级 [场景工具](../AGENTS.md)

- [workbench/](workbench/AGENTS.md) 草稿、地形、寻路与并发写入的隔离回归。
- `cli.rs` 合成独立 MOD、双层 BRF 和 SCO，验证地形增量、BRUS 尾块保留与异常长度拒绝、取点、水深、模型面采样、批量落点、中文地名与过期编号、预览编号映射、离线请求复用、令牌隔离、计划、确认、旧版备份撤销和异常输入。
- `viewer.test.js` 用 Node 与 Three.js 检查对角线选面、岸线裁剪、分层寻路、自然层摘要、缺失地面、双入口提示词一致性与实时场景数据边界；生成城市 HTML 并校验内嵌脚本、游戏素材替换、资源缺失拒绝和场景数据，无需游戏资源或 WebGL 设备。
- `test_scene_package.py` 用临时包和合成字节验证摘要、声明依赖、完整场景条目、道具表保序、错误基线、重复安装基线和只读边界。

2026-12-24 使用临时 SCO 构造已知高度与涂层，验证落点和查看器共用的采样数据。

2026-12-26 cli.rs 检查异尺寸地形的叠加和写入隔离，viewer.test.js 验证截图 XY 与多层导航面查询。

2026-12-30 cli.rs 覆盖道具双参数 prop_vars 的写入回读、越界和植被误用，验证单句地形的确定性、河流否定、尺寸与参数、未知及不支持描述的拒绝、HTML 导出和原 MOD 不变。

2027-01-01 新增草稿报告内容身份、资源失效与完整路线回归，以及独立 Python 安装包负例。Python 检查运行 python3 -m unittest discover -s tests -p 'test_scene_package.py'。

[PROTOCOL]: 变更时更新此头部，然后检查 AGENTS.md
