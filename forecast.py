"""Print the baseline forecast and first breach."""
from runway.forecast import DATA, START, WEEKS, ZERO, baseline, forecast, parse_date, read_csv


def main():
    rows = baseline()
    for row in rows:
        if row["week"] == 1:
            print("\n{subsidiary} ({currency})    Minimum {buffer:,.2f}".format(**row))
            print("Wk  Friday             Opening        Received           Spent         Closing       Shortfall")
        print("{week:2}  {friday} {opening:15,.2f} {received:15,.2f} {spent:15,.2f} "
              "{closing:15,.2f} {shortfall:15,.2f}".format(**row))
    breaches = [r for r in rows if r["shortfall"] > 0]
    if breaches:
        first = min(breaches, key=lambda r: r["week"])
        print("\nFirst breach in week {week} ({friday})   {subsidiary} short by "
              "{currency} {shortfall:,.2f}".format(**first))
    else:
        print("All Friday balances meet the minimum.")


if __name__ == "__main__":
    main()
