import subprocess


def test_toast_passes_message_as_data_without_shell(monkeypatch) -> None:
    from app.jobs.notifications import windows_notifier

    calls = []

    def capture(args, **kwargs):
        calls.append((args, kwargs))
        return subprocess.CompletedProcess(args, 0)

    monkeypatch.setattr(subprocess, "run", capture)
    windows_notifier('数据失败; $(not-a-command) "quoted"')
    args, options = calls[0]
    assert args[-1] == '数据失败; $(not-a-command) "quoted"'
    assert "-File" in args
    assert not options.get("shell", False)
    assert options["timeout"] <= 15
