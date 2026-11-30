# Tap Water Quality Monitor

A Streamlit dashboard built on the official tap water controls in France (2023 to 2026).
It's meant for a regional health agency (ARS) that has to decide where to act first:
which départements, which communes and which water networks have quality problems,
what causes them, and whether things are improving.

BDML individual project: Data Visualization, Data Storytelling & Business Intelligence.

## The question

Tap water in France is controlled very closely, and on average the results are good:
about 98% of samples meet the microbiological limits and 97% the chemical ones.
The national average hides two quite different situations though:

- bacteria problems (E. coli, enterococci), concentrated in mountain areas, Corsica and
  small rural networks, with a strong summer peak;
- chemical problems, mostly pesticide breakdown products and nitrates, concentrated
  in the big farming plains of the north and east.

The dashboard follows the story **problem → data → KPIs → analysis → insights →
implications → recommendations**, one page per step.

**Who uses it:** an ARS manager (or the health-environment team of a prefecture).
**Decisions it supports:** where to send inspectors and increase sampling, which networks
to upgrade first, which operators and mayors to contact, what to tell the public.

**Business questions**

1. How compliant is tap water, and is it getting better?
2. Which départements perform worst, compared with the national average and their region?
3. What causes non-compliance: bacteria, pesticides, nitrates, PFAS?
4. When do problems happen, and where are the anomalies?
5. Which areas need attention first, and what should be done?

## KPIs

| KPI | Definition |
|---|---|
| Samples analysed | Distinct samples taken by the ARS in the period (monitoring effort) |
| Microbiological compliance | % of samples within the microbiological limits (verdict `C` among `C`/`N`) |
| Physico-chemical compliance | % of samples within the chemical limits (`D`, temporary exemption, counts as compliant) |
| Communes affected | % of communes served by at least one network with a non-compliant sample |
| Exceedances per 10,000 analyses | Results above their legal limit, all regulated parameters |
| Nitrates above 50 mg/L | % of nitrate analyses above the legal limit |
| PFAS analyses / PFAS above 0.1 µg/L | Coverage and results of the new "sum of 20 PFAS" parameter |
| Attention score and status | Département scorecard (see below) |

Every KPI is compared with the same period of the previous year. Since 2026 stops in
September, a toggle restricts every year to January to September for a fair comparison.

**Scorecard rules.** A département gets one flag for each of: microbiological rate above
twice the national rate, chemical rate above twice the national rate, more than 5% of
nitrate analyses above 50 mg/L, a rate up by more than 1 point vs the previous year.
Two flags or more (or a rate above four times the national one) means *Priority*, one
flag means *Watch*. The attention score (0 to 100) is the average percentile rank of the
four indicators and is only used for ordering.

## Pages

1. **Problem**: context, target user, business questions
2. **Data & quality**: source, pipeline, data quality table, assumptions and limitations
3. **KPI overview**: KPI cards with year-on-year change, monthly seasonality, yearly comparison
4. **Territories**: choropleth map, top 15 ranking vs national average, bacteria vs chemistry
   scatter, benchmark of one département against its region and France, downloadable scorecard
5. **What goes wrong**: exceedances by parameter family and over time, top 15 parameters,
   nitrate distribution across networks, PFAS monitoring
6. **Drill-down**: one département, month by month against France (with anomalies
   highlighted), its communes and its worst networks
7. **Insights & recommendations**: findings computed from the filtered data, implications,
   recommendations

Filters in the sidebar (year, same-period toggle, regions) apply to every page.

## Data

**Source:** Ministère de la Santé, *Résultats du contrôle sanitaire de l'eau distribuée
commune par commune*, on data.gouv.fr:
https://www.data.gouv.fr/datasets/resultats-du-controle-sanitaire-de-leau-distribuee-commune-par-commune
(Licence Ouverte 2.0). Files used: `dis-2023.zip`, `dis-2024.zip`, `dis-2025.zip`, `dis-2026.zip`.

Each yearly zip has three files linked together:

