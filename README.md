# NYC Taxi Benchmark for a Lagos Ride-Hailing Launch

**Where should a new ride-hailing company put its drivers on day one, and can it quote fares upfront?**
An end-to-end analysis of <!--RAW_TRIPS-->_(run build_outputs.py)_<!--/RAW_TRIPS--> NYC yellow-taxi trips (Jan to Mar 2025), done for a client-style brief from *Zenta Mobility*, a fictional startup preparing to launch in Lagos, Nigeria.

**[Live dashboard](https://titilopeee.github.io/nyc-taxi-project/)** · **[Executive summary](reports/executive_summary.md)** · **SQL (DuckDB) · Python · scikit-learn · Power BI**

![Dashboard: demand page](figures/dashboard_demand.png)

---

## The brief
Zenta's Head of Strategy asked five questions, using NYC as a benchmark for a mature market:
1. When and where is demand concentrated (hour × weekday × zone)? Which patterns are stable?
2. Which zones and times earn the most per driver-hour? Where should drivers be incentivised on day one?
3. What drives fare and tip amounts?
4. How dirty is the data, and how was each problem handled?
5. Can trip duration and fare be estimated at booking time?

## Key findings
- **Demand is concentrated and stable.** The top 10 of ~260 zones carry <!--TOP10_SHARE-->_(run build_outputs.py)_<!--/TOP10_SHARE--> of pickups, and the top 3 are the same every month. All 10 busiest weekday-hour slots are between 5 PM and midnight (peak: Thursday 6 PM).
- **Airports top the earnings ranking, with a caveat.** LaGuardia ($125) and JFK ($107) earn the most per *occupied* hour, but airport queue time is not in the data. Busy Manhattan zones earn ~$90/hour at much higher volume.
- **Short trips earn the most per mile** ($11.42 vs $3.43 for 20+ miles), and **tip % falls with distance** (31% to 18%). Passenger count doesn't affect tips.
- **Cash tips are never recorded**, so tip analysis uses card trips only.
- **Fares can be quoted at booking:** the best model's typical fare error is <!--FARE_MAE-->_(MAE)_<!--/FARE_MAE--> (R² <!--FARE_R2-->_(R2)_<!--/FARE_R2-->), tested on an unseen month.

The three launch recommendations, and where NYC differs from Lagos, are in the **[executive summary](reports/executive_summary.md)**.

## Data
- **Source:** [NYC Taxi & Limousine Commission trip records](https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page). Yellow taxi only, because it includes fares (for-hire-vehicle files don't).
- **Period:** January to March 2025, ~11.2M trips (3 monthly Parquet files, ~500 MB).
- **Plus:** the taxi zone lookup table (zone and borough names).

The raw data is not stored in this repo. See *How to reproduce*.

## Approach
```
Raw Parquet (11.2M) ──SQL──► tag every trip with the first rule it fails ──► cleaning log (Q4)
                                         │
                                         ▼
                      clean/trips_clean.parquet (valid trips + time columns)
                                         │
              ┌──────────────────────────┼──────────────────────────┐
              ▼                          ▼                          ▼
     SQL: demand (Q1)          SQL: earnings (Q2)        SQL: fares & tips (Q3)
              └──────────► small summary CSVs (powerbi/) ◄──────────┘
                                         │
                 ┌───────────────────────┼────────────────────────┐
                 ▼                       ▼                        ▼
        Python: EDA + model (Q5)   Power BI dashboard     Web dashboard (docs/)
```
**Why DuckDB:** it runs SQL directly on Parquet files from Python, with no database server to set up. Three months of data don't fit comfortably in pandas, and the same scripts scale to a full year by adding files. The SQL is standard and transfers to Postgres, SQL Server or BigQuery.

## Metric definitions
| Metric | Definition |
|---|---|
| **Valid trip** | Pickup in Jan to Mar 2025; payment not *no charge / dispute / unknown*; fare and total > $0; fare ≤ $500; distance > 0 and ≤ 100 miles; duration 1 minute to 3 hours; average speed ≤ 80 mph; pickup and dropoff in a known NYC zone |
| **Driver revenue** | `fare_amount + extra + tip_amount`. Taxes, tolls and city surcharges are excluded because the driver doesn't keep them. |
| **Revenue per occupied hour** | Total driver revenue ÷ total trip hours (weighted, not an average of zone averages). Excludes idle and queue time, because the data has no driver IDs. |
| **Average trips per day** | Trips in a weekday-hour slot ÷ number of times that weekday occurs in the period |
| **Tip %** | Total tips ÷ total fares, **card trips only** (cash tips are recorded as $0) |

## Data quality (Q4)
<!--CLEANING_LOG-->
_(run build_outputs.py)_
<!--/CLEANING_LOG-->

Each trip is counted under the **first** rule it fails, so the rows add up to the raw total. **Kept on purpose:** ~20% of records are app-booked *Flex Fare* trips (`payment_type = 0`) with no passenger count. They are real demand, so they stay in, and only passenger analysis skips them.

## Model (Q5)
Predicts **trip duration** and **fare** from information known at booking: distance, pickup hour, weekday, pickup and dropoff zone, airport flags. Trained on January and February and **tested on March**, to mimic real use.
<!--MODEL_RESULTS-->
_(run build_outputs.py)_
<!--/MODEL_RESULTS-->

*MAE = typical error in real units. The baseline always predicts the training median. Caveat: distance here is the metered distance; a live app would use the route planner's estimate, so real-world error would be somewhat higher.*

## Dashboard
- **Web version (interactive, no install):** [titilopeee.github.io/nyc-taxi-project](https://titilopeee.github.io/nyc-taxi-project/), built by `build_outputs.py` from the summary CSVs
- **Power BI:** `nyc_taxi_dashboard.pbix` (3 pages: Demand, Pricing & Earnings, Zones)

| Demand | Pricing & Earnings | Zones |
|---|---|---|
| ![](figures/dashboard_demand.png) | ![](figures/dashboard_pricing.png) | ![](figures/dashboard_zones.png) |

## How to reproduce
1. Download the yellow taxi Parquet files for 2025-01, 2025-02 and 2025-03 from the [TLC page](https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page) into the project folder, plus `taxi_zone_lookup.csv`.
2. `pip install -r requirements.txt`
3. Open `nyc_taxi_analysis.ipynb` and run it top to bottom. It runs `sql/01_cleaning.sql` to `sql/05_fares_tips.sql`, exports the summary CSVs and trains the models.
4. `python build_outputs.py` rebuilds the web dashboard and fills the tables in this README.

## Repository structure
```
├── sql/                      01_cleaning → 05_fares_tips (commented)
├── nyc_taxi_analysis.ipynb   profiling, cleaning log, EDA, model
├── powerbi/                  summary CSVs used by both dashboards
├── nyc_taxi_dashboard.pbix   Power BI dashboard
├── docs/index.html           web dashboard (GitHub Pages)
├── figures/                  charts and dashboard screenshots
├── reports/executive_summary.md
├── build_outputs.py
└── requirements.txt
```

## Limitations
NYC yellow taxis are a benchmark, not a forecast for Lagos: payment habits, pricing rules, traffic and demand timing all differ (see the executive summary). The data covers one winter quarter, contains no ride-hailing apps (Uber/Lyft), and has no driver IDs, so true hourly driver pay and idle time can't be measured.

---
**Titilope Onajobi** · Data Science, University of Lagos · [GitHub](https://github.com/titilopeee)
