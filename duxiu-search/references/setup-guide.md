# 配置指南：内置浏览器、Python 与福建省图书馆读者证

本 Skill 有三个外部依赖。配置齐全时主流程直接跑，不需要看本文件；只有在环境检查报 `needs_setup` 或浏览器找不到时，才看对应那一节。

## 1. workbuddy-inapp-browser（WorkBuddy 内置浏览器）

- 用途：入口链接解析完成后，在内置浏览器里直接打开读秀入口、读取检索结果，结果就绪后把读秀结果页交到侧栏展示。不用于打开官网首页或数字资源列表页。
- 支持版本：WorkBuddy Browser，protocol 1.3；需要 `navigation`、`dom_cua`、`dom_cua_form`、`visibility` 能力。
- 官方主页：https://www.workbuddy.cn/
- 官方文档：https://www.workbuddy.cn/docs/workbuddy/Overview
- 下载地址：随 WorkBuddy 客户端提供，不单独下载。
- 登录网址：不需要（WorkBuddy 账号登录由客户端自己管理）。
- Token/Key 入口：不需要。
- 登录后路径：不涉及。
- 权限与范围：只使用当前会话里的 `mcp__browser__*` 浏览器工具，权限限于本会话的受控标签页。
- 配置步骤：
  1. 打开 WorkBuddy 的 设置 → Agent，找到 Browser Control / 浏览器控制。
  2. 确认内置浏览器（在工具里显示为 `WorkBuddy Browser`）可用；没有的话按界面提示安装并启用 Browser Use 插件。
  3. 回到会话，调用 `mcp__browser__browsers_list`，返回里应出现 `name` 为 `WorkBuddy Browser`、`type` 为 `desktop` 的实例。
- 凭据存储：不适用；本 Skill 不读取浏览器配置、Cookie、本地存储或历史记录。
- 验证方式：`mcp__browser__browsers_list` 能看到 `WorkBuddy Browser`，且 `capabilities` 含 `navigation`、`dom_cua`、`visibility`。
- 过期、权限、额度处理：内置浏览器只在当前会话有效，每次新会话都重新调用 `browsers_list`，不沿用上次的 `browser_id` 或标签页编号；报 `browser_not_found`、`extension_disconnected`、`host_restarted` 时从 `browsers_list` 重新开始。
- 轮换和撤销：没有长期凭据可轮换；在内置浏览器里关闭本 Skill 打开的标签页即可撤销本次页面访问。
- 核验日期：2026-12-31。

## 2. python-runtime（Python 运行环境）

- 用途：运行 `scripts/resolve_duxiu_entry.py`（查读秀入口链接）、`scripts/check_environment.py`（环境检查）和 `scripts/format_card.py`（把检索结果排成知识卡片）。
- 支持版本：Python 3.10 及以上；只用标准库，不需要 pip 安装任何包。
- 官方主页：https://www.python.org/
- 官方文档：https://docs.python.org/3/
- 下载地址：https://www.python.org/downloads/
- 登录网址：不需要。
- Token/Key 入口：不需要。
- 登录后路径：不涉及。
- 权限与范围：`resolve_duxiu_entry.py` 只向馆方公开接口发一次只读查询请求，不开浏览器；其余脚本只读取本 Skill 目录内的脚本和本次传入的临时文件；只有用户要求保存卡片时才写出一个 Markdown 文件。
- 配置步骤：
  1. 在命令行运行 `python --version`，看到 3.10 或更高即可。
  2. 没有安装或版本过低：从官方下载地址安装对应系统版本，安装时勾选把 Python 加入 PATH。
  3. 重新打开命令行，再运行 `python --version` 确认。
- 凭据存储：不适用。
- 验证方式：`python --version` 输出 3.10 及以上。
- 过期、权限、额度处理：没有过期和额度；命令找不到时检查 PATH 或改用系统里的 `py -3` 等价命令；脚本报语法错误时确认 Python 版本不低于 3.10。
- 轮换和撤销：没有凭据；不使用时可忽略或从系统中卸载 Python。
- 核验日期：2026-12-31（本机实测 Python 3.13.14）。

## 3. fjlib-reader-account（福建省图书馆读者证）

