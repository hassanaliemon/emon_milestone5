"""Run:  python -m unittest discover -s tests -v"""
import io
import os
import unittest

from app import create_app

SAMPLE = os.path.join(os.path.dirname(__file__), "..", "datasets")


def upload(client, name, data):
    return client.post("/", data={"dataset": (io.BytesIO(data), name)}, content_type="multipart/form-data")


def sample_bytes():
    with open(os.path.join(SAMPLE, "SAMPLE_fictional_plots.csv"), "rb") as f:
        return f.read()


class NavigationTests(unittest.TestCase):
    def setUp(self):
        self.client = create_app({"TESTING": True}).test_client()

    def test_four_views_load(self):
        for path in ["/", "/dashboard", "/charts", "/export"]:
            self.assertEqual(self.client.get(path).status_code, 200, path)

    def test_unknown_page_is_404(self):
        self.assertEqual(self.client.get("/nope").status_code, 404)


class UploadTests(unittest.TestCase):
    def setUp(self):
        self.client = create_app({"TESTING": True}).test_client()

    def test_no_file(self):
        r = self.client.post("/", data={}, content_type="multipart/form-data")
        self.assertEqual(r.status_code, 400)
        self.assertIn(b"No file selected", r.data)

    def test_unsupported_type(self):
        r = upload(self.client, "notes.txt", b"hello")
        self.assertEqual(r.status_code, 400)
        self.assertIn(b"Unsupported file type", r.data)

    def test_empty_file(self):
        r = upload(self.client, "empty.csv", b"")
        self.assertEqual(r.status_code, 400)
        self.assertIn(b"The file is empty", r.data)

    def test_error_keeps_previous_data(self):
        upload(self.client, "ok.csv", sample_bytes())
        upload(self.client, "empty.csv", b"")
        self.assertIn(b"ok.csv", self.client.get("/dashboard").data)

    def test_success_redirects_and_shows_file(self):
        self.assertEqual(upload(self.client, "plots.csv", sample_bytes()).status_code, 302)
        page = self.client.get("/dashboard").data
        self.assertIn(b"plot_id", page)
        self.assertIn(b"Loaded file: plots.csv", page)


class DashboardTests(unittest.TestCase):
    def setUp(self):
        self.client = create_app({"TESTING": True}).test_client()

    def test_pagination(self):
        self.assertIn(b"page 1 of 3", self.client.get("/dashboard").data)
        self.assertIn(b"Sample 11", self.client.get("/dashboard?page=2").data)

    def test_search_match(self):
        self.assertIn(b"6 of 24 records match", self.client.get("/dashboard?q=alpha").data)

    def test_search_no_match(self):
        self.assertIn(b"No records match", self.client.get("/dashboard?q=zzzz").data)

    def test_filter_non_numeric_value(self):
        r = self.client.get("/dashboard?column=value&operator=gt&value=abc").data
        self.assertIn(b"need numeric values", r)

    def test_sort_descending(self):
        self.assertIn(b"Sample 24", self.client.get("/dashboard?sort=id&dir=desc").data)


class ChartExportTests(unittest.TestCase):
    def setUp(self):
        self.client = create_app({"TESTING": True}).test_client()

    def test_chart_text_column(self):
        self.assertIn(b"Bar chart", self.client.get("/charts?kind=bar&x=category").data)

    def test_export_keeps_whole_numbers(self):
        upload(self.client, "plots.csv", sample_bytes())
        csv_text = self.client.get("/export/download").data.decode()
        self.assertIn("P001,Wheat,North,12.5,3200,410", csv_text)
        self.assertNotIn("3200.0", csv_text)


class WorkflowTest(unittest.TestCase):
    """The complete workflow: upload -> search -> chart -> export."""

    def test_full_workflow(self):
        client = create_app({"TESTING": True}).test_client()
        self.assertEqual(upload(client, "plots.csv", sample_bytes()).status_code, 302)
        self.assertIn(b"5 of 20 records match", client.get("/dashboard?q=wheat").data)
        self.assertIn(b"Bar chart", client.get("/charts?kind=bar&x=crop").data)
        lines = client.get("/export/download?q=wheat").data.decode().strip().splitlines()
        self.assertEqual(len(lines), 6)


