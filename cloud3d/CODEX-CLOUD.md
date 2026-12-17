# Codex Cloud 建模工作区

选择位置 **CMJ · Blender Cloud 4.5.3**。环境挂载 daily-score 的 main 供查看，安装脚本单独克隆 codex/cloud-blender，在 $HOME/cloud-blender-eb9b78f 检出固定提交 eb9b78f9eff8ed0471d501c7bc9445c74409d303，执行 bash cloud3d/setup.sh。新聊天请指定工作目录，勿在网站目录建模。首次建模前可在该目录创建独立工作分支。升级时应另建目录并核对目标提交。

## 云端首轮实测摘要

本次云端任务克隆了 99936ccf950cb740292d734176480a5611a0905a。CPU 可见 5 核，配额 4 核，内存 16 GiB，磁盘初始可用约 30 GiB，无可见 GPU，工作区可写，无 sudo。GitHub 和 PyPI 可达，官方 Blender 二进制下载返回 403。本次确认预装库后使用 Clarkson 镜像及原 SHA-256，临时适配安装后恢复原脚本。四项 Python 依赖通过 pip check。

Blender 4.5.3 LTS，Cycles CPU，run.sh 退出码 0，耗时 33 秒。宝石、青釉瓶、星轨仪各调整一次取景，主视角和后视角共 6 张无裁切。全部 12 个文件的回读三角面及 SHA-256 核对通过。重开 3 个 BLEND 均保留材质和三盏面积光。

云端任务提交 3387f56e31a4460bf73ab8fd0cead661a05c0dda 位于该会话工作区，完整包在原会话中，访问可能需再次登录。此处为实测摘要。仓库 results 为另一次 GitHub Actions 复测的独立归档，见 [运行记录](https://github.com/GBDGBDGBD/daily-score/actions/runs/50056327005)。保存后的新环境尚未进行全新聊天冷启动复测。
