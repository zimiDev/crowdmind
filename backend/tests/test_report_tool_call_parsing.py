import pytest

from app.services.report_agent import ReportAgent


@pytest.fixture
def agent():
    # _parse_tool_calls only needs VALID_TOOL_NAMES; skip the LLM/Zep setup in __init__
    return ReportAgent.__new__(ReportAgent)


@pytest.mark.parametrize(
    "response",
    [
        # standard wrapper
        '<tool_call>{"name": "quick_search", "parameters": {"query": "bus fare"}}</tool_call>',
        # flat form emitted by Gemini: parameters at the top level
        '<tool_call>{"name": "quick_search", "query": "bus fare"}</tool_call>',
        # alternative keys
        '<tool_call>{"tool": "quick_search", "params": {"query": "bus fare"}}</tool_call>',
        '<tool_call>{"name": "quick_search", "arguments": "{\\"query\\": \\"bus fare\\"}"}</tool_call>',
        # bare JSON, flat
        '{"name": "quick_search", "query": "bus fare"}',
        # thinking text followed by bare flat JSON
        'Let me search.\n{"name": "quick_search", "query": "bus fare"}',
    ],
)
def test_parameters_survive_every_format(agent, response):
    calls = agent._parse_tool_calls(response)

    assert calls == [{"name": "quick_search", "parameters": {"query": "bus fare"}}]


def test_flat_form_keeps_all_parameters(agent):
    response = (
        '<tool_call>{"name": "insight_forge", "query": "who objects?", '
        '"report_context": "bus fare report"}</tool_call>'
    )

    assert agent._parse_tool_calls(response) == [
        {
            "name": "insight_forge",
            "parameters": {"query": "who objects?", "report_context": "bus fare report"},
        }
    ]


def test_explicit_parameters_win_over_flat_keys(agent):
    response = '<tool_call>{"name": "quick_search", "parameters": {"query": "a"}, "query": "b"}</tool_call>'

    assert agent._parse_tool_calls(response)[0]["parameters"] == {"query": "a"}


def test_plain_text_is_not_a_tool_call(agent):
    assert agent._parse_tool_calls("Final Answer: the report is done.") == []
