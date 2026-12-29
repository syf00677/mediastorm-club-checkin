"""邮件指令轮询：收到自己发的「/check 影视飓风」邮件后，汇报今日签到状态和积分。

用法（GitHub Actions 定时运行，见 .github/workflows/check-command.yml）：
- 用自己的邮箱给自己发一封邮件，主题写：/check 影视飓风
- 本脚本每 10 分钟查一次收件箱，只认 MAIL_USERNAME / MAIL_TO 本人发的指令，
  处理后给指令邮件打星标（\\Flagged），避免重复执行；
- 查询走 checkin.do_checkin：今天已签到就汇报已签到，未签到则顺手补签，
  然后回一封邮件说明今日状态和当前剩余积分总值。

需要邮箱开启 IMAP 服务（QQ 邮箱：设置 → 账户 → POP3/IMAP/SMTP 服务 → 开启 IMAP），
MAIL_PASSWORD 填 SMTP/IMAP 授权码，不是登录密码。
未配置邮箱或登录失败时只打印日志并以 0 退出，避免定时任务每 10 分钟发失败邮件。
"""
import email
import imaplib
import os
import sys
from datetime import datetime, timedelta, timezone
from email.header import decode_header
from email.utils import parseaddr, parsedate_to_datetime

import checkin

IMAP_HOSTS = {
    "qq.com": "imap.qq.com",
    "foxmail.com": "imap.qq.com",
    "163.com": "imap.163.com",
    "126.com": "imap.126.com",
    "gmail.com": "imap.gmail.com",
    "outlook.com": "outlook.office365.com",
    "hotmail.com": "outlook.office365.com",
}

# 只处理最近 48 小时内的指令，防止首次运行时翻出很久以前的同名邮件。
MAX_COMMAND_AGE = timedelta(hours=48)
# 每次只看收件箱最近这么多封，足够覆盖 10 分钟轮询间隔。
SCAN_LIMIT = 50


def _decode(value: str | None) -> str:
    if not value:
        return ""
    parts = []
    for chunk, charset in decode_header(value):
        if isinstance(chunk, bytes):
            try:
                parts.append(chunk.decode(charset or "utf-8", errors="replace"))
            except LookupError:  # unknown-8bit 等非标准 charset
                parts.append(chunk.decode("utf-8", errors="replace"))
        else:
            parts.append(chunk)
    return "".join(parts).strip()


def is_command(from_header: str | None, subject: str | None, allowed: set[str]) -> bool:
    """判断一封邮件是不是本人发的 /check 指令。"""
    sender = parseaddr(from_header or "")[1].strip().lower()
    if not sender or sender not in allowed:
        return False
    text = _decode(subject)
    # 脚本自己发的汇报邮件主题以【影视飓风 Club】开头，绝不能当指令，避免死循环。
    if text.startswith("【影视飓风 Club】"):
        return False
    lowered = text.lower().replace("／", "/")
    # 必须带「影视飓风/飓风」，避免和 /check 小黑盒 等其他指令互相误触发。
    return "/check" in lowered and ("飓风" in text or "checkin" in lowered)


def _is_recent(date_header: str | None) -> bool:
    try:
        sent_at = parsedate_to_datetime(date_header or "")
    except (TypeError, ValueError):
        return True  # 解析不了日期就不拦，靠星标防重复
    if sent_at is None:
        return True
    if sent_at.tzinfo is None:
        sent_at = sent_at.replace(tzinfo=timezone.utc)
    return datetime.now(timezone.utc) - sent_at <= MAX_COMMAND_AGE


def build_status_email(outcome: dict) -> tuple[str, str]:
    """把 do_checkin 的结果拼成汇报邮件的（主题, 正文）。"""
    if outcome["newly_signed"]:
        status = f"刚才还没签到，已补签成功（{outcome['result']}）"
        subject = "【影视飓风 Club】今日签到状态：已补签成功"
    else:
        status = "今日已签到成功，无需重复签到"
        subject = "【影视飓风 Club】今日签到状态：已签到"
    points = outcome.get("points")
    points_line = (
        f"当前剩余积分总值: {points}"
        if points is not None
        else "当前剩余积分总值: 未获取到（积分接口暂时无返回）"
    )
    body = "\n".join(
        [
            "影视飓风 Club 今日签到状态",
            "",
            f"今日签到: {status}",
            points_line,
            f"查询时间（北京时间）: {checkin.beijing_now()}",
            "",
            "本邮件由「/check 影视飓风」邮件指令触发，GitHub Actions 自动发送。",
        ]
    )
    return subject, body


