"""Run from the repository root. No hardware or server is needed."""
import sqlite3
import sys
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "gateway"))
import heartbeat
import offline_store as db
import uploader


class GatewayTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        path = patch.object(db, "DB_PATH", Path(folder.name) / "test.db")
        path.start()
        self.addCleanup(path.stop)
        db.init_db()
        self.data = {"eventId": "A001", "result": "OK"}
        db.save_record(self.data)

    def test_duplicate_and_restart(self):
        db.save_record(dict(self.data, result="NG"))
        db.init_db()
        self.assertEqual(db.get_records(), [self.data])

    def test_atomic_move(self):
        with closing(sqlite3.connect(db.DB_PATH)) as conn:
            conn.execute("""CREATE TRIGGER fail_delete BEFORE DELETE ON pending_records
                            BEGIN SELECT RAISE(ABORT, 'simulated failure'); END""")
        with self.assertRaises(sqlite3.IntegrityError):
            db.move_to_failed(self.data, "400")
        self.assertEqual(db.get_record_counts(), (1, 0))

    def test_heartbeat(self):
        self.addCleanup(heartbeat.update_state, *heartbeat.get_state())
        db.move_to_failed(self.data, "409")
        heartbeat.update_state(True, "OFF")
        with patch.object(heartbeat.requests, "post") as post:
            post.return_value.status_code = 200
            heartbeat.send_heartbeat()
        self.assertEqual(post.call_args.kwargs["json"], {
            "deviceId": uploader.DEVICE_ID, "espConnected": True,
            "mode": "OFF", "pendingCount": 0, "failedCount": 1,
        })

    def test_retry_same_event(self):
        with patch.object(uploader.requests, "post") as post, patch.object(uploader.time, "sleep"):
            post.side_effect = [uploader.requests.Timeout(),
                                SimpleNamespace(status_code=200, text="duplicate")]
            self.assertEqual(uploader.upload_record(self.data), uploader.UploadResult.SUCCESS)
            self.assertEqual([c.kwargs["json"]["eventId"] for c in post.call_args_list],
                             ["A001", "A001"])

    def test_rejection(self):
        with patch.object(uploader.requests, "post") as post:
            post.return_value = SimpleNamespace(status_code=400, text="invalid")
            self.assertEqual(uploader.upload_record(self.data), uploader.UploadResult.FAILED)
            post.assert_called_once()
