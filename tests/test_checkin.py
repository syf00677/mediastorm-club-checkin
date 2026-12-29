import json
import os
from unittest.mock import MagicMock, patch

import pytest

import checkin


def mock_response(body, status_code=200):
    resp = MagicMock()
    resp.status_code = status_code
    resp.json.return_value = body
    resp.text = json.dumps(body)
    return resp


def routed_get(show_body=None, checkin_body=None, points_body=None):
    """按 URL 路由的 _session.get 替身。"""
    show_body = show_body if show_body is not None else {
        "code": 0, "data": {"checkinId": 9999999, "isShow": True}
    }
    points_body = points_body if points_body is not None else {
        "code": 0, "data": {"current_points": 123}
    }
    calls = []

    def fake_get(url, params=None, headers=None, timeout=None):
        calls.append((url, params))
        if "show_checkin_page" in url:
            return mock_response(show_body)
        if "user_points" in url:
            return mock_response(points_body)
        return mock_response(checkin_body)

    return fake_get, calls


def test_build_extra_data_contains_required_fields():
    result = json.loads(checkin.build_extra_data("test_sid"))
    assert result["is_weapp"] == 1
    assert result["sid"] == "test_sid"
    assert result["client"] == "weapp"
    assert result["bizEnv"] == "wsc"
    assert isinstance(result["ftime"], int)
    assert isinstance(result["uuid"], str)


def test_build_extra_data_uuid_contains_ftime():
    result = json.loads(checkin.build_extra_data("test_sid"))
    assert str(result["ftime"]) in result["uuid"]


def test_build_headers_contains_required_keys():
    headers = checkin.build_headers("test_sid")
    assert "User-Agent" in headers
    assert headers["xweb_xhr"] == "1"
    assert headers["Content-Type"] == "application/json"
    assert "Extra-Data" in headers
    assert headers["Referer"] == "https://servicewechat.com/wx92782ef90ebc836d/18/page-frame.html"


def test_build_headers_extra_data_is_valid_json():
    headers = checkin.build_headers("test_sid")
    data = json.loads(headers["Extra-Data"])
    assert data["sid"] == "test_sid"


@pytest.mark.parametrize("raw,expected", [
    ("  abc123\n", "abc123"),
    ('"abc123"', "abc123"),
    ("'abc123'", "abc123"),
    ("abc%2B123", "abc+123"),
    ("", ""),
    (None, ""),
])
def test_clean_credential(raw, expected):
    assert checkin.clean_credential(raw) == expected


def test_do_checkin_success_uses_dynamic_checkin_id(capsys):
    fake_get, calls = routed_get(checkin_body={
        "code": 0,
        "data": {"success": True, "list": [{"infos": {"title": "10积分"}}]},
    })
    with patch("checkin._session.get", side_effect=fake_get):
        checkin.do_checkin("token123", "sid123")
    checkin_calls = [p for url, p in calls if "checkinV2" in url]
    assert checkin_calls[0]["checkinId"] == "9999999"
    captured = capsys.readouterr()
    assert "10积分" in captured.out
    assert "当前积分: 123" in captured.out


def test_do_checkin_falls_back_when_activity_fetch_fails(capsys):
    fake_get, calls = routed_get(
        show_body={"code": 500, "msg": "服务异常"},
        checkin_body={"code": 0, "data": {"success": True, "list": []}},
    )
    with patch("checkin._session.get", side_effect=fake_get):
        checkin.do_checkin("token", "sid")
    checkin_calls = [p for url, p in calls if "checkinV2" in url]
    assert checkin_calls[0]["checkinId"] == checkin.FALLBACK_CHECKIN_ID
    assert "签到成功" in capsys.readouterr().out


def test_do_checkin_invalid_session_is_credential_error():
    fake_get, _ = routed_get(show_body={"code": -1, "msg": "invalid session"})
    with patch("checkin._session.get", side_effect=fake_get):
        with pytest.raises(checkin.CheckinError) as exc_info:
            checkin.do_checkin("bad_token", "sid")
    assert exc_info.value.exit_code == checkin.EXIT_CREDENTIAL
    assert "凭证已失效" in str(exc_info.value)
    assert "重新抓包" in str(exc_info.value)


def test_do_checkin_success_false_raises():
    fake_get, _ = routed_get(checkin_body={"code": 0, "data": {"success": False}})
    with patch("checkin._session.get", side_effect=fake_get):
        with pytest.raises(checkin.CheckinError) as exc_info:
            checkin.do_checkin("token", "sid")
    assert exc_info.value.exit_code == checkin.EXIT_FAILED


def test_do_checkin_already_checked_in_by_code(capsys):
    fake_get, _ = routed_get(checkin_body={
        "code": 1000030071, "msg": "无法参与，已达最大参与次数"
    })
    with patch("checkin._session.get", side_effect=fake_get):
        checkin.do_checkin("token", "sid")
    assert "今日已签到" in capsys.readouterr().out


def test_do_checkin_already_checked_in_by_msg(capsys):
    fake_get, _ = routed_get(checkin_body={
        "code": 0, "msg": "今日已签到", "data": {"success": False, "desc": "已达最大参与次数"}
    })
    with patch("checkin._session.get", side_effect=fake_get):
        checkin.do_checkin("token", "sid")
    assert "今日已签到" in capsys.readouterr().out


