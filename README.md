# Sampling Statistics Explorer

A Streamlit app that answers common sampling questions. It accompanies the paper *Sampling Plans to Meet Regulatory Requirements for Material Verification* ([source](paper/sampling_plan2.qmd)), and its starting values are the paper's worked examples.

## Run it

```
pip install -r requirements.txt
streamlit run sampling_design.py
```

## What it answers

- How many samples do I need?
- Could my two samples come from the same population?
- What is the confidence interval for my sample?
- How many clean samples do I need?
- How sure am I after each test?

The 14 individual statistical tools are under **Advanced tools**. Every page has a downloadable report.

## Files

- `sampling_design.py`: navigation and the advanced tools
- `guided.py`: the five common questions
- `sampling_stats.py`: the calculations, with no interface code
- `ui.py`: shared components and the report
- `tests/`: run with `pip install pytest`, then `python -m pytest`

## Paper

Rendering the paper needs Quarto, R and a `decisions.csv` file in the repository root. That file isn't in this repository yet.
