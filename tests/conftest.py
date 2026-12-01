import os

os.environ.update(
    ENV="test",
    ANTHROPIC_API_KEY="",
    MOCK_LLM="false",
    DAILY_BUDGET_USD="5",
    INTERNAL_TOKEN="test-internal-token-123",
    AGENT_TOKEN="test-agent-token-12345",
)

import pytest  # noqa: E402

from seasonal_agent.core.config import get_settings  # noqa: E402


@pytest.fixture(autouse=True)
def own_data_dir(tmp_path, monkeypatch):
    monkeypatch.setattr(get_settings(), "data_dir", tmp_path)
