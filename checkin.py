"""影视飓风 Club 微信小程序自动签到。

优化点（相对上游原版）：
- 签到活动 ID 每次运行时从 show_checkin_page_v2.json 动态获取，
  活动换期不再因为写死的 checkinId 失效（环境变量 CHECKIN_ID 可强制指定）。
- 已签到判断覆盖 code=1000030071 和 msg/desc 文案两种返回。
- 凭证失效（invalid session 等）单独报错并说明要重新抓包，
  不再只打印一串看不懂的 code。
- ACCESS_TOKEN / SESSION_ID 自动清理粘贴时带入的空格、换行、引号和 URL 编码。
- 网络/5xx 自动重试；非 JSON 返回（被风控拦截等）给出明确提示。
- 签到后顺带查询当前积分；结果写入 GitHub Actions Summary。
- 支持 --check 只验证凭证和活动状态，不真正签到。
- 支持 --status 查询今日签到状态（未签到则补签），并强制发邮件汇报积分余额；
  command_poll.py 用它实现邮件指令「/check 影视飓风」。
"""
import argparse
import json
import smtplib
from email.message import EmailMessage
import os
import random
import re
import string
import sys
import time
from datetime import datetime, timedelta, timezone
from urllib.parse import unquote

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

API_BASE = "https://h5.youzan.com"
CHECKIN_URL = f"{API_BASE}/wscump/checkin/checkinV2.json"
SHOW_PAGE_URL = f"{API_BASE}/wscump/checkin/show_checkin_page_v2.json"
POINTS_URL = f"{API_BASE}/wscump/integral/user_points.json"
APP_ID = "wx92782ef90ebc836d"
KDT_ID = "149536603"
# 兜底活动 ID：动态获取失败（且不是凭证问题）时才用，可用环境变量 CHECKIN_ID 覆盖。
FALLBACK_CHECKIN_ID = "6287727"
CHECKIN_ID = FALLBACK_CHECKIN_ID
USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/132.0.0.0 Safari/537.36 "
    "MicroMessenger/7.0.20.1781(0x6700143B) NetType/WIFI "
    "MiniProgramEnv/Mac MacWechat/WMPF MacWechat/3.8.7(0x13080712) "
    "UnifiedPCMacWechat(0xf2641702) XWEB/18788"
)

ALREADY_CHECKED_CODE = 1000030071
ALREADY_CHECKED_RE = re.compile(r"已签到|已经签到|重复签到|已达最大参与次数")
AUTH_ERROR_RE = re.compile(
    r"invalid session|access_token|token|登录|授权|未登录|session", re.IGNORECASE
)

EXIT_OK = 0
EXIT_FAILED = 1
EXIT_CREDENTIAL = 2  # 凭证缺失/失效，需要重新抓包

# Session 复用连接并保留服务端 Set-Cookie；对 5xx 和连接错误自动重试。
_session = requests.Session()
_retry = Retry(
    total=3,
    backoff_factor=1,
    status_forcelist=[429, 500, 502, 503, 504],
    allowed_methods=["GET"],
)
_session.mount("https://", HTTPAdapter(max_retries=_retry))


class CheckinError(Exception):
    """签到失败，exit_code 区分普通失败和凭证失效。"""

    def __init__(self, message: str, exit_code: int = EXIT_FAILED):
        super().__init__(message)
        self.exit_code = exit_code


def clean_credential(value: str | None) -> str:
    """清理粘贴凭证时常见的空格、换行、引号和 URL 编码。"""
    if not value:
        return ""
    cleaned = value.strip().strip("\"'").strip()
    if "%" in cleaned:
        cleaned = unquote(cleaned).strip()
    # 只取第一段非空白内容，防止把整行抓包文本误填进 Secret。
    parts = cleaned.split()
    return parts[0] if parts else ""


def beijing_now() -> str:
    tz = timezone(timedelta(hours=8))
    return datetime.now(tz).strftime("%Y-%m-%d %H:%M:%S")


def build_extra_data(sid: str) -> str:
    ftime = int(time.time() * 1000)
    uuid = "".join(random.choices(string.ascii_letters, k=15)) + str(ftime)
    return json.dumps(
        {
            "is_weapp": 1,
            "sid": sid,
            "version": "2.251.7.101",
            "client": "weapp",
            "clientType": "weapp-miniprogram",
            "bizEnv": "wsc",
            "uuid": uuid,
            "ftime": ftime,
        },
        separators=(",", ":"),
    )


def build_headers(sid: str) -> dict:
    return {
        "User-Agent": USER_AGENT,
        "xweb_xhr": "1",
        "Content-Type": "application/json",
        "Referer": f"https://servicewechat.com/{APP_ID}/18/page-frame.html",
        "Extra-Data": build_extra_data(sid),
    }


def _normalize_code(body: dict) -> int | None:
    try:
        return int(body.get("code"))
    except (TypeError, ValueError):
        return None


def _error_text(body: dict) -> str:
    data = body.get("data") if isinstance(body.get("data"), dict) else {}
    parts = [str(body.get("msg") or ""), str(data.get("desc") or "")]
    return " ".join(p for p in parts if p).strip()


