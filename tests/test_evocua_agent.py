import ast
import json

import pytest

from mm_agents.evocua.evocua_agent import EvoCUAAgent


def tool_response(arguments):
    payload = json.dumps({"name": "computer_use", "arguments": arguments})
    return "Action: Type text\n<tool_call>\n" + payload + "\n</tool_call>"


@pytest.mark.parametrize(
    "text",
    [
        pytest.param(r"C:\new\test", id="windows-path-newline-tab"),
        pytest.param(r"C:\backups\files", id="windows-path-backspace-formfeed"),
        pytest.param(r"first\nsecond", id="literal-newline-escape"),
        pytest.param(r"\u0041", id="literal-unicode-escape"),
        pytest.param(r"\U0001F680", id="literal-supplementary-unicode-escape"),
        pytest.param(r"\x41", id="literal-hex-escape"),
        pytest.param(r"a\\b", id="consecutive-backslashes"),
        pytest.param(r"\0", id="literal-null-escape"),
        pytest.param("Hello, world!", id="plain-text"),
        pytest.param("He said 'hello' and \"goodbye\".", id="quotes"),
        pytest.param("你好，世界", id="unicode-text"),
        pytest.param("café", id="latin1-text"),
        pytest.param("first\nsecond", id="actual-newline"),
        pytest.param("", id="empty-text"),
    ],
)
def test_s2_type_preserves_json_text(text):
    instruction, actions = EvoCUAAgent()._parse_response_s2(
        tool_response({"action": "type", "text": text})
    )

    assert instruction == "Type text"
    assert len(actions) == 1
    # Inspect generated code without executing keyboard or desktop actions.
    statements = ast.parse(actions[0]).body
    typed_characters = []
    for statement in statements:
        assert isinstance(statement, ast.Expr)
        call = statement.value
        assert isinstance(call, ast.Call)
        assert isinstance(call.func, ast.Attribute)
        assert isinstance(call.func.value, ast.Name)
        assert call.func.value.id == "pyautogui"
        assert call.func.attr == "press"
        assert len(call.args) == 1
        assert call.keywords == []
        value = ast.literal_eval(call.args[0])
        assert isinstance(value, str)
        assert len(value) == 1 or value == "enter"
        typed_characters.append("\n" if value == "enter" else value)

    assert "".join(typed_characters) == text


@pytest.mark.parametrize(
    "arguments,expected",
    [
        ({"action": "wait"}, ["WAIT"]),
        ({"action": "terminate", "status": "failure"}, ["FAIL"]),
        ({"action": "terminate", "status": "success"}, ["DONE"]),
        ({"action": "key", "keys": ["ctrl", "c"]}, ["pyautogui.hotkey('ctrl', 'c')"]),
    ],
)
def test_s2_other_actions_remain_unchanged(arguments, expected):
    _, actions = EvoCUAAgent()._parse_response_s2(tool_response(arguments))
    assert actions == expected
