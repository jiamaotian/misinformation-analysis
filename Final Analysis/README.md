# Final Analysis

This folder contains the final Community Notes Explorer dashboard for the Requests and Notes tabs.

## Run locally

From the repository root:

```sh
python -m pip install -r "Final Analysis/requirements.txt"
python -m streamlit run "Final Analysis/main.py"
```

## Deploy with Streamlit Community Cloud

Select the team repository, the `clean-poying` branch, and `Final Analysis/main.py` as the entry point. Open the deployed URL while signed out and check both tabs using the [English demo and acceptance guide](FINAL_DEMO_GUIDE.en.md). The defaults are **53.3% Standard coverage** and **985,734 classified Notes**.

## Data and verification

The app uses the included `dashboard_browser_data.js`, derived from the analysis team's handoff. The display file contains daily counts and completed-note waiting times for computing medians after filtering. The full ZIP and row-level tables are stored separately.

To rebuild and reconcile the display data, make the private handoff outputs available under `data/dashboard_handoff/final-analysis/outputs/` at the repository root, then run:

```sh
python "Final Analysis/build_dashboard_browser_data.py"
python "Final Analysis/verify_final_dashboard.py"
```
