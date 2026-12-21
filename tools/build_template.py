"""Build the BI Publisher RTF template. Open the result in Word to edit or preview it."""
from engine import ROOT
from rtf import AMBER_BG, GREEN_BG, GREY, NAVY, PALE, RED_BG, TEAL, WHITE, cell, check_tags, para, row, rtf, shade_if

P, L = 10318, 15250          # usable width in twips: portrait, landscape


def num(field, places=2):
    return f"<?format-number:{field};'999G999G999G990{'D' + '0' * places if places else ''}'?>"


def day(field, mask="DD Mon YYYY"):
    return f"<?format-date:{field};'{mask}'?>"


def head(texts, widths, aligns):
    return row([cell(t, 8.5, True, WHITE, NAVY, a) for t, a in zip(texts, aligns)], widths, header=True, line=False)


def tiles(items, width):
    """A row of headline figures: small label above, large number below."""
    gap, n = 160, len(items)
    w = (width - gap * (n - 1)) // n
    widths = [w if i % 2 == 0 else gap for i in range(2 * n - 1)]

    def line(k, size, bold, colour, pad):
        cells = []
        for i, it in enumerate(items):
            if i:
                cells.append(cell("", 4))
            cells.append(cell(it[k], size, bold, colour, PALE, "l", pad))
        return row(cells, widths, line=False)
    third = any(it[2] for it in items)
    return [line(0, 8, False, GREY, 60), line(1, 15, True, NAVY, 10 if third else 60)] + ([line(2, 8, False, GREY, 60)] if third else [])


def bar(field, width, colour=TEAL):
    """Twenty small cells, coloured up to the value of the field: a bar chart without an image."""
    return [cell(shade_if(f"number({field})>={i}", colour), 5, fill=PALE, pad=0) for i in range(1, 21)], [width // 20] * 20


FOOT = "Source: public SEC Form ABS-EE filings"


def statement():
    lb = lambda n: f"<?/DATA_DS/G_LBL/{n}?>"
    two = [P // 2, P // 2]
    three = [4318, 3000, 3000]
    cells, widths = bar("BAR_CELLS", P)
    info = lambda a, b, c, d: row([cell(a, 8, colour=GREY), cell(b, 9.5, True), cell(c, 8, colour=GREY), cell(d, 9.5, True)],
                                  [2100, 3700, 2100, 2418])
    banner = "".join(shade_if(f"STATUS_COLOUR='{s}'", c) for s, c in (("GREEN", GREEN_BG), ("AMBER", AMBER_BG), ("RED", RED_BG)))
    compare = lambda label, now, before, a="r": row([cell(label), cell(now, bold=True, align=a), cell(before, align=a)], three)
    return [
        para("<?for-each@section:G_LEASE?>", 2, after=0),
        row([cell(lb("TITLE"), 20, True, WHITE, NAVY, pad=170), cell(day("PERIOD_END", "MM/YYYY"), 13, True, WHITE, NAVY, "r", 170)], two, line=False),
        para("", 4, after=60),
        info(lb("LEASE_NO"), "<?ASSET_NUMBER?>", lb("END_DATE"), day("SCHEDULED_END", "MM/YYYY")),
        info(lb("VEHICLE"), "<?MODEL_YEAR?> <?VEHICLE_MAKE?> <?VEHICLE_MODEL?>", lb("PAID_THROUGH"), day("PAID_THROUGH", "DD/MM/YYYY")),
        para("", 6, after=80),
        *tiles([(lb("DUE") + " (USD)", num("SCHEDULED_PAYMENT"), ""), (lb("PAID") + " (USD)", num("PAID_AMOUNT"), ""),
                (lb("REMAINING") + " (USD)", num("PAYMENTS_LEFT"), "")], P),
        para("", 6, after=80),
        row([cell(banner + "<?if:STATUS_COLOUR='GREEN'?>" + lb("CURRENT") + "<?end if?><?if:STATUS_COLOUR!='GREEN'?>" + lb("LATE")
                  + " <?DAYS_LATE?><?end if?>", 11, True, pad=130)], [P], line=False),
        para(lb("PROGRESS"), 12, True, NAVY, before=260, after=80),
        row(cells, widths, line=False, height=230),
        para("<?MONTHS_DONE?> " + lb("OF") + " <?ORIGINAL_TERM?>, <?REMAINING_TERM?> " + lb("MONTHS_LEFT"), 9, colour=GREY, before=60),
        para(lb("COMPARE"), 12, True, NAVY, before=200, after=80),
        head(["", lb("THIS_MONTH"), lb("LAST_MONTH")], three, "lrr"),
        compare(lb("DUE"), num("SCHEDULED_PAYMENT"), num("PREV_SCHEDULED")),
        compare(lb("PAID"), num("PAID_AMOUNT"), num("PREV_PAID")),
        compare(lb("REMAINING"), num("PAYMENTS_LEFT"), num("PREV_PAYMENTS_LEFT")),
        compare(lb("DAYS_LATE"), num("DAYS_LATE", 0), num("PREV_DAYS_LATE", 0)),
        compare(lb("PAID_THROUGH"), day("PAID_THROUGH", "DD/MM/YYYY"), day("PREV_PAID_THROUGH", "DD/MM/YYYY")),
        para(lb("END_TITLE"), 12, True, NAVY, before=280, after=80),
        row([cell(lb("END_DATE")), cell(day("SCHEDULED_END", "MM/YYYY"), bold=True, align="r")], two),
        row([cell(lb("BUY_PRICE") + " (USD)"), cell(num("CONTRACT_RV"), bold=True, align="r")], two),
        row([cell(lb("VALUE_START") + " (USD)"), cell(num("VEHICLE_VALUE"), bold=True, align="r")], two),
        para(lb("FOOT"), 8, colour=GREY, before=300),
        para("<?end for-each?>", 2, after=0),
    ]


TEMPLATE = ROOT / "template/lease_statement.rtf"
LANDSCAPE = False


def main():
    text = rtf(statement(), FOOT, LANDSCAPE)
    check_tags(text)
    TEMPLATE.parent.mkdir(exist_ok=True)
    TEMPLATE.write_text(text, encoding="ascii", newline="\n")
    print("built", TEMPLATE.relative_to(ROOT))


if __name__ == "__main__":
    main()