def _request_json(url: str, access_token: str, sid: str, extra_params: dict | None = None) -> dict:
    params = {"app_id": APP_ID, "kdt_id": KDT_ID, "access_token": access_token}
    if extra_params:
        params.update(extra_params)
    try:
        resp = _session.get(url, params=params, headers=build_headers(sid), timeout=30)
    except requests.RequestException as e:
        raise CheckinError(f"网络请求失败（{type(e).__name__}），稍后会自动重试下一次定时任务") from e
    if resp.status_code != 200:
        raise CheckinError(f"接口返回 HTTP {resp.status_code}，可能被风控拦截或服务异常")
    try:
        body = resp.json()
    except ValueError as e:
        snippet = (resp.text or "")[:120].replace(access_token, "***").replace(sid, "***")
        raise CheckinError(f"接口返回非 JSON 内容（可能被风控拦截）：{snippet!r}") from e
    if not isinstance(body, dict):
        raise CheckinError("接口返回格式异常")
    return body


def _raise_if_auth_error(body: dict) -> None:
    text = _error_text(body)
    if _normalize_code(body) != 0 and AUTH_ERROR_RE.search(text):
        raise CheckinError(
            f"凭证已失效（{text}）。请重新抓包，更新 ACCESS_TOKEN 和 SESSION_ID 两个 Secret。",
            exit_code=EXIT_CREDENTIAL,
        )


def fetch_checkin_id(access_token: str, sid: str) -> str | None:
    """动态获取当前签到活动 ID；凭证失效直接抛错，其他失败返回 None 走兜底。"""
    try:
        body = _request_json(SHOW_PAGE_URL, access_token, sid)
    except CheckinError:
        raise
    _raise_if_auth_error(body)
    if _normalize_code(body) != 0:
        print(f"获取签到活动失败（code={body.get('code')} msg={body.get('msg')}），改用兜底活动 ID")
        return None
    data = body.get("data") or {}
    checkin_id = data.get("checkinId") or data.get("checkin_id")
    if checkin_id:
        print(f"当前签到活动 ID: {checkin_id}（isShow={data.get('isShow')}）")
        return str(checkin_id)
    print("签到活动接口未返回 checkinId，改用兜底活动 ID")
    return None


def fetch_points(access_token: str, sid: str):
    """查询积分只作展示，失败不影响签到结果。"""
    try:
        body = _request_json(POINTS_URL, access_token, sid)
        data = body.get("data") or {}
        points = data.get("current_points", data.get("real_points"))
        if _normalize_code(body) == 0 and points is not None:
            print(f"当前积分: {points}")
            return points
    except CheckinError:
        pass
    return None


SMTP_HOSTS = {
    "qq.com": "smtp.qq.com",
    "foxmail.com": "smtp.qq.com",
    "163.com": "smtp.163.com",
    "126.com": "smtp.126.com",
    "gmail.com": "smtp.gmail.com",
    "outlook.com": "smtp.office365.com",
    "hotmail.com": "smtp.office365.com",
}


def send_email(subject: str, body: str) -> bool:
    """通过 SMTP 发通知邮件；未配置 MAIL_USERNAME/MAIL_PASSWORD 时跳过。

    MAIL_PASSWORD 是邮箱的 SMTP 授权码（QQ/163 在邮箱设置里生成），不是登录密码。
    发信失败只打印警告，不影响签到结果。
    """
    username = clean_credential(os.environ.get("MAIL_USERNAME"))
    password = clean_credential(os.environ.get("MAIL_PASSWORD"))
    if not username or not password:
        return False
    mail_to = clean_credential(os.environ.get("MAIL_TO")) or username
    domain = username.rsplit("@", 1)[-1].lower()
    host = clean_credential(os.environ.get("MAIL_SMTP_HOST")) or SMTP_HOSTS.get(domain, f"smtp.{domain}")
    port = int(clean_credential(os.environ.get("MAIL_SMTP_PORT")) or 465)
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = username
    msg["To"] = mail_to
    msg.set_content(body)
    try:
        with smtplib.SMTP_SSL(host, port, timeout=20) as smtp:
            smtp.login(username, password)
            smtp.send_message(msg)
        print(f"通知邮件已发送到 {mail_to}")
        return True
    except Exception as e:  # noqa: BLE001 - 邮件失败不能拖垮签到
        print(f"警告: 通知邮件发送失败（{type(e).__name__}: {e}），请检查 MAIL_* Secret")
        return False


def notify_result(result: str, newly_signed: bool, points=None, force: bool = False) -> None:
    """按 MAIL_NOTIFY_MODE 发结果邮件：always=每次都发，new=只在真正签到时发。

    force=True 时忽略模式限制必发（--status 主动查询时用）。
    """
    mode = (clean_credential(os.environ.get("MAIL_NOTIFY_MODE")) or "always").lower()
    if not force and (mode == "off" or (mode == "new" and not newly_signed)):
        return
    lines = [
        "影视飓风 Club 自动签到结果",
        "",
        f"结果: {result}",
        f"时间（北京时间）: {beijing_now()}",
    ]
    if points is not None:
        lines.append(f"当前剩余积分总值: {points}")
    else:
        lines.append("当前剩余积分总值: 未获取到（积分接口暂时无返回）")
    lines += ["", "本邮件由 GitHub Actions 自动签到脚本发送。"]
    send_email(f"【影视飓风 Club】{result}", "\n".join(lines))


