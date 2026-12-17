# 云端 Blender 工作台

在 [建模分支](https://github.com/GBDGBDGBD/daily-score/tree/codex/cloud-blender) 使用 GitHub 托管的 Ubuntu 24.04 执行批处理。电脑关机也不会中断已经启动的作业。每次作业重新建立环境，最长 20 分钟。无需桌面、MCP、个人密钥或本地 Blender。

## 从浏览器运行

1. 在分支 codex/cloud-blender 编辑 cloud3d/studio.py 中的 build，例如修改釉色或瓶身截面，提交到同一分支。修改云端配置、建模文件或技能也会触发任务。重跑原始提交可用 [Actions](https://github.com/GBDGBDGBD/daily-score/actions) 的 Re-run all jobs，若分支已有新提交，旧任务的回写会被 Git 拒绝，仍可下载产物。手动 workflow_dispatch 入口需要工作流先进入默认分支。
2. 打开 Cloud Blender 的本次记录。先看 cloud3d 产物内的 contact.jpg 和 summary.json。上排为主视角，下排为背面。任务成功后建模分支的 [results](results/) 保存最近一轮，历史通过提交追溯。main 不自动写回。仓库可公开访问，请勿提交私人照片、个人模型和密钥。
3. 每个模型的 model.blend 保留场景和灯光，model.glb 适合网页，model.obj 与 model.mtl 放一起使用。STL 仅含三角面，打印前另做尺寸、壁厚及布尔合并检查。OBJ、STL 不保留完整着色。check.json 记录 SHA、取景过程、三角面数和回读检查。
4. 增加新项目时在 studio.py 定义静态构建函数和检查规则，调整 run.sh、verify.py 的资产清单。保留三个基准用例以便回归。输入仅使用获授权的素材。

## 在云主机或已绑定仓库的 Codex 环境运行

选择本分支，Linux x86_64、Python 3.11 或 3.12、有管理员权限时用 apt 安装系统库。无 sudo 的 Codex Cloud 可复用已安装的系统库、curl、xz 和 Python venv。联网初始化需要 Ubuntu 软件源、download.blender.org 或 mirror.clarkson.edu/blender（同一 SHA-256 校验）、PyPI 和 files.pythonhosted.org。首次运行和刷新环境都执行下面第一行。第二行启动建模，第三行查看本次主机的权限与网络，不应拿别的主机数据替代。

```bash
bash cloud3d/setup.sh
bash cloud3d/run.sh
python3 cloud3d/probe.py
```

Codex 用户可将第一行配置为环境 setup，任务描述见 [TASK.md](TASK.md)。网络关闭时探针会记录失败，已安装的模型流水线可离线工作。每次命令输出新的 cloud3d/runs/studio.* 路径。本机无需常驻程序。首次安装后若迁移至其他机器需在目标环境重新初始化。

## 参考图、渲染和迭代

- Blender 4.5.3 在后台使用 Cycles CPU 和三盏面积光。先试渲染，再根据透明通道实测主体占比调整正交相机，最多 3 次。主图最长边占画面 74% 至 84%，留白超过 10 像素，背面超过 3 像素。未达标则失败，不归档为成功结果。
- 默认用 pass0.png 作取景基线。对已授权的 448×448 透明参考图，在云端准备 refs/gem/pass0.png、refs/vase/pass0.png 和 refs/orrery/pass0.png，运行 `REFERENCE_DIR=refs bash cloud3d/run.sh`。对单幅任意参考可用下面的命令。没有透明通道时请按 compare.py --help 指定 mask 或 HSV，避免将无效指标当作匹配成功。
- 查看 comparison/overlay.png、report.json 中的 raw 和 aligned，区分取景与形状差异。probe 内有网格检查，plan.json 给出诊断顺序。自动调整限于取景，轮廓比较不会自动还原人物、背面或修补拓扑。材质和审美仍需视觉评审。
- 通过三角面数、非流形边、非空画面和导出回读检查，也不保证无自交或外观完全一致。实测范围及上游审查见 [REVIEW.md](REVIEW.md)。

```bash
cloud3d/.runtime/venv/bin/python .agents/skills/blender-workbench/scripts/compare.py \
  --reference refs/target.png --candidate cloud3d/results/vase/hero.png \
  --fit pad --align bbox --out cloud3d/runs/reference-check
```

## 云端验收记录

[第 3 次工作流](https://github.com/GBDGBDGBD/daily-score/actions/runs/50053680144) 成功，基准产物固定在 [e2de634](https://github.com/GBDGBDGBD/daily-score/tree/e2de634a2ae156662296471914e2f71310891042/cloud3d/results)。Linux x86_64，4 个逻辑核，约 93 GB 可用空间，普通用户可写，无显示器和可见 NVIDIA 设备。四个探测站点 TLS 连接成功，内存和 CPU 配额字段未读取到。

| 模型 | 对象 | 三角面 | 调整前后主体占比 | 格式回读 |
|---|---:|---:|---|---|
| 切面宝石 | 1 | 76 | 51.6% → 79.2% | 4/4 |
| 青釉花瓶 | 4 | 12,796 | 57.4% → 78.8% | 4/4 |
| 星轨仪 | 36 | 44,348 | 55.4% → 79.0% | 4/4 |

复核归档的 12 个模型文件，SHA-256 与检查记录一致，回读三角面数与源模型一致。目视检查六张图，主体完整，花瓶的瓶口、纵向棱纹及金边可见，星轨仪前后视角的环与球遮挡关系有变化。此次没有使用私人参考照片。

![主视角与背面](results/contact.jpg)
