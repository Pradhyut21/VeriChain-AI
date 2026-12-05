import asyncio
import json

import httpx
import pytest

from verichain.contracts import DecisionRequest
from verichain.documents import extract
from verichain.pipeline import contradictions
from verichain.providers import Provider, ProviderError


def test_equivalent_quantities_and_dates_normalize_before_comparison():
    common = {"reference": "PO-1", "vendor": "Atlas Supply", "amount": "10.00", "currency": "USD"}
    left = extract(
        "order.json",
        json.dumps(
            dict(common, kind="purchase_order", quantity=4, delivery_on="2026-12-05")
        ).encode(),
    )
    right = extract(
        "quote.json",
        json.dumps(
            dict(common, kind="quotation", quantity="004", delivery_on="5 Dec 2026")
        ).encode(),
    )
    later = extract(
        "invoice.json",
        json.dumps(dict(common, kind="invoice", quantity=5, delivery_on="2026-12-06")).encode(),
    )
    request = DecisionRequest(
        request_reference="PO-1", vendor="Atlas Supply", amount_minor=1000, document_ids=[]
    )
    assert not contradictions(request, left["records"] + right["records"])
    assert {
        item["attribute"] for item in contradictions(request, left["records"] + later["records"])
    } == {"quantity", "delivery date"}


@pytest.mark.parametrize("adapter", ["gemini", "groq"])
def test_provider_protocol_and_exact_quote_validation(adapter):
    left = "Finance granted approval for this purchase."
    right = "Finance denied approval for this purchase."
    record = lambda id_, text: {"evidence": {"id": id_, "excerpt": text}}  # noqa: E731
    records = [record("a", left), record("b", right)]
    response = {
        "contradictions": [{"left": "a", "right": "b", "left_quote": left, "right_quote": right}]
    }

    def answer(request):
        assert "grant" in request.content.decode()
        if adapter == "groq":
            assert request.headers["authorization"] == "Bearer test-value"
            return httpx.Response(
                200,
                json={
                    "choices": [{"message": {"content": json.dumps(response)}}],
                    "usage": {"prompt_tokens": 30, "completion_tokens": 10},
                },
            )
        assert request.headers["x-goog-api-key"] == "test-value"
        return httpx.Response(
            200,
            json={
                "candidates": [{"content": {"parts": [{"text": json.dumps(response)}]}}],
                "usageMetadata": {"promptTokenCount": 30, "candidatesTokenCount": 10},
            },
        )

    async def explore():
        provider = Provider(adapter, "example-model", "test-value")
        async with httpx.AsyncClient(transport=httpx.MockTransport(answer)) as client:
            pairs, tokens = await provider.verify(client, records)
            assert pairs[0]["attribute"] == "natural_language"
            assert tokens == {"input": 30, "output": 10}
            response["contradictions"][0]["right_quote"] = "Fabricated sentence."
            with pytest.raises(ProviderError):
                await provider.verify(client, records)

    asyncio.run(explore())