- `DIS_PLV`: one row per sample and distribution network, with the compliance verdicts
- `DIS_RESULT`: one row per parameter measured (about 10 million rows a year)
- `DIS_COM_UDI`: which network (UDI) serves which commune

Département outlines for the map: `data/geo/departements.geojson`, from
[france-geojson](https://github.com/gregoiredavid/france-geojson) (IGN / INSEE data, open licence).

### Cleaning and transformations

The raw files are about 1.5 GB per year once unzipped, so `prepare_data.py` processes them
once with DuckDB and saves small parquet files (~6 MB in total) in `data/processed/`:

- everything is read as text first so INSEE codes (`01001`) and Corsica (`2A`, `2B`) stay intact,
  then département codes are normalised (`001` → `01`);
- samples: exact duplicates, invalid dates, missing verdicts and out-of-year dates are removed;
- results: only parameters with a legal limit are kept, the limit text is parsed into a number
  (`<=0,1 µg/L` → 0.1), missing and negative values and duplicates are dropped, and an
  exceedance is a value strictly above the limit;
- each regulated parameter is assigned to a family (pesticides, microbiology, nitrates,
  PFAS, metals, disinfection by-products, solvents/plastics, cyanotoxins, other);
- aggregations: département × month, network, commune, département × parameter, plus
  "year to date" columns for comparisons with the incomplete year.

The full data quality report (row counts, duplicates, missing values per year) is written to
[`docs/data_quality.md`](docs/data_quality.md) and shown on page 2.

### Limitations

- One sample can be attached to several networks, so the sample file repeats it. National
  counts use distinct samples.
- 30 to 46% of samples are taken upstream (treatment plant, catchment). The ministry treats
  them as representative of the tap water, so they're kept.
- There is no population per network in the dataset, so KPIs are per sample or per commune,
  not per inhabitant.
- More substances are searched for every year (PFAS compulsory since January 2026, new
  pesticide metabolites). Part of any increase in exceedances is better detection.
- Overseas départements appear in all tables and rankings but not on the map.

## Run it

Python 3.10 or newer.

```bash
git clone https://github.com/Florielle05/DataVizualisation.git
cd DataVizualisation
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

The app opens at http://localhost:8501. The processed data is already in the repo, so
nothing needs to be downloaded.

### Rebuild the data (optional)

```bash
python prepare_data.py                    # downloads 2023-2026 (~1.1 GB) and rebuilds data/processed
python prepare_data.py --years 2025 2026  # only some years
```

It takes about a minute once the zips are downloaded. If a download fails, the file URL has
probably changed on data.gouv.fr: update the `RESOURCES` dictionary at the top of the script.

## Project structure

```
DataVizualisation/
├── app.py                 # the Streamlit dashboard (7 pages)
├── prepare_data.py        # download + cleaning + aggregation (DuckDB)
├── utils/
│   ├── data.py            # cached loading of the processed tables
│   ├── metrics.py         # KPI definitions, scorecard, anomaly detection
│   ├── referentials.py    # département names, regions, map outlines
│   └── style.py           # colours, fonts, animations, plotly theme
├── data/
│   ├── processed/         # parquet tables used by the app + data_quality.csv
│   ├── geo/               # départements geojson
│   └── raw/               # zips downloaded by prepare_data.py (git-ignored)
├── docs/data_quality.md   # generated data quality report
├── requirements.txt
└── README.md
```

## Main findings (2025)

- 98.3% microbiological and 97.0% physico-chemical compliance, both slightly better than 2024.
  Still, 35% of communes had at least one non-compliant sample during the year.
- The départements with bacteria problems (Haute-Corse, Lozère, Hautes-Alpes, Drôme,
  Corse-du-Sud) are not the ones with chemical problems (Aube, Aisne, Somme, Pas-de-Calais, Oise).
- Pesticides cause more than half of all exceedances, mainly metabolites of chloridazone and
  chlorothalonil.
- Microbiological non-compliance is about three times higher from June to September than in winter.
- PFAS monitoring went from 332 analyses in 2023 to more than 16,000 in 2025.

The recommendations are on page 7 of the app.
