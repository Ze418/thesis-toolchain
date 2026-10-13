# Docker 与 GitHub Actions 执行指南

本指南记录于 2026-10-10。当前只有 Windows 便携检查已通过。以下容器和在线步骤尚待实际执行。

## 1. 优先跑在线 CI

GitHub 托管的 Ubuntu runner 可以验证容器，不依赖本机 WSL。先登录自己的 GitHub 账号，在 New repository 页面建立空仓库，建议先设为 Private；不要添加 README、license 或 gitignore。记录 HTTPS 仓库 URL。无需安装 gh。依据：[GitHub 官方导入指南](https://docs.github.com/en/migrations/importing-source-code/using-the-command-line-to-import-source-code/adding-locally-hosted-code-to-github)。

在 PowerShell 执行，以下 URL 和身份需要换成自己的值：

```powershell
Set-Location 'C:\Users\thinkbook\Desktop\work hunt\thesis_reproduction'
git init
git config user.name 'YOUR_NAME'
git config user.email 'YOUR_GITHUB_EMAIL_OR_NOREPLY'
git add .
git diff --cached --stat
git status --short
git commit -m 'Recover thesis artifact and add container integration checks'
git branch -M main
git remote add origin https://github.com/YOUR_USER/YOUR_REPO.git
git push -u origin main
```

每步成功后再执行下一步。提交前确认暂存内容只属于本工程，`results/` 和 `archives/` 被忽略，原始源码及 `source-manifest.json` 被包含。Git 推送需要账号认证；使用浏览器认证或自己配置的凭证，不向聊天提供密码或 token。

打开仓库 Actions，选择 Thesis toolchain container checks，查看最新 push 运行。若仓库禁用了 Actions，先在设置中启用。没有自动运行时用 Run workflow 手动触发。

验收需同时满足：构建成功、集成步骤退出 0、下载的 integration-results 中 summary.json 为 mode=integration、tests=8、failures=0、errors=0、skipped=0、status=passed。检查 tests.log 和 commands.log 确实包含 GCC/Clang 编译及 Valgrind 命令。保存运行 URL、commit SHA 和下载的报告；environment.json 提供版本与时间证据。镜像 artifact 只有在前面步骤通过后才交付。

如果失败，下载 integration-results 并保留失败记录。构建阶段失败可能没有测试报告，应查看 Build Linux test environment 的日志。测试阶段失败查看 tests.log 和 commands.log。失败不等于论文算法无效，先定位依赖、编译、输入或断言。

## 2. 本机 Docker

先按 [Docker Windows 官方说明](https://docs.docker.com/desktop/setup/install/windows-install/) 检查系统和虚拟化条件，再安装并启动 Docker Desktop、使用 Linux containers。WSL 后端要求 WSL 正常；本机已有异常，不要直接执行注销发行版、删除虚拟磁盘或重装。可以先完成在线 CI，再单独诊断 WSL。

```powershell
docker version
docker info --format '{{.OSType}}'
```

第一条必须同时有 Client 和 Server；第二条必须输出 linux。否则还不能构建本工程。

```powershell
Set-Location 'C:\Users\thinkbook\Desktop\work hunt\thesis_reproduction'
docker build --progress=plain -t thesis-toolchain:local .
```

构建退出 0 后执行：

```powershell
New-Item -ItemType Directory -Force results/docker-local | Out-Null
$thesisResults = (Resolve-Path results/docker-local).Path
docker run --rm --mount "type=bind,source=$thesisResults,target=/app/results" thesis-toolchain:local
$thesisExit = $LASTEXITCODE
Write-Output "Container exit: $thesisExit"
Get-Content results/docker-local/summary.json
Get-Content results/docker-local/environment.json
```

本机验收条件与在线 CI 相同。Docker 退出 0 和报告完整通过缺一不可；旧报告不能代替本次命令结果。

## 3. 下载镜像与成果边界

下载 thesis-toolchain-container artifact，解开 ZIP 和其中的 gzip 后得到 thesis-toolchain-image.tar。执行 `docker load -i thesis-toolchain-image.tar`，再用加载后的 thesis-toolchain:ci 镜像执行相同测试。

当前测试入口直接调用部分原始模块，未执行原始 runner 的全量流水线；镜像也没有安装 runner 的全部 Python 依赖。8 项通过只证明定义的集成闭环通过，不能声称全量论文复现、所有基准自动修复、覆盖率与稳定性实验完成或生产 CD 部署。在线 CI 与本机 Docker 也应分别记录状态。新增成果年份为 2026 年。
