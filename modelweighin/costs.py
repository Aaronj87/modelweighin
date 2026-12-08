"""Cost and token estimation helpers.

Prices are USD per 1,000,000 tokens, stored per provider (editable in the
UI). All costs produced by ModelWeighIn are *estimates* computed from those
prices; they are never reconciled against a provider invoice.
"""


def estimate_cost(prompt_tokens, completion_tokens, price_in_per_1m, price_out_per_1m):
    """Estimated USD cost of one request.

    Hand-checked example (see tests): 1,000,000 prompt tokens at
    $2.50/1M plus 500,000 completion tokens at $10.00/1M
    = 2.50 + 5.00 = $7.50.
    """
    pt = max(0, int(prompt_tokens or 0))
    ct = max(0, int(completion_tokens or 0))
    return (pt * float(price_in_per_1m) + ct * float(price_out_per_1m)) / 1_000_000.0


def estimate_tokens(text):
    """Rough token estimate used only when a provider returns no usage data.

    Approximation: ~4 characters per token for English text (a common
    rule of thumb for GPT-style tokenizers). Results computed with this
    estimate are always labeled "estimated" in storage and in the UI.
    """
    if not text:
        return 0
    return max(1, round(len(text) / 4))
