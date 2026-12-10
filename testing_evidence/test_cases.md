# DataLens - Documented test cases (Milestone 5)

Actual results were captured by running the application (see screenshots/ and unit_test_output.txt).

| ID | Description | Input | Expected | Actual | Pass/Fail | Correction |
|---|---|---|---|---|---|---|
| TC-01 | Load the instructor dataset | Home > choose Student_Performance_Dataset.csv > Load | 200 rows, 10 columns loaded; cleaning report shows no problems | Loaded 'Student_Performance_Dataset.csv': 200 rows, 10 columns. | Pass | None |
| TC-02 | Search by Student ID | Dashboard search: S0042 | Exactly 1 record | 1 of 200 records match. | Pass | Search placeholder reworded to mention Student ID |
| TC-03 | Filter by grade | Filter Grade equals A | 8 records (A = score 90 or above) | 8 of 200 records match. | Pass | None |
| TC-04 | Range filter with sort | Overall_Score between 60 and 70, sort by Overall_Score descending | 74 records, highest first | 74 of 200 records match; top row is the highest score in range | Pass | None |
| TC-05 | Search combined with filter | Search Cybersecurity + Study_Hours_Per_Week greater than 20 | 19 records, all Cybersecurity | 19 of 200 records match. | Pass | None |
| TC-06 | No matching records | Search zzzz | Friendly no-match message and a Reset link | No records match your search or filter. Try different values or click Reset. | Pass | None |
| TC-07 | Incomplete range filter | Overall_Score between 60 (no upper value) | Error message, no crash | A range filter needs both a lower and an upper value. | Pass | None |
| TC-08 | Wrong filter for a text column | Program greater than 3 | Error message explaining the problem | Column 'Program' is not numeric. Use 'contains' or 'equals' for it. | Pass | None |
| TC-09 | Pass / fail split | Analysis: Overall_Score, pass mark 60 | 166 pass (83.0%), 34 fail (17.0%), equal to the 34 F grades | 166 (83.0%) pass, 34 (17.0%) fail | Pass | None |
| TC-10 | Download statistics and chart | Analysis > Download statistics; Charts > Save chart as PNG | A CSV with the summaries and a valid PNG file | statistics_summary.csv (26 lines) and PNG starting with the PNG signature | Pass | Scatter preset first used Academic_Year (4 values); changed to pick a column with more than 8 distinct values (Study_Hours_Per_Week) |
| TC-11 | Chart that cannot be drawn | Pie chart of Student_ID | Message instead of an unreadable chart | Column 'Student_ID' has 200 distinct values; a pie chart is limited to 8. Use a bar chart instead. | Pass | None |
| TC-12 | Unsupported / empty files | Upload notes.txt, empty.csv, header_only.csv | Each rejected with its own message; loaded dataset stays | Unsupported file type '.txt'. Use .csv or .xlsx. / The file is empty. Please upload a file that contains data. / The file has column headers but no data rows. Dataset still: Student_Performance_Dataset.csv | Pass | None |
