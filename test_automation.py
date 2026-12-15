import unittest
from release_tracker import numbered,allowed
from release_catalog import SCOPE
from cloud_sync import valid_collection
class AutomationTests(unittest.TestCase):
    def test_number(self):
        self.assertEqual(numbered("asterix","Αστερίξ 42 – Νέα ιστορία"),(42,"Νέα ιστορία"))
        self.assertEqual(numbered("idefix","Ο Ιντεφίξ και οι Ανυπότακτοι # 03 – Νέο τεύχος"),(3,"Νέο τεύχος"))
        self.assertIsNone(numbered("asterix","60 Παιχνίδια με τον Αστερίξ-01 – Παιχνίδια"))
        self.assertIsNone(numbered("rantanplan","Λούκυ Λουκ 89 – Η Κιβωτός του Ραντανπλάν"))
    def test_scope(self):
        self.assertEqual(len(SCOPE),5)
        self.assertTrue(valid_collection({"arkas-27":{"owned":True}}))
        self.assertFalse(valid_collection({"marvel-1":{"owned":True}}))
        self.assertFalse(allowed("https://mamouthcomix.gr.evil.example/product/test","asterix"))
if __name__=="__main__":unittest.main()
