from unittest.mock import patch

import command_poll

ALLOWED = {"me@qq.com"}


def test_is_command_accepts_own_check_mail():
    assert command_poll.is_command("me@qq.com", "/check 影视飓风", ALLOWED)
    assert command_poll.is_command("Black <ME@qq.com>", " /check 飓风 ", ALLOWED)


def test_is_command_rejects_other_senders():
    assert not command_poll.is_command("someone@qq.com", "/check 影视飓风", ALLOWED)
    assert not command_poll.is_command("", "/check 影视飓风", ALLOWED)


def test_is_command_rejects_report_mail_and_unrelated():
    # 脚本自己的汇报邮件不能被当成指令，避免死循环
    assert not command_poll.is_command(
        "me@qq.com", "【影视飓风 Club】今日签到状态：已签到", ALLOWED
    )
    assert not command_poll.is_command("me@qq.com", "普通邮件", ALLOWED)
    # 全角斜杠也认；但 /check 小黑盒 是其他指令，不能误触发
    assert command_poll.is_command("me@qq.com", "／check 影视飓风", ALLOWED)
    assert not command_poll.is_command("me@qq.com", "/check 小黑盒", ALLOWED)
    assert not command_poll.is_command("me@qq.com", "/check", ALLOWED)


def test_build_status_email_already_signed():
    subject, body = command_poll.build_status_email(
        {"result": "今日已签到，无需重复签到", "newly_signed": False, "points": 456}
    )
    assert "已签到" in subject
    assert "今日已签到成功" in body
    assert "当前剩余积分总值: 456" in body


def test_build_status_email_newly_signed_and_no_points():
    subject, body = command_poll.build_status_email(
        {"result": "签到成功，获得: 10积分", "newly_signed": True, "points": None}
    )
    assert "补签成功" in subject
    assert "已补签成功" in body
    assert "未获取到" in body


class FakeIMAP:
    def __init__(self, messages):
        # messages: {id: (flags_bytes, header_bytes)}
        self.messages = messages
        self.flagged = []

    def search(self, charset, criterion):
        return "OK", [b" ".join(self.messages.keys())]

    def fetch(self, msg_id, spec):
        flags, headers = self.messages[msg_id]
        return "OK", [(b"1 (FLAGS (" + flags + b") BODY[HEADER] {0}", headers), b")"]

    def store(self, msg_id, command, flags):
        self.flagged.append(msg_id)
        return "OK", [b""]


def _headers(frm, subject):
    return f"From: {frm}\r\nSubject: {subject}\r\n\r\n".encode()


def test_handle_commands_replies_once_and_flags(monkeypatch):
    monkeypatch.setenv("ACCESS_TOKEN", "tok")
    monkeypatch.setenv("SESSION_ID", "sid")
    monkeypatch.delenv("CHECKIN_ID", raising=False)
    imap = FakeIMAP({
        b"1": (b"", _headers("me@qq.com", "/check 影视飓风")),
        b"2": (b"\\Flagged", _headers("me@qq.com", "/check 影视飓风")),
        b"3": (b"", _headers("other@qq.com", "/check 影视飓风")),
    })
    outcome = {"result": "今日已签到，无需重复签到", "newly_signed": False, "points": 99}
    with patch("command_poll.checkin.do_checkin", return_value=outcome) as mock_do, \
            patch("command_poll.checkin.send_email", return_value=True) as mock_send:
        assert command_poll.handle_commands(imap, ALLOWED) is True
    mock_do.assert_called_once()
    assert mock_do.call_args.kwargs["notify"] is False
    mock_send.assert_called_once()
    assert "当前剩余积分总值: 99" in mock_send.call_args.args[1]
    assert imap.flagged == [b"1"]


def test_handle_commands_no_command(monkeypatch):
    imap = FakeIMAP({b"1": (b"", _headers("me@qq.com", "hello"))})
    with patch("command_poll.checkin.do_checkin") as mock_do:
        assert command_poll.handle_commands(imap, ALLOWED) is False
    mock_do.assert_not_called()


def test_main_skips_when_mail_not_configured(monkeypatch, capsys):
    monkeypatch.delenv("MAIL_USERNAME", raising=False)
    monkeypatch.delenv("MAIL_PASSWORD", raising=False)
    command_poll.main()
    assert "跳过" in capsys.readouterr().out
