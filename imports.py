import csv, io
from classification import classify
from datetime import datetime
from decimal import Decimal, InvalidOperation
from fastapi import HTTPException
from pydantic import BaseModel, Field


class ImportFile(BaseModel):
    text: str = Field(max_length=3000000)
    negative: bool = True


def preview(upload: ImportFile):
    reader = csv.reader(io.StringIO(upload.text.lstrip("\ufeff")), strict=True)
    rows = []
    review = []
    skipped = unknown = 0
    try:
        headers = [s.strip().lower() for s in next(reader)]

        def column(*names):
            return next((headers.index(n) for n in names if n in headers), None)

        day = column(
            "transaction date",
            "date",
            "posted date",
            "post date",
            "trans. date",
            "trans date",
        )
        amount = column("amount", "transaction amount")
        debit = column("debit", "debit amount")
        if day is None or (amount is None and debit is None):
            raise HTTPException(
                422, "Expected Date or Transaction Date and Amount or Debit columns."
            )
        for line in reader:
            if not line:
                continue
            if len(line) != len(headers):
                raise ValueError()

            def get(*names):
                idx = column(*names)
                return line[idx].strip() if idx is not None else ""

            raw = line[debit if debit is not None else amount].strip()
            if not raw or get("type", "transaction type").lower() in (
                "payment",
                "return",
                "refund",
                "reversal",
                "fee",
                "interest",
                "credit",
                "adjustment",
                "transfer",
                "cash advance",
            ):
                skipped += 1
                continue
            value = Decimal(
                raw.replace("$", "").replace(",", "").replace("(", "-").replace(")", "")
            )
            if debit is None and upload.negative:
                value = -value
            if value <= 0:
                skipped += 1
                continue
            if (
                not value.is_finite()
                or value > 10000000
                or value != value.quantize(Decimal(".01"))
            ):
                raise ValueError()
            d = line[day].strip()
            dt = datetime.strptime(d, "%Y-%m-%d" if "-" in d else "%m/%d/%Y")
            cat = get("category", "merchant category").casefold()
            merchant = " ".join(
                get("description", "merchant", "name", "payee", "original description")
                .replace(",", " ")
                .split()
            )
            category, source = classify(
                cat, get("mcc", "merchant category code"), merchant
            )
            unknown += int(category == "Other")
            if source not in {
                "Entered category",
                f"MCC {get('mcc','merchant category code')}",
            }:
                review.append(f"Line {reader.line_num} · {category} · {source}")
            foreign = get("location", "country").upper() not in (
                "",
                "US",
                "USA",
                "UNITED STATES",
                "UNITED STATES OF AMERICA",
            )
            rows.append(
                f"{dt.date()},{value:.2f},{category},{'Foreign' if foreign else 'US'},{merchant}"
            )
        if not 0 < len(rows) <= 500:
            raise HTTPException(
                422,
                "Expected 1–500 purchases. Check the sign convention and file size.",
            )
    except (ValueError, InvalidOperation, csv.Error, StopIteration):
        raise HTTPException(
            422, f"Invalid CSV, date or dollar amount near line {reader.line_num}."
        )
    return dict(rows=rows, skipped=skipped, unknown=unknown, review=review)
