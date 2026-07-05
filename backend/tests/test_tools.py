import pytest

from app.tools import ToolError, default_registry


def test_default_registry_has_builtin_tools(tmp_path):
    reg = default_registry(tmp_path)
    assert set(reg.names()) == {"run_shell", "run_tests", "read_file", "write_file"}


def test_write_then_read_file(tmp_path):
    reg = default_registry(tmp_path)
    out = reg.execute("write_file", {"path": "notes/hi.txt", "content": "hello"})
    assert "wrote 5 bytes" in out
    assert reg.execute("read_file", {"path": "notes/hi.txt"}) == "hello"


def test_run_shell_executes_in_workspace(tmp_path):
    reg = default_registry(tmp_path)
    reg.execute("write_file", {"path": "a.txt", "content": "x"})
    out = reg.execute("run_shell", {"command": "ls"})
    assert "exit_code: 0" in out
    assert "a.txt" in out


def test_run_shell_reports_nonzero_exit(tmp_path):
    reg = default_registry(tmp_path)
    out = reg.execute("run_shell", {"command": "exit 3"})
    assert "exit_code: 3" in out


def test_read_missing_file_raises(tmp_path):
    reg = default_registry(tmp_path)
    with pytest.raises(ToolError):
        reg.execute("read_file", {"path": "nope.txt"})


def test_unknown_tool_raises(tmp_path):
    reg = default_registry(tmp_path)
    with pytest.raises(ToolError):
        reg.execute("does_not_exist", {})


@pytest.mark.parametrize("bad_path", ["../escape.txt", "../../etc/passwd", "sub/../../out.txt"])
def test_path_traversal_is_blocked(tmp_path, bad_path):
    reg = default_registry(tmp_path)
    with pytest.raises(ToolError):
        reg.resolve_in_workspace(bad_path)


def test_resolve_allows_nested_paths(tmp_path):
    reg = default_registry(tmp_path)
    resolved = reg.resolve_in_workspace("deep/nested/file.txt")
    assert str(resolved).startswith(str(tmp_path.resolve()))
