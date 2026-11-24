"""P4.2: contract tests for the real provider adapters.

Each adapter is written from the provider's official merchant documentation and checked against
**recorded sandbox responses** kept in ``integrations/payments/fixtures/<channel>/``. DSCC has no
merchant accounts yet, so no fixtures exist and these tests are skipped with the reason below;
they start running the day a fixture folder is added (and the adapter's
``TODO(PAYMENT-DOCS)`` is written)."""

from pathlib import Path

import pytest

FIXTURES = Path(__file__).resolve().parents[3] / "integrations" / "payments" / "fixtures"


@pytest.mark.parametrize("channel", ["bkash", "nagad", "sslcommerz", "rocket"])
def test_adapter_contract_with_recorded_sandbox_responses(channel):
    folder = FIXTURES / channel
    if not folder.is_dir() or not any(folder.glob("*.json")):
        pytest.skip(
            f"no recorded sandbox responses for {channel}: add them with the provider's "
            "documentation (TODO(PAYMENT-DOCS))"
        )
    pytest.fail(f"fixtures found for {channel}: write the request/response contract tests")
