# Sampling Statistics Explorer

Common sampling and hypothesis testing problems, as a desktop app and as a Streamlit app. Both use the same pages and calculations, so they give the same results.

## Run the desktop app

```
python -m pip install -r requirements-desktop.txt
python desktop_app.py
```

It uses tkinter, which comes with Python on Windows, and doesn't need Streamlit.

## Build the standalone .exe

On Windows, double-click `build_exe.bat`, or run `.\build_exe.bat` in PowerShell. It needs Python and an internet connection. It creates a clean virtual environment in the temp folder, builds the app there, checks that every tool opens, then removes the environment.

The result is `dist/Sampling Statistics Explorer.exe`, one file that runs without Python. GitHub also builds and tests it for each change to the desktop app: open the latest **Windows app** run under the Actions tab and download it from Artifacts.

## Run the Streamlit app

```
python -m pip install -r requirements.txt
python -m streamlit run sampling_design.py
```

## Common tests

- Sample Size Determination
- Two-Sample Tests (means, variances or proportions)
- One-Sample Test and Confidence Interval
- Acceptance Sampling
- Bayesian Updating

The 14 individual statistical tools are under **Advanced tools**. Every page has a downloadable report.

## Files

- `desktop_app.py`: the desktop window
- `build_exe.bat`: builds the .exe in a clean virtual environment
- `desktop_app.spec`: how the .exe is built
- `icon/`: the app icon
- `desktop_page.py`: runs a page for the desktop app and records its inputs and results
- `sampling_design.py`: the Streamlit app
- `ui.py`: the Streamlit version of the inputs, results and charts
- `toolkit.py`: connects the pages to whichever app is running
- `common_tests.py`: the five common tests
- `advanced_tools.py`: the 14 individual tools
- `guides.py`: the purpose and variable descriptions for the common tests
- `sampling_stats.py`: the calculations, with no interface code
- `charts.py`: the charts, as drawn in the report and the desktop app
- `report.py`: the downloadable report
- `tests/`: run with `pip install pytest`, then `python -m pytest`. The window tests need a screen and tkinter

## Paper

The `paper/` folder holds a separate tutorial on sampling design. The app doesn't depend on it. Rendering it needs Quarto and R.
