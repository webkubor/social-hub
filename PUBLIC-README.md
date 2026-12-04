# Social Hub

本地 Web UI 看板与 CLI 外壳。CS 通过统一 CLI 插槽调用本项目，本项目不承载 CS 规则或调度。

个人账号资料、粉丝数、草稿、图片、数据库和运营决策只保存在本机，不进入本仓库。

## 本地数据

把私有数据放在仓库外，再用环境变量指向它：

```bash
export SOCIAL_HUB_DATA_DIR=/absolute/private/path
python3 hub/hub.py doctor
```

`data/` 与 `assets/` 仅保留程序需要的空目录和示例结构。私有数据不提交、不上传、不写入 README。

## CLI 服务

- `python3 hub/hub.py list`：查看能力入口。
- `python3 scripts/serve_ui.py`：启动本地 Web UI。
- CS：`cs hub` 是统一 CLI 插槽，实际能力由本项目的 `hub/hub.py` 提供。
