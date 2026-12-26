"""Strip values from the strictly date-limited WDS CPI response on standard input."""
from datetime import datetime, timezone
import hashlib
import json
import sys

DEVELOPMENT_URL = (
    "https://www150.statcan.gc.ca/t1/wds/rest/getDataFromVectorByReferencePeriodRange"
    "?vectorIds=41690973&startRefPeriod=2015-01-01&endReferencePeriod=2019-12-31"
)
EXPECTED_DATES = tuple(f"{year}-{month:02d}-01"
                       for year in range(2015, 2020) for month in range(1, 13))
IDENTITY = (18100004, "2.2.0.0.0.0.0.0.0.0", 41690973)


def development_dates(rows, expected):
    if len(set(rows)) != len(rows):
        raise ValueError("duplicate CPI month")
    actual = set(rows)
    if actual - set(expected):
        raise ValueError("out-of-window or invalid CPI reference date")
    if set(expected) - actual:
        raise ValueError("missing CPI month")
    return sorted(rows)


def strip_wds_response(raw):
    payload = json.loads(raw, object_hook=lambda fields: {
        key: value for key, value in fields.items() if key != "value"
    })
    if isinstance(payload, list):
        if len(payload) != 1:
            raise ValueError("unexpected number of WDS series")
        payload = payload[0]
    if payload["status"] != "SUCCESS":
        raise ValueError("WDS did not return success")
    series = payload["object"]
    if series["responseStatusCode"] != 0:
        raise ValueError("WDS rejected the vector")
    identity = series["productId"], series["coordinate"], series["vectorId"]
    if identity != IDENTITY:
        raise ValueError("unexpected WDS CPI series identity")
    rows = series["vectorDataPoint"]
    if any((row["frequencyCode"], row["scalarFactorCode"], row["decimals"]) != (6, 0, 1)
           for row in rows):
        raise ValueError("unexpected CPI frequency, scale or decimal precision")
    return {
        "product_id": str(identity[0]), "coordinate": identity[1], "vector": identity[2],
        "frequency_code": 6, "scalar_factor_code": 0, "decimals": 1,
        "reference_dates": development_dates([row["refPer"] for row in rows], EXPECTED_DATES),
    }


def main():
    try:
        raw = sys.stdin.buffer.read(100001)
        if len(raw) > 100000:
            raise ValueError("response exceeds the development-slice size limit")
        result = strip_wds_response(raw)
        result.update(request_url=DEVELOPMENT_URL, response_sha256=hashlib.sha256(raw).hexdigest(),
                      retrieved_utc=datetime.now(timezone.utc).isoformat(timespec="seconds"))
        print(json.dumps(result, indent=2))
    except (OSError, ValueError, TypeError, KeyError):
        # Never include server-generated content in errors.
        sys.exit("CPI development slice metadata validation failed.")


if __name__ == "__main__":
    main()
