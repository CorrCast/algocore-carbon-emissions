# AlgoCore Carbon Emissions

A weekly trading model for ICE Global Carbon and ICE European Union Allowance (EUA) futures. The study tests whether a weekly directional signal and a second filter on recent returns can reduce drawdowns. It measures futures price exposure. No physical emissions or carbon reductions are measured.

![Growth of 100 for Global Carbon and EUA](performance.svg)

## Historical workbook replay

Each simulation starts at 100. The price comparison compounds the same closes without a signal. The chart samples every third Global Carbon observation and every 25th EUA observation plus the endpoints. Calculations use every row.

| Market | Test period | Gross model return | Price change | Model max drawdown | Price max drawdown |
| --- | --- | ---: | ---: | ---: | ---: |
| Global Carbon | Jan 31, 2022 – Jun 6, 2023 | +93.01% | −18.89% | −11.94% | −33.36% |
| EUA | Jan 4, 2011 – Jun 6, 2023 | +3,182.71% | +463.34% | −37.84% | −83.89% |

The figures are cumulative, hypothetical and in sample. The model had nonzero net exposure in 107 of 347 Global Carbon intervals and 1,087 of 3,163 EUA intervals. The two samples differ substantially in length and cannot be ranked by cumulative return alone.

## How positions are selected

The model evaluates separate long and short legs at one times exposure. The long leg uses close-to-close price returns and the short leg reverses their sign.

1. Reset the running sum of raw leg returns at the start of the week. Include the reset day's return in that sum while staying flat for that day.
2. For other sessions, allow the leg if its running sum through the previous close meets or exceeds the weekly threshold.
3. Sum the previous ten sessions of returns that passed step 2, counting excluded sessions as zero. Allow today's candidate only if that sum is inside its specified range, including the endpoints.
4. Combine the two signed positions and compound the net return. Opposing positions cancel.

| Market | Short weekly minimum | Short ten-session range | Long weekly minimum | Long ten-session range |
| --- | ---: | ---: | ---: | ---: |
| Global Carbon | +2% | −7% to +4% | −7% | +1% to +9% |
| EUA | +3% | +1% to +3% | 0% | −11% to +5% |

The replay preserves the blank startup cells in the workbook. Raw exposure begins at observation 8, the second filter starts at observation 12 and the configured weekly thresholds apply from observation 18. Earlier blank thresholds behave as zero.

## Calendar sensitivity

The original reset checks whether Excel's Sunday-based week number increased. It can miss a reset when January brings a lower week number. The alternative compares actual Sunday-start weeks while leaving the other rules intact.

| Market | Original ending level | Calendar ending level | Intervals with different net positions |
| --- | ---: | ---: | ---: |
| Global Carbon | 193.01 | 189.22 | 1 |
| EUA | 3,282.71 | 2,914.82 | 13 |

A small number of timing differences materially affected compounded EUA performance. Both series are available in the generated workbook.

## Validation and limitations

The replay matched all 3,510 interval returns and the saved strategy levels, price levels and strategy drawdowns to within 0.0000001. The code also changes the last price and checks that the position for that interval stays fixed.

The dated price lookups matched the source tables throughout the test. The source symbols changed six times for Global Carbon and 145 times for EUA. On those rows the model recorded zero net return. Contract changes can still affect subsequent signals and the comparison series. The workbook flags limited volume in Global Carbon.

The underlying closes were not independently verified. No explicit roll adjustment, collateral yield, margin requirements, bid-ask spreads, commissions or execution delays are modeled. Price changes across contracts are not a realizable futures total-return benchmark. Test on held-out data and executable contract prices before drawing conclusions about live performance.

## Run the model

Download [carbon.py](carbon.py) and use Python 3.10 or later.

```bash
python -m pip install numpy pandas matplotlib openpyxl XlsxWriter
python carbon.py
```

The default run uses deterministic synthetic prices. To use local data, run `python carbon.py prices.csv` with columns Date, Market and Close. Include both Global Carbon and EUA with at least 18 unique ascending dates per market and positive closes. Use ISO dates and prepare a continuous series before importing.

For the original workbook, run `python carbon.py "AlgoCore Carbon Emissions.xlsx"`. This mode reads saved weekly-sheet values and activates the replication checks for the supplied snapshot. The original workbook and vendor price feeds remain private.

Each run replaces **Carbon_Review.xlsx** (overview and two daily histories), **carbon_charts.png** (performance and drawdowns) and **summary.csv** (comparison statistics).