- 用途：远程访问福建省图书馆的数字资源；本 Skill 只用它进入读秀中文学术搜索。
- 支持版本：福建省图书馆官网 2026-12 版远程访问方式。
- 官方主页：https://www.fjlib.net/
- 官方文档：https://www.fjlib.net/fw/fwxm/szzy/ （数字服务页，写明电脑端与手机端访问路径）
- 登录网址：https://www.fjlib.net/ （首页右上角“登录”，实际跳到 `s.fjlib.net/sso/login` 账号登录页；自动流程里由读秀入口未登录时自动跳到这里）
- Token/Key 入口：不需要；不使用 API Key 或 Token。
- 登录后路径：
  1. 打开读秀入口链接（`scripts/resolve_duxiu_entry.py` 解析出的“用户访问”链接）；
  2. 未登录会被带到 `s.fjlib.net/sso/login` 账号登录页，用读者证号或手机号 + 密码登录；
  3. 登录成功后重新打开读秀入口链接，确认进入读秀并看到搜索框。
- 权限与范围：仅本人读者证，只访问读秀；不申请、不借用他人账号，不办理新证。官网提示：有效读者证为除 E 开头数字证以外的读者证，E 开头电子证不能远程访问数字资源。
- 配置步骤：
  1. 确认手里有福建省图书馆有效读者证（实体证、支付宝办证或社保卡办证均可；E 开头电子证不可用）。
  2. 在 WorkBuddy 内置浏览器里打开读秀入口链接（或手动打开 https://www.fjlib.net/ 点右上角“登录”）。
  3. 在登录页里本人输入读者证号或手机号和密码，按提示完成验证码（如出现）。
  4. 登录后重新打开读秀入口链接，确认能进入读秀并看到搜索框。
  5. 登录状态会留在内置浏览器的会话里，之后运行本 Skill 不需要重复登录，直到过期。
- 凭据存储：账号和密码只保存在 WorkBuddy 内置浏览器的登录会话里，由用户在登录页本人输入；本 Skill 不读取、不记录、不导出账号、密码、验证码或 Cookie。
- 验证方式：打开读秀入口后落点在 `duxiu.com` 检索页、能看到搜索框；或在环境检查里 `fjlib-reader-session` 探测为 `ready`。
- 找不回账号或密码：
  - 读者证号找回：https://s.fjlib.net:6443/interlibSSO/newlogin/query_reader.html ，或微信公众号“福建省图书馆” → 微服务大厅 → 办证服务 → 证号查询。
  - 密码重置：https://s.fjlib.net:6443/interlibSSO/newlogin/reset_pwd.html ；重置后密码为生日年月日的后 6 位（例如 1988 年 8 月 8 日为 880808），不是身份证后 6 位。
  - 上述入口来自官网“常见问题”与“数字服务”页面（2026-12-31 核验）；页面改版时以官网“读者服务”栏目为准。
- 过期、权限处理：登录过期时本 Skill 会把登录页让给用户重新登录；提示无权限时先核对读者证类型与是否开通远程访问，仍不行联系馆方咨询电话 0591-87592022 或参考咨询 0591-87600262（官网“常见问题”页公布）。
- 轮换和撤销：需要退出时在官网右上角退出登录；换密码用上面的密码重置入口；换设备或借出电脑时，在 WorkBuddy 内置浏览器里清除 `fjlib.net` 与 `s.fjlib.net` 的站点数据（Cookie/站点存储）即可让会话失效。
- 核验日期：2026-12-31（官网公开页面与馆方公开接口实测；登录后的读秀检索页未实测）。

## 4. 环境检查怎么读

- 运行 `python scripts/check_environment.py` 时，两个浏览器侧的检查（`inapp-browser-probe`、`fjlib-session-probe`）靠主流程先做只读探测，再把结果通过 `--probe-results` 传进来：浏览器探针来自 `browsers_list`，登录探针来自打开读秀入口后的落点。
- 输出状态：
  - `ready`：全部就绪，直接检索，不展示本指南。
  - `needs_setup`：只把输出里列出的缺失项按上面对应小节告诉用户；其余已通过的项不重复讲。
  - `partial`：核心可用、部分可选能力缺失，继续流程并写明限制。
  - `unavailable`：配置在但服务或认证异常，按输出里的降级说明处理。
- 检查器本身只读：不登录、不安装、不修改任何配置，也不输出凭据的值。
- 没传 `--probe-results` 时，两个浏览器侧检查会显示 `unavailable` 且原因码为 `probe_required`；这不是故障，先做主流程里的只读探测，再带上结果文件重跑即可。
