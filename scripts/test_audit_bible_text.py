import json
import pathlib
import tempfile
import unittest
import zipfile

from audit_bible_text import load_source, analyze


class IntegrityTest(unittest.TestCase):
    def test_continuations_combined_labels_footnotes_and_suffix(self):
        with tempfile.TemporaryDirectory() as root:
            source = pathlib.Path(root) / "source.zip"
            codes = [f"B{i:02d}" for i in range(66)]
            with zipfile.ZipFile(source, "w") as z:
                for i, code in enumerate(codes):
                    body = (
                        f"\\id {code}\n\\c 1\n"
                        "\\v 1 一句。\\f - \\fr 1:1 \\ft 注释\\f*\n"
                        "\\b\n\\q1 第二句。\n\\p 第三句。\n\\m 第四句。\n"
                        "\\v 2-3 \\pn 名字\\pn*；\\add 补充\\add*。\n"
                        "\\d 标题不属于本节\n"
                    )
                    z.writestr(f"{i:03d}-{code}.usfm", body)
            rows, coords, books, chapters, _ = load_source(source)
            self.assertEqual(rows[(codes[0], 1, "1")], "一句。 第二句。 第三句。 第四句。")
            self.assertEqual(rows[(codes[0], 1, "2-3")], "名字；补充。")
            bible = {"books": [[c, c] for c in codes], "cards": [
                [i, 1, "1", "2-3", 1, 1, True, [
                    ["1", "一句。 第二句。 第三句。 第四句。"],
                    ["2-3", "名字；补充。"],
                ]] for i in range(66)
            ]}
            bible["cards"][0][7][0][1] = "一句。"
            summary, differences = analyze(bible, rows, coords, books, chapters)
            self.assertEqual(summary["nonWhitespaceDifferenceRows"], 1)
            self.assertEqual(differences[0]["kind"], "missing_suffix")
            self.assertTrue(summary["verseOrderMatches"])
            bible["cards"][0][7][0][1] = differences[0]["sourceText"]
            after, unresolved = analyze(bible, rows, coords, books, chapters)
            self.assertEqual(after["nonWhitespaceDifferenceRows"], 0)
            self.assertFalse(unresolved)

    def test_unknown_marker_fails_closed(self):
        from audit_bible_text import visible
        with self.assertRaises(ValueError):
            visible("一句 \\unknown 字")


if __name__ == "__main__":
    unittest.main()
