from pathlib import Path
import re
import pandas as pd

VALID_CATEGORIES = [
    "card_fraud",
    "chargeback",
    "ach_return",
    "billing_error",
    "settlement_issue",
    "gateway_failure",
    "payout_issue",
    "other",
]

ROWS = [
    # card_fraud (10)
    ("Unauthorized debit card transaction", "card_fraud"),
    ("Card used at merchant in unfamiliar city without permission", "card_fraud"),
    ("Stolen credit card charged multiple times online", "card_fraud"),
    ("Fraudulent swipe on virtual card that was never shared", "card_fraud"),
    ("Cardholder reports unknown card purchase made overseas", "card_fraud"),
    ("Compromised card number used for unauthorized retail orders", "card_fraud"),
    ("Fraud alert triggered on card after suspicious night transactions", "card_fraud"),
    ("Customer says card was skimmed and used at gas station", "card_fraud"),
    ("Unrecognized card authorization from merchant customer never visited", "card_fraud"),
    ("Stolen card details used without cardholder consent", "card_fraud"),
    # chargeback (10)
    ("Customer requesting a chargeback", "chargeback"),
    ("Disputed card payment opened by issuing bank for non-delivery", "chargeback"),
    ("Cardholder filed chargeback claiming services were not rendered", "chargeback"),
    ("Need evidence submitted for a new transaction dispute", "chargeback"),
    ("Bank opened chargeback case for duplicate order dispute", "chargeback"),
    ("Customer disputed payment saying item arrived damaged", "chargeback"),
    ("Chargeback notification received with retrieval request deadline", "chargeback"),
    ("Representment documents needed for disputed card transaction", "chargeback"),
    ("Cardholder initiated dispute through issuer for subscription charge", "chargeback"),
    ("Chargeback alert received for recent high-value card order", "chargeback"),
    # ach_return (10)
    ("ACH payment was returned", "ach_return"),
    ("ACH debit returned with code R01 due to insufficient funds", "ach_return"),
    ("Bank transfer via ACH rejected because account was frozen", "ach_return"),
    ("ACH pull failed and bounced back with return reason R03", "ach_return"),
    ("Returned ACH credit due to invalid account number R02", "ach_return"),
    ("ACH bank debit came back unpaid with return code R08", "ach_return"),
    ("Customer ACH payment bounced after bank account closed", "ach_return"),
    ("ACH transfer returned by bank with stop payment code R08", "ach_return"),
    ("Failed ACH debit collection returned from customer bank", "ach_return"),
    ("ACH settlement item returned with reason code R10", "ach_return"),
    # billing_error (10)
    ("Customer was charged twice", "billing_error"),
    ("Wrong tax amount applied on customer monthly invoice", "billing_error"),
    ("Duplicate billing occurred after retrying checkout once", "billing_error"),
    ("Customer billed at old plan rate instead of agreed discount", "billing_error"),
    ("Invoice generated with incorrect quantity and wrong total", "billing_error"),
    ("Customer overcharged on renewal subscription billing", "billing_error"),
    ("Promo code discount was not applied before charging card", "billing_error"),
    ("Incorrect currency billed to customer on recent order", "billing_error"),
    ("Refund or credit memo needed for duplicate invoice charge", "billing_error"),
    ("Billing amount on statement does not match quote", "billing_error"),
    # settlement_issue (10)
    ("Batch settlement is delayed for yesterday card transactions", "settlement_issue"),
    ("Daily batch did not settle into merchant clearing balance", "settlement_issue"),
    ("Partial settlement discrepancy between processed volume and batch report", "settlement_issue"),
    ("Settlement funds held pending batch reconciliation", "settlement_issue"),
    ("Batch close failed so card transactions were not settled", "settlement_issue"),
    ("Missing settlement deposit for weekend processing batch", "settlement_issue"),
    ("Settlement amount short compared to captured batch totals", "settlement_issue"),
    ("Delayed settlement batch posting to acquiring account", "settlement_issue"),
    ("Batch reconciliation mismatch on settled card transactions", "settlement_issue"),
    ("Settlement report shows pending batch from two days ago", "settlement_issue"),
    # gateway_failure (10)
    ("Payment gateway is unavailable", "gateway_failure"),
    ("Checkout requests timing out with 502 error from payment processor", "gateway_failure"),
    ("API connection to payment gateway failing for all card attempts", "gateway_failure"),
    ("Gateway returned unexpected network error during authorization", "gateway_failure"),
    ("503 service unavailable error from payment gateway endpoint", "gateway_failure"),
    ("Payment processor API returning gateway timeout on checkout", "gateway_failure"),
    ("Authorization calls failing due to gateway connection reset", "gateway_failure"),
    ("Intermittent 500 errors from payment gateway during peak traffic", "gateway_failure"),
    ("Webhook and payment gateway response delayed past timeout", "gateway_failure"),
    ("Payment gateway outage blocking card and wallet checkouts", "gateway_failure"),
    # payout_issue (10)
    ("Merchant payout failed to hit bank account this morning", "payout_issue"),
    ("Scheduled weekly payout is still pending after three days", "payout_issue"),
    ("Payout transfer rejected due to invalid bank account details", "payout_issue"),
    ("Instant payout button unavailable for eligible balance", "payout_issue"),
    ("Daily merchant payout stuck in processing status", "payout_issue"),
    ("Payout to bank account returned and balance held", "payout_issue"),
    ("Delayed payout transfer for completed merchant balance", "payout_issue"),
    ("Payout failed due to bank account verification mismatch", "payout_issue"),
    ("Scheduled payout did not transfer on expected payout date", "payout_issue"),
    ("Error triggering manual payout from merchant dashboard", "payout_issue"),
    # other (10)
    ("Question about how to export monthly payment fee summary", "other"),
    ("Requesting documentation on supported payment currencies", "other"),
    ("Need clarification on receipt formatting for finance team", "other"),
    ("How do we update billing contact preferences on the portal", "other"),
    ("Where can I download last quarter payout statement PDF", "other"),
    ("Question about webhook event naming conventions in docs", "other"),
    ("Asking how to add a new team user to payment portal", "other"),
    ("Need guidance on configuring custom invoice footer text", "other"),
    ("General inquiry about supported payment methods by region", "other"),
    ("How to view historical fee schedule in settings", "other"),
]


def sanitize_text(text: str) -> str:
    cleaned = str(text)
    cleaned = re.sub(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b", "[REDACTED_EMAIL]", cleaned)
    cleaned = re.sub(r"\b(?:\+?\d[\d\s\-().]{7,}\d)\b", "[REDACTED_PHONE]", cleaned)
    cleaned = re.sub(r"\b(?:\d[ -]*?){13,19}\b", "[REDACTED_CARD]", cleaned)
    cleaned = re.sub(r"\b\d{8,17}\b", "[REDACTED_ACCT]", cleaned)
    return re.sub(r"\s+", " ", cleaned).strip()


def main() -> None:
    df = pd.DataFrame(ROWS, columns=["description", "category"])
    df["description"] = df["description"].map(sanitize_text)
    df["category"] = df["category"].astype(str).str.strip()
    df = df[df["description"] != ""]
    df = df[df["category"].isin(VALID_CATEGORIES)]
    df = df.drop_duplicates(subset=["description"]).reset_index(drop=True)

    out_path = Path("data/dataset.csv")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(out_path, index=False)
    print(f"Saved {len(df)} rows to {out_path}")


if __name__ == "__main__":
    main()