# Reading the dashboard

## Source and scope

The monitor reads the [MoneroOcean public route definitions](https://github.com/MoneroOcean/nodejs-pool/blob/master/lib/api/public.js) via https://api.moneroocean.stream. The wallet is included in the pool requests. The dashboard API omits the address and enrollment IDs. There is no browser-side connection to a pool, exchange or worker.

| Source | Fields and interpretation |
| --- | --- |
| /miner/{address}/stats/allWorkers | Per-name hash in H/s, lts in Unix seconds, validShares and invalidShares. The global entry helps validate the response. |
| /miner/{address}/stats | Wallet-wide hash, validShares, invalidShares, amtDue, amtPaid and txnCount. These can include computers outside the roster. |
| /miner/{address}/payments | Amount in atomic units, ts and txnHash. Fetch latest 100 and one older page per poll until a short page or the provider page limit. Deduplicate by transaction hash. |
| /network/stats | Current difficulty and latest reported block value in atomic units. |
| [CoinGecko simple price](https://www.coingecko.com/en/api) | XMR/USD spot price and provider update time. Quotes more than 30 minutes old are unavailable. Public endpoint limits apply. |

There are 10¹² atomic units per XMR. SQLite preserves atomic amounts as integers. Total credited is the pool's paid amount plus its unpaid balance. This is the best available accounting of mined XMR for that address. The pool controls settlement, maturity, fees and payout policy. Confirmed payouts mean the pool published a payment with a transaction ID. Check the receiving wallet for on-chain confirmation. The screen shows the newest 100 stored records and the payouts CSV includes all stored records. Payout backfill may take several polls. The lifetime amount comes from the pool independently of local backfill.

The payout comparison checks saved transaction count and the exact sum in atomic units against the pool's count and amount paid. A smaller count indicates incomplete history. An equal count with differing totals, excess rows or inconsistent records for one hash raises a warning. The first stored receipt is preserved. A missing account response makes reconciliation unavailable. If a conflict persists, export the payout CSV and compare hashes, timestamps and exact amounts with the provider and receiving wallet before changing any records. Never add the history sum to the pool lifetime figure. It would count the same payouts twice.

## Activity and history

- **Active** means the last reported share is within offline_minutes.
- **Inactive** means the latest reported share is older than the threshold. A previously seen worker omitted from a valid roster with a numeric global rate also becomes inactive once the stored last share is old enough. Slow workers may need a longer threshold.
- **Unavailable** covers network failures, invalid activity data, never-seen workers, and stale monitor snapshots. A failed request preserves the last known share time. An inactive status is an inference about shares, not a hardware power measurement.
- The worker count comes from the roster. Average hashrate uses enrolled workers with numeric readings, including actual zeros. The combined rate and share counts use the wallet endpoint. False or missing numbers remain unavailable. Acceptance is accepted shares divided by accepted plus rejected shares when the denominator is positive.
- Availability is active observations divided by active plus inactive observations. It excludes unknown polls and monitor downtime. Chart buckets use arithmetic means of available readings. The cumulative credited series uses the highest reported total in each bucket. A bucket with no usable observations is a gap.
- Timestamps are stored in UTC and displayed in browser local time. The 24-hour, 7-day and 30-day intervals use 5-minute, 30-minute and 3-hour buckets respectively, never smaller than the poll interval. Only data collected since deployment appears. The refresh button reads stored data. It does not force a pool poll.
- CSV uses Unix timestamps, rates in H/s and explicit atomic or XMR columns. Each CSV filename and the final source column identify simulated or live data. Worker and account exports follow the selected chart period and include all stored names for that period.

## Expected returns

The calculator uses combined H/s if explicitly supplied, including zero. Otherwise it multiplies computers by per-computer H/s. Editing the computer count or individual hashrate clears the override. A scenario never changes the worker settings.

```text
expected XMR/day = H/s × hours/day × 3600 ÷ difficulty × block reward × (1 − fee/100)
revenue USD/day  = expected XMR/day × XMR/USD
power USD/day    = computers × watts each ÷ 1000 × hours/day × USD/kWh
net USD/day      = revenue USD/day − power USD/day
```

The hourly figure is an average across all 24 hours of the day. Other periods multiply daily results by 7, 30 or 365. The dashboard uses the latest pool rate and assumes continuous operation at the configured whole-machine power. The estimated revenue history uses each snapshot's network data, configured fee and contemporaneous price. A zero electricity rate gives a zero charge. Missing measurements leave cost and net unavailable unless electricity is free.

Results are expectations under constant inputs. They exclude price and difficulty changes, luck, payout thresholds, transfer fees, downtime, taxes, hardware costs and any mining time diverted by the engine donation. Actual pool credits can differ. The monitor has no power meter or access to private wallet balances.
