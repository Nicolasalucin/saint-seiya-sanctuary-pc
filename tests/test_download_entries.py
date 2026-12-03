import sys, unittest, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "tools" / "perf"))
import download_entries as d

LOG = [
    "[gs] download 8x8 psm 00: 16 qwords, read 16 in 1 reads (frame 5600) sbp 1 sbw 1 ssax 0 ssay 0",
    "[gs] download 8x8 psm 00: 16 qwords, read 16 in 1 reads (frame 5601) sbp 1 sbw 1 ssax 0 ssay 0",
    "[gs] download 16x4 psm 02: 8 qwords, read 8 in 1 reads (frame 7000) sbp 1 sbw 1 ssax 0 ssay 0",
    "[gs] download 8x8 psm 00: 16 qwords, read 16 in 1 reads (frame 7001) sbp 1 sbw 1 ssax 0 ssay 0",
    "[batch-dump] frame 5601 command 3: shapes 10 (triangle 10), tiles 4, entries 40, groups 4, set-ups 1, screen box 0,0..20,10, X",
    "[batch-dump] frame 5601 command 4: shapes 6 (triangle 6), tiles 2, entries 8, groups 2, set-ups 1, screen box 5,5..15,10, X",
    "[batch-dump] frame 5602 command 3: shapes 4 (triangle 4), tiles 1, entries 12, groups 1, set-ups 1, screen box 0,0..10,10, X",
]


class T(unittest.TestCase):
    def test_window_and_means(self):
        r = d.analyze(LOG, 5601, 7000)
        self.assertEqual(r["downloads_total"], 2)
        self.assertEqual(r["downloads"], {("8x8", "00"): 1, ("16x4", "02"): 1})
        self.assertEqual(r["frames_listed"], 2)
        self.assertEqual(r["entries"], (48 + 12) / 2)
        self.assertEqual(r["shapes"], (16 + 4) / 2)
        self.assertEqual(r["box_px"], (200 + 50 + 100) / 2)


if __name__ == "__main__":
    unittest.main()
