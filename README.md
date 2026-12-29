# 影视飓风 Club 自动签到

通过 GitHub Actions 每天自动完成影视飓风 Club 微信小程序签到，失败时邮件通知。

> [!IMPORTANT]
> 禁止使用此项目进行任何违法违规活动，本项目仅供学习用途。
>
> It is strictly prohibited to use this project for any illegal or non-compliant activities. This project is solely for learning purposes.

## 本版优化（相对上游原版）

- **签到活动 ID 动态获取**：每次运行先从 `show_checkin_page_v2.json` 拿当前活动 ID，活动换期不再因为写死的 `checkinId` 失效；获取失败才用兜底 ID，也可在仓库 Variables 里设置 `CHECKIN_ID` 强制指定。
- **每天跑两次**：北京时间 08:17 主跑、13:23 兜底补跑（避开整点，减少 GitHub 定时延迟/丢弃）；已签到会自动识别跳过，不会重复签到。
- **失败原因说人话**：凭证失效会明确提示“凭证已失效，请重新抓包更新 Secret”，不再只报 `invalid session`；结果同步写入 Actions 运行页面的 Summary。
- **凭证粘贴容错**：Secret 里误带空格、换行、引号或 URL 编码会自动清理；`update_token.py` 能解析含非十六进制字符的 token、单引号和 URL 编码过的抓包文本（原版会把 token 截断）。
- **已签到判断更全**：同时覆盖返回码和“已签到/已达最大参与次数”文案两种情况。
- 签到后顺带显示当前积分；手动运行可选 `check` 模式，只验证凭证不真正签到。

## 使用方式

### 1. Fork 本仓库（或复制为自己的私有仓库）

点击右上角 **Fork**，将仓库复制到自己的 GitHub 账号下。私有仓库同样可以跑（Actions 免费额度足够），且不公开暴露。

### 2. 抓包获取凭证

在微信小程序中打开签到页面，用抓包工具（如 Stream）捕获请求，找到 `checkinV2.json` 这条请求，取出：

- **`ACCESS_TOKEN`**：URL 参数中的 `access_token` 值
- **`SESSION_ID`**：请求头 `Extra-Data` 中的 `sid` 字段值

### 3. 配置 GitHub Secrets

进入自己仓库 **Settings → Secrets and variables → Actions**，添加：

| Secret | 说明 |
|--------|------|
| `ACCESS_TOKEN` | 步骤 2 中获取的 access_token |
| `SESSION_ID` | 步骤 2 中获取的 sid |

凭证等于登录态，只能填进自己仓库的 Secrets，不要发给任何人、不要提交进代码。

### 4. 启用 Actions

Fork 的仓库默认不运行 workflow。进入 **Actions** 标签页，点击 **I understand my workflows, go ahead and enable them**，再进入 **Daily Check-in** 确认已启用。

启用后每天北京时间 08:17 和 13:23 各自动执行一次（GitHub 定时任务通常会延迟）。也可在 **Actions → Daily Check-in → Run workflow** 手动触发验证；只想验证凭证不签到时，mode 选 `check`。

## 凭证过期

Token 大约每隔几天就会过期。过期时签到失败、GitHub 发邮件通知，日志会写明“凭证已失效”。重新抓包，更新两个 Secret 即可。

也可用一键脚本更新（需已安装并登录 [GitHub CLI](https://cli.github.com/)，且在仓库目录下运行）：

```bash
python update_token.py
```

运行后粘贴抓包的 URL（含 `access_token`）和 `Extra-Data` 行即可，脚本读到这两个值后会自动结束。随后先用新凭证运行一次签到验证，验证通过后才会更新 GitHub Secrets 并写入本地 `.env`；验证失败则不做任何改动。

## 邮件查询今日状态（/check 指令）

配好 `MAIL_USERNAME` / `MAIL_PASSWORD`（邮箱 SMTP/IMAP 授权码）/ `MAIL_TO` 三个 Secret，
并在邮箱设置里开启 IMAP 服务后（QQ 邮箱：设置 → 账户 → POP3/IMAP/SMTP 服务 → 开启 IMAP），
用自己的邮箱给自己发一封主题为 `/check 影视飓风` 的邮件。
`.github/workflows/check-command.yml` 每 10 分钟查一次收件箱（GitHub 定时可能延迟），
只认本人发的指令：今天已签到就回邮件汇报已签到，未签到则补签后汇报，
邮件里带当前剩余积分总值。处理过的指令邮件会被打上星标，不会重复执行。

## 排查

| 日志提示 | 原因 | 处理 |
|----------|------|------|
| 缺少 ACCESS_TOKEN 或 SESSION_ID | Secrets 没配或配错仓库 | 按步骤 3 检查两个 Secret |
| 凭证已失效（invalid session） | token/sid 过期或填错 | 重新抓包更新两个 Secret |
| 今日已签到，跳过 | 今天已经签过 | 正常，无需处理 |
| 接口返回非 JSON / HTTP 4xx | 被风控拦截或服务异常 | 等下一次定时任务，或手动 Run workflow |
| Actions 里没有任何运行记录 | workflow 未启用 | 按步骤 4 启用 Actions |

## 本地运行

```bash
pip install ".[dev]"

# 创建 .env 文件
echo "ACCESS_TOKEN=your_token" > .env
echo "SESSION_ID=your_sid" >> .env

python checkin.py          # 真正签到
python checkin.py --check  # 只验证凭证
python checkin.py --status # 查今日状态（未签则补签）并邮件汇报积分
```

## 开发

```bash
pip install ".[dev]"
pytest tests/
```
