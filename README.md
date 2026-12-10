# DataLens - Final Project (INFT-5103, Milestone 5)

**Author:** Md Hasan Ali Emon

## 1. Overview
DataLens is a Flask web application that loads a CSV or Excel dataset, detects each column's type, cleans it
(missing values, invalid values, duplicates) and lets you explore it through five connected pages:
**Home, Dashboard, Analysis, Charts and Export**. Nothing is hard-coded to one dataset. It works on the instructor's
`Student_Performance_Dataset.csv` (200 students, 10 attributes) and on any other CSV/.xlsx file.
With no file loaded it shows clearly labeled placeholder data.

## 2. Requirements
- Python >=3.10
- Dependencies (`requirements.txt`): Flask >= 3.0, pandas >= 2.0, openpyxl >= 3.1, matplotlib >= 3.8 *please check requirements.txt* file

## 3. Installation
```
pip install -r requirements.txt
```

## 4. Dataset location
All datasets are in the `datasets/` folder:
- `Student_Performance_Dataset.csv` - instructor dataset
- `SAMPLE_fictional_students.csv`, `SAMPLE_fictional_plots.csv` - fictional demo files
- `error_cases/` - files used to test error handling

Any .csv/.xlsx placed in `datasets/` appears in the Home page list, files can also be uploaded from Home.

## 5. How to run
```
python run.py
```
Open http://127.0.0.1:5000 and press Ctrl+C in the terminal to stop.
On Home choose `Student_Performance_Dataset.csv` under "load a file from the datasets folder" and click **Load**.

## 6. Features
| Page | What it does |
|---|---|
| Home | Load a dataset from the folder or upload one, shows the cleaning report like empty rows, duplicates, invalid values |
| Dashboard | Table with **search** (Student ID such as S0042), **filter** (by Program, Academic_Year, Grade, or a numeric range), **sort** (click any heading, Overall_Score, Attendance_Percent, Study_Hours_Per_Week), paging, **Reset**, and a "no records match" message |
| Analysis | Total records, mean, SD, min, quartiles, max for every numeric column, counts by category, average by group, strongest correlations, and a **pass/fail split** (default score >= 60 passes) |
| Charts | Histogram, bar, pie, scatter, box and line charts with title |
| Export | Download the filtered records as CSV, **Download statistics (CSV)** on Analysis, **Save chart as PNG** on Charts |

Design: object-oriented and modular - routes (`app/routes.py`) -> query parameters (`app/queries.py`) ->
validation (`app/validators.py`) -> `DatasetHandler` class (`app/dataset_handler.py`, pandas) -> statistics
(`app/analysis.py`) -> charts (`app/charts.py`). Invalid input never crashes the app, it shows a message instead.

## 7. Tests
```
python -m unittest discover -s tests -v
```
27 automated tests (navigation, uploads, search, filter, sort, paging, charts, export, cleaning, analysis, instructor
dataset, pass or fail, statistics download, chart download). Results of the 10 documented test cases and the
screenshots are in `testing_evidence/` and `screenshots/`.

## 8. Folder layout
```
app/               application code
datasets/          dataset collections including instructor given
sample_exports/    CSV and PNG files exported from the running app
screenshots/       website screenshots
testing_evidence/  unit test output and test case results
tests/             automated tests
run.py  requirements.txt  README.md
```

## 9. Known limitations
- The whole dataset is held in memory, so very large files with hundreds of thousands of rows will be slow.
- Uploads are limited in size.
- Only the first sheet of an Excel workbook is read.
- Charts are static images, not interactive.
- Single-user local application
