# Data sources

`osb_2025.csv`: figures from OSB Group's results for the year to 31 December 2025 (https://www.osb.co.uk/media/anxbqbbz/fy-2025-osb-group-rns.pdf) and its Pillar 3 disclosures at the same date (https://www.osb.co.uk/media/hbymiii2/q4-2025-osbg-pillar-3-disclosure.pdf). The `source` column names the note.

`osb_internal_measures_2025.csv`: OSB's own risk measures and limits from note 41 of the 2025 results (economic value, earnings at risk over one and three years, basis risk). The two earnings-at-risk figures are used as checks outside the fit.

The structural hedge notional in `osb_2025.csv` (1,409.7m, weighted average life 2.5 years) is from OSB's interim results at 30 June 2025 (https://www.osb.co.uk/media/ldbb52da/osbg-2025-interim-results.pdf), the last disclosed figure I found.

`osb_irrbb1_dec2025.csv`: OSB's own UK IRRBB1 table at 31 December 2025, section 19.2 of the Pillar 3 document, calculated on the 250/300/150 basis point sterling shocks then in force. OSB prints a fall in economic value as a positive number; this file uses the opposite sign, so a loss is negative. The NII signs follow from the same reading and from OSB's "Maximum" row.

`ois_spot_20251231.csv`: the Bank of England's sterling OIS (SONIA) spot curve for 31 December 2025, continuously compounded, in per cent. It is the row for that date from two sheets of "OIS daily data_2025 to present.xlsx" in the Bank's daily OIS archive (https://www.bankofengland.co.uk/statistics/yield-curves): monthly maturities to five years from "3. spot, short end" and half-yearly maturities from five to 25 years from "4. spot curve". The model interpolates so that forward rates are flat between these points and holds the one-month rate flat below one month.
