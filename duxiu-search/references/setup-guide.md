# 配置指南：独立 Chrome、Python 与福建省图书馆读者证

主流程只需要三样：本机 Chrome（或 Edge）、Python 3.10+、福建省图书馆读者证。配置齐全时直接跑，不用看本文件；只有 `needs_login`、`error` 或首次使用时按对应小节排查。

## 1. duxiu-chrome（专用独立 Chrome）

- 用途：`scripts/duxiu_run.py` 用的专用浏览器窗口。脚本通过本机调试端口 `9334` 连它：打开读秀入口、提交检索、把结果页留在窗口里给用户看。读秀登录态保存在这个专用配置里，不动用户平时用的 Chrome。
- 配置目录：`%USERPROFILE%\.workbuddy\duxiu-chrome`（可加 `--profile` 改，`--port` 改端口）。
- 支持版本：Chrome / Edge（Chromium 内核，实测 Chrome 159.0.8154.113）。
- 官方主页：https://www.google.com/chrome/ ；Edge：https://www.microsoft.com/edge
- 官方文档：https://developer.chrome.com/docs/devtools/remote-debugging/
- 配置步骤：
  1. 确认本机装有 Chrome 或 Edge。脚本按常见安装路径自动查找，也可用环境变量 `CHROME_PATH` 指定。
  2. 第一次运行脚本时它会自动启动这个专用 Chrome 并打开调试端口，无需手动配置；窗口标题是福建省图书馆登录页或读秀页面。
  3. 在窗口里用读者证登录一次（见第 3 节），之后重启电脑/关掉窗口再打开仍保持登录，直到馆方会话过期。
- 凭据存储：登录 Cookie 只存在这个专用配置目录里，由用户本人在窗口中输入；脚本不读取、不输出、不导出任何 Cookie 或账号密码。
- 验证方式：运行 `python scripts/duxiu_run.py --query "测试"`，返回 `status` 不是 `error` 且能打开 Chrome 窗口即可。
- 退出与撤销：关闭专用 Chrome 窗口即可退出本次会话；要彻底清除该窗口的登录态，由用户自己删除 `%USERPROFILE%\.workbuddy\duxiu-chrome` 目录（只清这个专用配置，不影响平时用的浏览器）。
- 常见问题：
  - 提示“没有打开调试端口”：多半是这个专用 Chrome 已被手动开过。关掉它再重跑；仍不行重启电脑后再试。
  - 提示“没找到 Chrome 或 Edge”：安装其一，或设置 `CHROME_PATH` 指向浏览器可执行文件。
  - 脚本只用调试端口连本机回环地址 `127.0.0.1`，不对外监听、不联网传输。

## 2. python-runtime（Python 运行环境）

- 用途：运行 `scripts/duxiu_run.py`（主流程）、`scripts/format_card.py`（卡片排版）、`scripts/resolve_duxiu_entry.py`（单独解析入口，排障用）。
- 支持版本：Python 3.10 及以上；只用标准库，不需要 pip 安装任何包。
- 官方主页：https://www.python.org/ ；官方文档：https://docs.python.org/3/ ；下载：https://www.python.org/downloads/
- 配置步骤：命令行 `python --version` 看到 3.10+ 即可；没有就到官网下载安装并勾选加入 PATH。
- 权限与范围：脚本只读本 Skill 目录内的文件；网络访问限于馆方接口（`www.fjlib.net`）与本机调试端口（`127.0.0.1`）；用户要求保存卡片时才写 Markdown 文件。
- 常见问题：找不到 `python` 时试 `py -3`；版本低于 3.10 会报语法错误，升级即可。

## 3. fjlib-reader-account（福建省图书馆读者证）

- 用途：远程访问读秀中文学术搜索。
- 官方主页：https://www.fjlib.net/ ；数字服务说明：https://www.fjlib.net/fw/fwxm/szzy/
- 登录方式：打开读秀入口（脚本自动完成）未登录时会跳到 `https://s.fjlib.net/sso/login`，在专用 Chrome 窗口里用读者证号或手机号 + 密码登录。
- 权限与范围：仅本人读者证，只访问读秀；不借用他人账号，不代办证。官网提示：有效读者证为除 E 开头数字证以外的读者证，E 开头电子证不能远程访问数字资源。
- 首次登录步骤：
  1. 运行 `python scripts/duxiu_run.py --query "关键词"`，脚本会启动专用 Chrome 并停在登录页，返回 `needs_login`。
  2. 在专用 Chrome 窗口里本人输入读者证号/手机号和密码，按提示完成验证码（如出现）。
  3. 登录成功后回一句“登录好了”，再运行同一条命令，即可进入读秀检索。
- 凭据存储：账号密码只存在专用 Chrome 的会话里，脚本不读取、不记录、不导出。
- 找不到账号或密码：
  - 读者证号找回：https://s.fjlib.net:6443/interlibSSO/newlogin/query_reader.html ，或微信公众号“福建省图书馆”→微服务大厅→办证服务→证号查询。
  - 密码重置：https://s.fjlib.net:6443/interlibSSO/newlogin/reset_pwd.html ；重置后密码为生日年月日的后 6 位（例如 1988-08-08 为 880808），不是身份证后 6 位。
  - 入口来自官网“常见问题”“数字服务”页（2026-12-31 核验）；改版以官网“读者服务”为准。
- 登录失效：返回 `needs_login` 时照首次登录步骤再登一次即可；同一次对话最多让用户登录一次。
- 无权限提示：核对读者证类型与是否开通远程访问；仍不行联系馆方 0591-87592022（咨询）或 0591-87600262（参考咨询）。

## 4. workbuddy-inapp-browser（可选：侧栏回退才用）

- 只有用户明确要求“用侧栏/内置浏览器”时才启用，步骤见 references/site-guide.md 第五节。
- 官方主页：https://www.workbuddy.cn/ ；官方文档：https://www.workbuddy.cn/docs/workbuddy/Overview
- 需要 WorkBuddy 的 Browser Control 可用，工具里能看到 `WorkBuddy Browser`；在 设置 → Agent → 浏览器控制 里启用。
- 侧栏回退用到的 `scripts/check_environment.py` 是只读诊断脚本，不带 `--probe-results` 时会提示 `probe_required`，不算故障。

## 5. 故障排查顺序

1. `status=needs_login`：用户登录一次 → 重跑 → 仍 `needs_login` 就停（不要循环让用户登录）。
2. `status=blocked`：读秀反爬，停止本轮；不重试、不刷新、不换 IP。
3. `status=error`：看 `message` 原文——入口解析失败 / 没找到 Chrome / 调试端口没开 / 没有识别到条目 / 页面超时；按对应小节处理，不硬闯。
4. 都不行且用户同意：改走侧栏回退流程。