class Milestone4Tests(unittest.TestCase):
    """Cleaning, range filter, analysis page and chart errors on a second, different dataset."""

    def setUp(self):
        self.client = create_app({"TESTING": True}).test_client()
        self.client.post("/load-dataset", data={"name": "SAMPLE_fictional_students.csv"})

    def test_cleaning_report(self):
        page = self.client.get("/analysis").data
        self.assertIn(b"3 removed", page)          # duplicates
        self.assertIn(b"invalid value", page)      # 'abc' in gpa

    def test_range_filter(self):
        page = self.client.get("/dashboard?column=gpa&operator=between&value=3.5&value2=4").data
        self.assertIn(b"records match", page)
        bad = self.client.get("/dashboard?column=gpa&operator=between&value=3.5").data
        self.assertIn(b"needs both a lower and an upper value", bad)

    def test_group_summary_and_correlation(self):
        page = self.client.get("/analysis?grp=major&val=gpa").data
        self.assertIn(b"Highest average gpa", page)
        self.assertIn(b"study_hours_week", page)

    def test_chart_errors_are_friendly(self):
        page = self.client.get("/charts?kind=pie&x=student_id").data
        self.assertIn(b"limited to 8", page)
        page = self.client.get("/charts?kind=histogram&x=major").data
        self.assertIn(b"needs a numeric X column", page)

    def test_unknown_dataset_name_rejected(self):
        r = self.client.post("/load-dataset", data={"name": "../secret.csv"})
        self.assertEqual(r.status_code, 400)


class InstructorDatasetTest(unittest.TestCase):
    def test_student_performance_dataset(self):
        client = create_app({"TESTING": True}).test_client()
        r = client.post("/load-dataset", data={"name": "Student_Performance_Dataset.csv"}, follow_redirects=True)
        self.assertIn(b"200 rows, 10 columns", r.data)
        page = client.get("/analysis?grp=Program&val=Overall_Score").data
        self.assertIn(b"Highest average Overall_Score", page)
        self.assertIn(b"Information Technology", page)


class FinalFeatureTests(unittest.TestCase):
    """Pass/fail, statistics download, chart presets and chart download (instructor dataset)."""

    def setUp(self):
        self.client = create_app({"TESTING": True}).test_client()
        self.client.post("/load-dataset", data={"name": "Student_Performance_Dataset.csv"})

    def test_pass_fail_split(self):
        page = self.client.get("/analysis?pfc=Overall_Score&pfm=60").data
        self.assertIn(b"166 (83.0%)", page)
        self.assertIn(b"34 (17.0%)", page)

    def test_bad_pass_mark_is_reported(self):
        page = self.client.get("/analysis?pfm=abc").data
        self.assertIn(b"not a number", page)

    def test_statistics_download(self):
        r = self.client.get("/analysis/download?grp=Program&val=Overall_Score&pfc=Overall_Score&pfm=60")
        self.assertEqual(r.status_code, 200)
        self.assertIn("text/csv", r.headers["Content-Type"])
        for part in (b"Numeric summary", b"Group summary", b"Pass / fail", b"Information Technology"):
            self.assertIn(part, r.data)

    def test_chart_presets_and_png_download(self):
        page = self.client.get("/charts").data
        self.assertIn(b"Grade distribution", page)
        r = self.client.get("/charts/download?kind=scatter&x=Study_Hours_Per_Week&y=Overall_Score&hue=Program")
        self.assertEqual(r.mimetype, "image/png")
        self.assertTrue(r.data.startswith(b"\x89PNG"))

    def test_chart_download_with_bad_choice_redirects(self):
        r = self.client.get("/charts/download?kind=pie&x=Student_ID")
        self.assertEqual(r.status_code, 302)

    def test_search_by_student_id_and_filter_by_grade(self):
        self.assertIn(b"1 of 200 records match", self.client.get("/dashboard?q=S0042").data)
        self.assertIn(b"8 of 200 records match", self.client.get("/dashboard?column=Grade&operator=equals&value=A").data)


if __name__ == "__main__":
    unittest.main()
