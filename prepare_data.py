from pathlib import Path
import re
import pandas as pd

VALID_CATEGORIES = {
    "card_fraud",
    "chargeback",
    "ach_return",
    "billing_error",
    "settlement_issue",
    "gateway_failure",
    "payout_issue",
    "other",
}

SEED_ROWS = [
    ("Unauthorized debit card transaction", "card_fraud"),
    ("Card used at merchant in unfamiliar city without permission", "card_fraud"),
    ("Stolen credit card charged multiple times online", "card_fraud"),
    ("Fraudulent swipe on virtual card that was never shared", "card_fraud"),
    ("Customer requesting a chargeback", "chargeback"),
    ("Disputed card payment opened by issuing bank for non-delivery", "chargeback"),
    ("Cardholder filed chargeback claiming services were not rendered", "chargeback"),
    ("Need evidence submitted for a new transaction dispute", "chargeback"),
    ("ACH payment was returned", "ach_return"),
    ("ACH debit returned with code R01 due to insufficient funds", "ach_return"),
    ("Bank transfer via ACH rejected because account was frozen", "ach_return"),
    ("ACH pull failed and bounced back with return reason R03", "ach_return"),
    ("Customer was charged twice", "billing_error"),
    ("Wrong tax amount applied on customer monthly invoice", "billing_error"),
    ("Duplicate billing occurred after retrying checkout once", "billing_error"),
    ("Customer billed at old plan rate instead of agreed discount", "billing_error"),
    ("Batch settlement is delayed for yesterday's card transactions", "settlement_issue"),
    ("Daily batch did not settle into merchant clearing balance", "settlement_issue"),
    ("Partial settlement discrepancy between processed volume and batch report", "settlement_issue"),
    ("Settlement funds held pending batch reconciliation", "settlement_issue"),
    ("Payment gateway is unavailable", "gateway_failure"),
    ("Checkout requests timing out with 502 error from payment processor", "gateway_failure"),
    ("API connection to payment gateway failing for all card attempts", "gateway_failure"),
    ("Gateway returned unexpected network error during authorization", "gateway_failure"),
    ("Merchant payout failed to hit bank account this morning", "payout_issue"),
    ("Scheduled weekly payout is still pending after three days", "payout_issue"),
    ("Payout transfer rejected due to invalid bank account details", "payout_issue"),
    ("Instant payout button unavailable for eligible balance", "payout_issue"),
    ("Question about how to export monthly payment fee summary", "other"),
    ("Requesting documentation on supported payment currencies", "other"),
    ("Need clarification on receipt formatting for finance team", "other"),
    ("How do we update billing contact preferences on the portal", "other"),
]


def sanitize_text(text: str) -> str:
    cleaned = str(text)
    cleaned = re.sub(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b", "[REDACTED_EMAIL]", cleaned)
    cleaned = re.sub(r"\b(?:\+?\d[\d\s\-().]{7,}\d)\b", "[REDACTED_PHONE]", cleaned)
    cleaned = re.sub(r"\b(?:\d[ -]*?){13,19}\b", "[REDACTED_CARD]", cleaned)
    cleaned = re.sub(r"\b\d{8,17}\b", "[REDACTED_ACCT]", cleaned)
    return re.sub(r"\s+", " ", cleaned).strip()


def main() -> None:
    df = pd.DataFrame(SEED_ROWS, columns=["description", "category"])
    df["description"] = df["description"].map(sanitize_text)
    df["category"] = df["category"].astype(str).str.strip()
    df = df[df["description"] != ""]
    df = df[df["category"].isin(VALID_CATEGORIES)]
    df = df.drop_duplicates(subset=["description", "category"]).reset_index(drop=True)

    out_path = Path("data/dataset.csv")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(out_path, index=False)
    print(f"Saved {len(df)} rows to {out_path}")


if __name__ == "__main__":
    main()