def _allowed_senders() -> set[str]:
    allowed = set()
    for key in ("MAIL_USERNAME", "MAIL_TO"):
        value = checkin.clean_credential(os.environ.get(key)).lower()
        if value:
            allowed.add(value)
    return allowed


def find_command_ids(imap: imaplib.IMAP4_SSL, allowed: set[str]) -> list[bytes]:
    """返回收件箱里未处理（未打星标）的本人 /check 指令邮件 id 列表。"""
    status, data = imap.search(None, "ALL")
    if status != "OK" or not data or not data[0]:
        return []
    ids = data[0].split()[-SCAN_LIMIT:]
    commands = []
    from_self = 0
    subject_match = 0
    for msg_id in ids:
        status, fetched = imap.fetch(
            msg_id, "(FLAGS BODY.PEEK[HEADER.FIELDS (FROM SUBJECT DATE)])"
        )
        if status != "OK" or not fetched:
            continue
        flags = b""
        header_bytes = b""
        for item in fetched:
            if isinstance(item, tuple):
                flags += item[0] or b""
                header_bytes += item[1] or b""
        headers = email.message_from_bytes(header_bytes)
        sender = parseaddr(headers.get("From") or "")[1].strip().lower()
        if sender in allowed:
            from_self += 1
        if "/check" in _decode(headers.get("Subject")).lower().replace("／", "/"):
            subject_match += 1
        if b"\\Flagged" in flags:
            continue  # 已处理过
        if is_command(headers.get("From"), headers.get("Subject"), allowed) and _is_recent(
            headers.get("Date")
        ):
            commands.append(msg_id)
    # 诊断计数（不打印邮件内容）：区分邮件没到、发件人不匹配、主题不匹配。
    print(
        f"收件箱扫描 {len(ids)} 封：本人发的 {from_self} 封，"
        f"主题带 /check 的 {subject_match} 封，待处理指令 {len(commands)} 封"
    )
    return commands


def handle_commands(imap: imaplib.IMAP4_SSL, allowed: set[str]) -> bool:
    """处理待办指令：只回一封汇报邮件，全部指令打星标。返回是否处理了指令。"""
    command_ids = find_command_ids(imap, allowed)
    if not command_ids:
        print("没有新的 /check 指令邮件")
        return False
    print(f"发现 {len(command_ids)} 封 /check 指令邮件，开始查询签到状态")
    access_token = checkin.clean_credential(os.environ.get("ACCESS_TOKEN"))
    sid = checkin.clean_credential(os.environ.get("SESSION_ID"))
    try:
        if not access_token or not sid:
            raise checkin.CheckinError(
                "缺少 ACCESS_TOKEN 或 SESSION_ID，请检查 GitHub Secrets",
                exit_code=checkin.EXIT_CREDENTIAL,
            )
        outcome = checkin.do_checkin(
            access_token,
            sid,
            checkin_id=checkin.clean_credential(os.environ.get("CHECKIN_ID")) or None,
            notify=False,  # 汇报邮件由本脚本统一发，避免和定时签到通知混在一起
        )
        subject, body = build_status_email(outcome)
    except checkin.CheckinError as e:
        subject = "【影视飓风 Club】今日签到状态：查询失败"
        body = (
            f"查询今日签到状态失败：{e}\n"
            f"查询时间（北京时间）: {checkin.beijing_now()}\n"
        )
    sent = checkin.send_email(subject, body)
    for msg_id in command_ids:
        imap.store(msg_id, "+FLAGS", "\\Flagged")
    print("指令已处理，汇报邮件" + ("已发送" if sent else "发送失败，请检查 MAIL_* Secret"))
    return True


def main() -> None:
    username = checkin.clean_credential(os.environ.get("MAIL_USERNAME"))
    password = checkin.clean_credential(os.environ.get("MAIL_PASSWORD"))
    if not username or not password:
        print("未配置 MAIL_USERNAME / MAIL_PASSWORD，跳过邮件指令轮询")
        return
    domain = username.rsplit("@", 1)[-1].lower()
    host = checkin.clean_credential(os.environ.get("MAIL_IMAP_HOST")) or IMAP_HOSTS.get(
        domain, f"imap.{domain}"
    )
    try:
        with imaplib.IMAP4_SSL(host, 993, timeout=30) as imap:
            imap.login(username, password)
            imap.select("INBOX")
            handle_commands(imap, _allowed_senders())
    except Exception as e:  # noqa: BLE001 - 定时轮询失败不能每 10 分钟刷失败邮件
        print(
            f"警告: 邮件指令轮询失败（{type(e).__name__}: {e}）。"
            "请确认邮箱已开启 IMAP 服务、MAIL_PASSWORD 是授权码。"
        )


if __name__ == "__main__":
    main()
    sys.exit(0)
