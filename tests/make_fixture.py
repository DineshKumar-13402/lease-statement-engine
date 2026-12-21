"""Tiny made-up files in the SEC format, used ONLY to test the code. Never used in a report.

The names of the elements follow the SEC schema. Every expected answer is known in advance.
"""
import random
from pathlib import Path

NS = "http://www.sec.gov/edgar/document/absee/autolease/assetdata"
MODELS = [("BMW", "TEST SEDAN"), ("BMW", "TEST SUV"), ("BMW", "TEST COUPE"), ("MINI", "TEST HATCH")]


def lease(i, rnd):
    term, done = rnd.choice([24, 36, 39]), rnd.randrange(4, 23)
    value, pay = rnd.randrange(38000, 92000), rnd.randrange(450, 1100)
    end = 2026 * 12 + 9 + term - done
    start = end - term + 1
    late = {5: 35, 6: 60, 7: 61, 8: 95, 9: 130, 10: 200, 11: 30}.get(i, 0)
    return {
        "assetTypeNumber": "CIK", "assetNumber": f"TEST-{i:06d}", "reportingPeriodBeginDate": "10-01-2026",
        "reportingPeriodEndDate": "10-31-2026", "originationDate": f"{start % 12 + 1:02d}/{start // 12}",
        "acquisitionCost": f"{value * 0.95:.2f}", "originalLeaseTermNumber": str(term),
        "scheduledTerminationDate": f"{end % 12 + 1:02d}/{end // 12}", "vehicleManufacturerName": MODELS[i % 4][0],
        "vehicleModelName": MODELS[i % 4][1], "vehicleNewUsedCode": "1", "vehicleModelYear": "2025", "vehicleTypeCode": "1",
        "vehicleValueAmount": f"{value}.00", "baseResidualValue": f"{value * 0.55:.2f}", "contractResidualValue": f"{value * 0.6:.2f}",
        "lesseeCreditScore": "700", "lesseeGeographicLocation": "NJ", "remainingTermNumber": str(term - done),
        "reportingPeriodSecuritizationValueAmount": f"{value * 0.7:.2f}", "securitizationDiscountRate": "0.0700",
        "nextReportingPeriodPaymentAmountDue": f"{pay}.00", "reportingPeriodEndingActualBalanceAmount": f"{pay * (term - done)}.00",
        "reportingPeriodScheduledPaymentAmount": f"{pay}.00", "totalActualAmountPaid": "0.00" if late else f"{pay}.00",
        "reportingPeriodEndActualSecuritizationAmount": f"{value * 0.68:.2f}", "paidThroughDate": "10-31-2026",
        "zeroBalanceCode": "99", "currentDelinquencyStatus": str(late),
    }


def write(folder, rows):
    folder.mkdir(parents=True, exist_ok=True)
    body = "".join("<assets>" + "".join(f"<{k}>{v}</{k}>" for k, v in r.items()) + "</assets>\n" for r in rows)
    (folder / "test_exhibit102.xml").write_text(f'<?xml version="1.0"?>\n<assetData xmlns="{NS}">\n{body}</assetData>', encoding="utf-8")


def main(root):
    rnd = random.Random(7)
    october = [lease(i, rnd) for i in range(1, 301)]
    for r in october[290:]:                                      # ended leases: no value left
        r.update(reportingPeriodEndActualSecuritizationAmount="0.00", zeroBalanceCode="1", terminationIndicator="2",
                 liquidationProceedsAmount="31000.00")
    september = [dict(r) for r in october]
    for r in september:
        r.update(reportingPeriodEndActualSecuritizationAmount=r["reportingPeriodSecuritizationValueAmount"], zeroBalanceCode="99",
                 remainingTermNumber=str(int(r["remainingTermNumber"]) + 1), currentDelinquencyStatus="0", paidThroughDate="09-30-2026")
        r.pop("terminationIndicator", None)
        r.pop("liquidationProceedsAmount", None)
    for r in september[100:103]:                                 # extended in October, so the residual value may change
        r.update(scheduledTerminationDate="01/2027", contractResidualValue=f"{float(r['contractResidualValue']) + 500:.2f}")
    corrected = [dict(r) for r in october]
    for r in corrected[:120]:                                    # the "wrong value" that a refiling corrects
        r["reportingPeriodEndActualSecuritizationAmount"] = f"{float(r['reportingPeriodEndActualSecuritizationAmount']) + 10:.2f}"
    write(root / "bmw_2026_10", october)
    write(root / "bmw_2026_09", september)
    write(root / "vw_2025_original", october)
    write(root / "vw_2025_corrected", corrected)


if __name__ == "__main__":
    import sys
    main(Path(sys.argv[1]))
