"""NL_011: Match invoices to payments by exact (vendor, amount).

Contract:
- Inputs: invoices (list[dict] with 'id', 'vendor', 'amount'),
          payments (list[dict] with 'ref', 'vendor', 'amount')
- Output: list[tuple[str, str | None]] of (invoice_id, first_matching_payment_ref or None)
  in invoice order.
- Edge cases: empty invoices/payments, duplicate payment keys (first wins),
  unmatched invoice yields None.
"""


def match_invoices_to_payments(invoices, payments):
    matches = []
    for inv in invoices:
        ref = None
        for pay in payments:
            if pay["vendor"] == inv["vendor"] and pay["amount"] == inv["amount"]:
                ref = pay["ref"]
                break
        matches.append((inv["id"], ref))
    return matches
