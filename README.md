# 毕业论文工具链：源码恢复与容器化集成测试

本项目基于 Zexin Li 的 2025 年 LMU 毕业论文公开附件，在 2026 年增加容器和 CI 配置。`original/` 保留 Zenodo 源码；新增文件属于后续工程化工作。

## 最新验证状态（2026-10-13）

首次在线 CI [运行 38419029228](https://github.com/Ze418/thesis-toolchain/actions/runs/38419029228) 已由用户确认 Success；下载报告已在本地检查，8 项测试通过、0 失败、0 错误、0 跳过。环境为 Python 3.12.3、GCC 13.3.0、Clang 18.1.3、Valgrind 3.22.0。两个在线产物已出现；本机 Docker 尚未运行，镜像下载后重新加载尚未验证。首次运行存在 upload-artifact@v4 的 Node20 弃用警告；现已将配置更新为官方使用 Node24 的 v7，更新后的在线运行尚待验证。以下“尚未运行”描述保留的是首次运行前的历史状态，应以上述最新状态为准。

## 已恢复的材料

- 工具链 v1.1：[10.5281/zenodo.17408651](https://zenodo.org/records/17408651)。附件 `toolchain-v1.1.zip`，4,423,970 字节；Zenodo MD5 为 `45beb755047b4ef8e299b9c3192bfb13`，下载后已匹配。
- 覆盖率与稳定性：[10.5281/zenodo.17345212](https://zenodo.org/records/17345212)。本次 API 查询列出的附件仅为 `cov_delta.png`、`cov_var_delta.png`；未看到脚本附件。工具链 ZIP 含原始/修复后的 C 程序和示例测试数据，但未定位到独立覆盖率运行脚本。
- `source-manifest.json` 是由原始 ZIP 每个文件的内容生成的 SHA256 清单；测试检查解压文件与清单一致。

## 运行

在这个文件夹下运行，只需要标准 Python 即可检查源码校验、原始 XML 解析、Valgrind 日志解析和依赖缺失时的失败行为：

```powershell
python scripts/run_checks.py
```

Linux 集成测试必须使用真实 GCC、Clang 和 Valgrind。安装并启动 Docker 后：

```powershell
docker build -t thesis-toolchain:local .
New-Item -ItemType Directory -Force results | Out-Null
docker run --rm --mount "type=bind,source=$((Get-Location).Path)\results,target=/app/results" thesis-toolchain:local
```

Linux 或 GitHub Actions 上的对应命令：

```bash
docker build -t thesis-toolchain:local .
mkdir -p results
docker run --rm --user "$(id -u):$(id -g)" -v "$PWD/results:/app/results" thesis-toolchain:local
```

测试内容：

1. 调用原始编译模块，用 GCC/Clang 编译包内 `array_init_var_plus_ind3.c`，重放包内 FuSeBMC XML 的一个实际测试用例，并用 Memcheck 检查。
2. 链接原始 `verifier.c`，验证文件输入读取，以及输入耗尽时的错误退出。
3. 链接原始 `randomizer.c`，验证固定种子下五次运行输出一致，以及换种子后输出变化。
4. 使用新增的受控 C 用例，验证 Memcheck 对未初始化读取返回 99，对初始化后的用例返回 0。

后两个种子/检测用例是新增的集成测试，不是论文中的完整基准实验。它们不能替代全量实验或证明所有原始程序已修复。

输出为 `summary.json`、`junit.xml`、`tests.log` 和集成命令日志。工具缺失或平台不符时，集成模式退出码为 2；测试失败为 1；通过为 0。便携检查会明确跳过 Linux 用例，不能作为容器成功的证据。

## GitHub CI 与镜像交付

目前尚无远程仓库，工作流未在线运行。创建仓库后，把**本文件夹作为仓库根目录**，不要把整个求职文件夹上传。无需上传简历或论文 PDF。

```powershell
git init
git add .
git commit -m "Recover thesis artifact and add container integration checks"
git branch -M main
git remote add origin https://github.com/YOUR_USER/YOUR_REPO.git
git push -u origin main
```

`.github/workflows/container-ci.yml` 会在 push、pull request 或手动触发时构建镜像、执行集成测试、保存日志；全部通过后导出镜像供下载。下载并解压镜像后可用 `docker load -i thesis-toolchain-image.tar` 恢复。

这实现的是 CI 和镜像交付配置，尚未部署到服务端、实验设备或镜像注册表。没有部署目的地时，简历应使用“容器化测试环境与 CI 自动验证”，避免写成“生产环境 CI/CD 部署”。镜像基础标签和 apt 软件包尚未按 digest/版本完全锁定；首次成功运行后应记录具体版本，再决定是否冻结。

## 原始发布版的待修复问题

这是静态检查发现的问题，尚未完成全量运行验证：

- `runner.py` 导入 `process_val_log`，对应模块实际定义 `process_val_log_new`。
- 默认阶段顺序缺少 `static_log_process`；动态执行分支调用日志处理函数。
- `cmd_dynamic_run` 使用 `test_dir` 配置键，而发布配置提供 `test_root`。
- `cmd_categorize` 计算了 `--only` 类别列表，但随后仍遍历所有类别。
- 原始编译封装仅返回 stderr，不传播编译失败。新增测试检查二进制确实生成。
- `copy_fix` 阶段只提示手工修改；不能把发布版描述为全自动修复。
- 全量 SV-Benchmarks 和 FuSeBMC 测试集需另外下载；本项目先用发布包中的一个示例验证集成。

上述问题没有改写 `original/`，可以后续在单独工作版本中修复并逐步扩大验证范围。

进一步审阅发现：`cmd_pipeline` 在分类循环结束后把最后一个 `cat` 传给各阶段，多分类处理会遗漏前面的分类；指定一个阶段时实际从该阶段执行到结尾；`copy_fix` 内部验证后还会再次进入 `fix_validation`。配置的相对路径相对于进程当前目录解析，已定义的 `resolve_rel` 未被使用。这些属于静态审阅结论，尚未运行原始完整流水线。

2026-10-10 本机复核：4 项便携检查通过，4 项 Linux 检查跳过；强制集成模式退出 2。当前会话的 `wsl --list --verbose` 返回 `Wsl/E_ACCESSDENIED`，无法据此确认此前的 MountDisk 故障已恢复。没有修改或重装 WSL。运行报告新增 `environment.json`，记录 UTC 时间、系统、Python 和工具路径；真实 Linux 集成模式还记录编译器及 Valgrind 版本。集成模式若有任何跳过，将返回失败。

逐步建仓、执行和验收见 [RUNBOOK.md](RUNBOOK.md)。

## 简历表述

论文经历仍可写“集成 GCC/Clang 与 Valgrind，构建 C 基准程序静态/动态分析及修复验证工具链”。

目前新增部分只宜写：**基于公开论文源码，编写 Docker 测试环境及 GitHub Actions 集成验证配置，覆盖输入重放、固定种子一致性和错误退出码检查。**

待真实容器和在线 CI 通过后，可更新为“搭建 Docker 测试环境与 GitHub Actions 自动化集成测试流水线，实现编译、测试执行、失败检测及报告归档”。时间注明后续扩展年份，不回填为 2025 年已完成。