def test_do_checkin_null_data_raises():
    fake_get, _ = routed_get(checkin_body={"code": 0, "data": None})
    with patch("checkin._session.get", side_effect=fake_get):
        with pytest.raises(checkin.CheckinError):
            checkin.do_checkin("token", "sid")


def test_do_checkin_check_only_does_not_checkin(capsys):
    fake_get, calls = routed_get(checkin_body={"code": 0, "data": {"success": True}})
    with patch("checkin._session.get", side_effect=fake_get):
        checkin.do_checkin("token", "sid", check_only=True)
    assert not any("checkinV2" in url for url, _ in calls)
    assert "凭证有效" in capsys.readouterr().out


def test_load_env_strips_inline_comments(tmp_path, monkeypatch):
    env_file = tmp_path / ".env"
    env_file.write_text("TEST_INLINE_TOKEN=abc123 # expires monthly\n")
    monkeypatch.delenv("TEST_INLINE_TOKEN", raising=False)
    checkin._load_env(str(env_file))
    assert os.environ.get("TEST_INLINE_TOKEN") == "abc123"


def test_main_missing_access_token_exits(monkeypatch):
    monkeypatch.delenv("ACCESS_TOKEN", raising=False)
    monkeypatch.setenv("SESSION_ID", "sid")
    with pytest.raises(SystemExit) as exc_info:
        checkin.main([])
    assert exc_info.value.code == checkin.EXIT_CREDENTIAL


def test_main_missing_session_id_exits(monkeypatch):
    monkeypatch.setenv("ACCESS_TOKEN", "tok")
    monkeypatch.delenv("SESSION_ID", raising=False)
    with pytest.raises(SystemExit) as exc_info:
        checkin.main([])
    assert exc_info.value.code == checkin.EXIT_CREDENTIAL


def test_main_calls_do_checkin(monkeypatch):
    monkeypatch.setenv("ACCESS_TOKEN", " tok ")
    monkeypatch.setenv("SESSION_ID", "sid")
    monkeypatch.delenv("CHECKIN_ID", raising=False)
    with patch("checkin.do_checkin", return_value={"result": "签到成功", "newly_signed": True, "points": 1}) as mock_checkin:
        checkin.main([])
    mock_checkin.assert_called_once_with(
        "tok", "sid", checkin_id=None, check_only=False, force_notify=False
    )


def test_main_status_forces_notify(monkeypatch, capsys):
    monkeypatch.setenv("ACCESS_TOKEN", "tok")
    monkeypatch.setenv("SESSION_ID", "sid")
    monkeypatch.delenv("CHECKIN_ID", raising=False)
    outcome = {"result": "今日已签到，无需重复签到", "newly_signed": False, "points": 777}
    with patch("checkin.do_checkin", return_value=outcome) as mock_checkin:
        checkin.main(["--status"])
    assert mock_checkin.call_args.kwargs["force_notify"] is True
    out = capsys.readouterr().out
    assert "今日签到状态: 今日已签到" in out
    assert "当前剩余积分总值: 777" in out


def test_do_checkin_returns_outcome_and_force_notify(monkeypatch):
    monkeypatch.setenv("MAIL_NOTIFY_MODE", "new")
    fake_get, _ = routed_get(checkin_body={"code": 1000030071, "msg": "已达最大参与次数"})
    with patch("checkin._session.get", side_effect=fake_get), \
            patch("checkin.send_email", return_value=True) as mock_send:
        outcome = checkin.do_checkin("token", "sid", force_notify=True)
    assert outcome == {
        "result": "今日已签到，无需重复签到", "newly_signed": False, "points": 123
    }
    mock_send.assert_called_once()  # mode=new 本来不发已签到邮件，force 时必发


def test_send_email_skips_when_not_configured(monkeypatch):
    monkeypatch.delenv("MAIL_USERNAME", raising=False)
    monkeypatch.delenv("MAIL_PASSWORD", raising=False)
    assert checkin.send_email("s", "b") is False


def test_send_email_via_qq_smtp(monkeypatch):
    monkeypatch.setenv("MAIL_USERNAME", "me@qq.com")
    monkeypatch.setenv("MAIL_PASSWORD", "authcode")
    monkeypatch.delenv("MAIL_TO", raising=False)
    monkeypatch.delenv("MAIL_SMTP_HOST", raising=False)
    monkeypatch.delenv("MAIL_SMTP_PORT", raising=False)
    sent = {}

    class FakeSMTP:
        def __init__(self, host, port, timeout=None):
            sent["host"], sent["port"] = host, port
        def __enter__(self):
            return self
        def __exit__(self, *a):
            return False
        def login(self, u, p):
            sent["login"] = (u, p)
        def send_message(self, msg):
            sent["subject"] = msg["Subject"]
            sent["to"] = msg["To"]

    with patch("checkin.smtplib.SMTP_SSL", FakeSMTP):
        assert checkin.send_email("签到成功", "正文") is True
    assert sent["host"] == "smtp.qq.com" and sent["port"] == 465
    assert sent["to"] == "me@qq.com"
    assert sent["subject"] == "签到成功"


def test_notify_result_mode_new_skips_already(monkeypatch):
    monkeypatch.setenv("MAIL_NOTIFY_MODE", "new")
    with patch("checkin.send_email") as mock_send:
        checkin.notify_result("今日已签到", newly_signed=False)
        mock_send.assert_not_called()
        checkin.notify_result("签到成功", newly_signed=True)
        mock_send.assert_called_once()
