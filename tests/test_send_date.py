import unittest
import send_date


class Dates(unittest.TestCase):
    def test_relative_labels_use_phone_calendar_across_year_and_leap_day(self):
        for label,now,expected in [
            ("09:20 Hôm nay","2026-01-02","2026-01-02"),
            ("09:20 Hôm qua","2026-01-01","2025-12-31"),
            ("09:20 4 ngày trước","2026-01-02","2025-12-29"),
            ("09:20 5 ngày trước","2024-03-02","2024-02-26"),
            ("09:20 Hôm kia","2024-03-02","2024-02-29")]:
            with self.subTest(label=label):
                actual,source=send_date.resolve(label,now)
                self.assertEqual(actual,expected)
                self.assertEqual(source,"viewer-relative-device-date")

    def test_weekdays_backtrack_from_previous_photo_instead_of_current_week(self):
        day,origin=send_date.resolve("10:20 Thứ ba","2026-12-17","2026-12-10","09:00")
        self.assertEqual(day,"2026-12-08")
        self.assertEqual(origin,"viewer-weekday-backtracked")
        self.assertEqual(send_date.resolve("10:20 Thứ ba","2026-12-17",day,"09:00")[0],"2026-12-01")
        self.assertEqual(send_date.resolve("09:00 Thứ 3","2026-12-17",day,"09:00")[0],day)
        self.assertEqual(send_date.resolve("08:20 Chủ nhật","2026-12-17","2026-12-08")[0],"2026-12-06")

    def test_short_date_rolls_year_back_and_explicit_date_is_preserved(self):
        self.assertEqual(send_date.resolve("10:20 31/12","2026-01-02")[0],"2025-12-31")
        self.assertEqual(send_date.resolve("10:20 31/12/2024","2026-01-02")[0],"2024-12-31")
        self.assertEqual(send_date.resolve("10:20 29 thg 2","2025-01-02")[0],"2024-02-29")
        self.assertEqual(send_date.resolve("10:20 31/02/2025","2026-01-02")[0],"")

    def test_counter_and_missing_date_do_not_invent_a_day(self):
        self.assertEqual(send_date.resolve("1/500 ảnh","2026-01-02"),("","unknown"))
        self.assertEqual(send_date.resolve("09:20","2026-01-02"),("","unknown"))
