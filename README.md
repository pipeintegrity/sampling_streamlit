# Sampling Statistics Explorer

A Streamlit app for common sampling and hypothesis testing problems.

## Run it

```
pip install -r requirements.txt
streamlit run sampling_design.py
```

## Common tests

- Sample Size Determination
- Two-Sample Tests (means, variances or proportions)
- One-Sample Test and Confidence Interval
- Acceptance Sampling
- Bayesian Updating

The 14 individual statistical tools are under **Advanced tools**. Every page has a downloadable report.

## Files

- `sampling_design.py`: navigation and the advanced tools
- `common_tests.py`: the five common tests
- `guides.py`: the purpose and variable descriptions for the common tests
- `sampling_stats.py`: the calculations, with no interface code
- `ui.py`: shared components, which also record what the report needs
- `report.py`: the downloadable report, with charts drawn as SVG
- `tests/`: run with `pip install pytest`, then `python -m pytest`

## Paper

The `paper/` folder holds a separate tutorial on sampling design. The app doesn't depend on it. Rendering it needs Quarto, R and a `decisions.csv` file in the repository root. That file isn't in this repository yet.
