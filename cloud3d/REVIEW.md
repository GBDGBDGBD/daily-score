# 上游审查和集成边界

审查聚焦实际调用路径和许可证，未对所有可选模块做全面安全审计。以下为取样版本，更新时重新核对版本和许可。

| 上游与提交 | 许可 | 审查结论与集成 |
|---|---|---|
| [1Pio/blender-workbench](https://github.com/1Pio/blender-workbench/tree/540a658915cd345748a7eb7cece6a57bc0e670cb) | MIT | 仓库收录 SKILL、references、scripts、LICENSE。scene_probe.py 在 bpy 进程中分析求值网格，compare.py 在独立 venv 用 OpenCV 和 Pillow 输出轮廓与叠图。报告会记录工作路径，外发前检查。只写新目录。 |
| [CheshireJCat/create-3d-model-skill](https://github.com/CheshireJCat/create-3d-model-skill/tree/df175e38106687c6b872d0c88ca527d674ee5d2f) | MIT，含 RobLe3 MIT | 保留 NOTICE 和 UPSTREAM_LICENSE。执行 quality-refinement-autoloop 的 ralph_autoloop_plan.py 生成诊断计划，实际取景迭代由 studio.py 完成。其余模块按需读取，未逐项执行。两套上游入口均添加云端覆盖说明。 |
| [studyself/codex-blender-mcp-demo](https://github.com/studyself/codex-blender-mcp-demo/tree/306a2588497b4d4a0b529435ff0c4608acd6d322) | MIT | tools/run_codex_blender_case.py 构造 Python 字符串并用 MCP subprocess 执行，requirements.txt 依赖未固定 Git 版本。沿用独立进程和输出验证，直接使用受版本控制的 bpy 文件，去掉桥接器及硬编码路径。 |
| [kytianhong/codex3d](https://github.com/kytianhong/codex3d/tree/e19a166089684bc13fac05911e2be37cb9c8185d) | MIT | 查阅 SECURITY、连接器后端、输出路径检查。项目的回环令牌服务面向本机。这里用固定模型名、限定目录、每次新场景及快照实现相同约束，没有部署服务或客户端。 |
| [Blender Lab](https://projects.blender.org/lab/blender_mcp) | GPL-3.0-or-later | 归档请求收到 403。通过项目树 API 和原始文件查看 addon/blender_mcp_addon 下 execute_blocking.py 与 mcp_to_blender_server.py，树标识 98619385257b2b6495dfd4e50c9d623087339594。后者监听 localhost 并能 exec 代码。未完整审查沙箱，不复制其代码。改用后台进程、退出码、JSON 文件和禁用自动脚本加载。 |

## 运行约束

- 只运行受信任分支的脚本，关闭 checkout 持久凭据。归档步骤用短期 GitHub token 写建模分支，禁止强推。不向不可信 PR 提供写权限。模型文件和任意 Python 仍应按不可信输入隔离，禁用自动运行不能代替沙箱。
- Blender 二进制核对 SHA-256，Actions 使用指定提交，Python 依赖锁版本并仅安装二进制包。系统包、基础镜像和 PyPI 未做完整离线镜像。需要联网初始化，运行期间网络探针仅测试 TLS，不上传输入。没有购买 GPU、外部模型服务或使用网站的服务器。
- 当前 Codex 桌面会话运行于 macOS，已保存的默认云环境未列出关联仓库，网页版需要登录。未在 Codex Cloud 容器内测量权限或资源。GitHub Actions 的环境实测单独保存在 results/environment.json，不能据此推断 Codex 的配额。