def _write_summary(text: str) -> None:
    summary_file = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary_file:
        try:
            with open(summary_file, "a", encoding="utf-8") as f:
                f.write(f"## 影视飓风 Club 签到\n\n- 时间（北京时间）: {beijing_now()}\n- 结果: {text}\n")
        except OSError:
            pass


def do_checkin(
    access_token: str,
    sid: str,
    checkin_id: str | None = None,
    check_only: bool = False,
    notify: bool = True,
    force_notify: bool = False,
) -> dict:
    """执行签到（已签到则跳过），返回 {result, newly_signed, points}。"""
    access_token = clean_credential(access_token)
    sid = clean_credential(sid)
    if not access_token or not sid:
        raise CheckinError(
            "缺少 ACCESS_TOKEN 或 SESSION_ID，请检查 GitHub Secrets 是否已配置",
            exit_code=EXIT_CREDENTIAL,
        )
    # 只打印长度，方便发现粘贴截断，又不泄露凭证内容。
    print(f"[{beijing_now()} 北京时间] 开始签到（token 长度 {len(access_token)}，sid 长度 {len(sid)}）")

    resolved_id = checkin_id or fetch_checkin_id(access_token, sid) or FALLBACK_CHECKIN_ID
    if check_only:
        print(f"凭证有效，签到活动 ID: {resolved_id}（--check 模式，未真正签到）")
        _write_summary("凭证验证通过（未签到）")
        return {"result": "凭证有效（未签到）", "newly_signed": False, "points": None}

    body = _request_json(CHECKIN_URL, access_token, sid, {"checkinId": resolved_id})
    code = _normalize_code(body)
    text = _error_text(body)
    data = body.get("data") if isinstance(body.get("data"), dict) else {}

    if code == ALREADY_CHECKED_CODE or ALREADY_CHECKED_RE.search(text):
        print("今日已签到，跳过")
        _write_summary("今日已签到")
        points = fetch_points(access_token, sid)
        result = "今日已签到，无需重复签到"
        if notify:
            notify_result(result, newly_signed=False, points=points, force=force_notify)
        return {"result": result, "newly_signed": False, "points": points}

    _raise_if_auth_error(body)

    if code != 0 or not data.get("success"):
        raise CheckinError(f"签到失败: code={body.get('code')} msg={text or body.get('msg')}")

    awards = data.get("list") or []
    titles = [
        award.get("infos", {}).get("title", "奖励")
        for award in awards
        if isinstance(award, dict)
    ]
    if titles:
        for title in titles:
            print(f"签到成功！获得: {title}")
        result = f"签到成功，获得: {', '.join(titles)}"
    else:
        print("签到成功！")
        result = "签到成功"
    _write_summary(result)
    points = fetch_points(access_token, sid)
    if notify:
        notify_result(result, newly_signed=True, points=points, force=force_notify)
    return {"result": result, "newly_signed": True, "points": points}


def _load_env(env_file: str = "") -> None:
    if not env_file:
        env_file = os.path.join(os.path.dirname(str(__file__)), ".env")
    if not os.path.exists(env_file):
        return
    with open(env_file) as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, _, value = line.partition("=")
                value = value.split(" #")[0].strip()
                os.environ.setdefault(key.strip(), value)


_load_env()


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="影视飓风 Club 自动签到")
    parser.add_argument("--check", action="store_true", help="只验证凭证和活动状态，不真正签到")
    parser.add_argument(
        "--status",
        action="store_true",
        help="查询今日签到状态（未签到则补签），并强制发邮件汇报积分余额",
    )
    args = parser.parse_args(argv)

    access_token = clean_credential(os.environ.get("ACCESS_TOKEN"))
    sid = clean_credential(os.environ.get("SESSION_ID"))
    if not access_token or not sid:
        print("错误: 缺少 ACCESS_TOKEN 或 SESSION_ID 环境变量（GitHub Secrets 未配置或为空）")
        _write_summary("失败：缺少 ACCESS_TOKEN 或 SESSION_ID")
        sys.exit(EXIT_CREDENTIAL)
    checkin_id = clean_credential(os.environ.get("CHECKIN_ID")) or None
    try:
        outcome = do_checkin(
            access_token,
            sid,
            checkin_id=checkin_id,
            check_only=args.check and not args.status,
            force_notify=args.status,
        )
        if args.status:
            points = outcome["points"]
            print(f"今日签到状态: {outcome['result']}")
            print(f"当前剩余积分总值: {points if points is not None else '未获取到'}")
    except CheckinError as e:
        print(f"错误: {e}")
        _write_summary(f"失败：{e}")
        send_email("【影视飓风 Club】签到失败", f"自动签到失败：{e}\n时间（北京时间）: {beijing_now()}")
        sys.exit(e.exit_code)


if __name__ == "__main__":
    main()
