import datetime
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import halicrime


class EventCursor:
    def __init__(self):
        self.events = set()
        self.inserts = []
        self.rowcount = 0
        self.fail_insert = False

    def execute(self, query, params):
        if query.lstrip().startswith('SELECT'):
            self.rowcount = int(params in self.events)
        else:
            if self.fail_insert:
                raise RuntimeError('Database temporarily unavailable')
            self.inserts.append(params)
            self.events.add((params[3], params[2], params[5]))

    def close(self):
        pass


class ImportTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.cursor = EventCursor()
        self.feed = json.dumps({
            'type': 'FeatureCollection',
            'crs': {'properties': {'name': 'EPSG:3857'}},
            'features': [{
                'geometry': {'coordinates': [-7079202.16366436, 5571909.76929739]},
                'properties': {
                    'evt_rin': 1560277,
                    'evt_date': 'Tue, 17 Nov 2026 00:00:00 GMT',
                    'location': 'O\'BRIEN "STREET"',
                    'rucr': 1430,
                    'rucr_ext_d': 'ASSAULT',
                },
            }],
        }).encode()
        patches = [
            patch.object(halicrime, 'CURRENT_DIR', self.directory.name),
            patch.object(halicrime, 'get_db_connection', return_value=self.cursor),
            patch.object(halicrime.urllib.request, 'urlopen',
                         side_effect=lambda url, **kwargs: io.BytesIO(self.feed)),
        ]
        for patcher in patches:
            patcher.start()
            self.addCleanup(patcher.stop)

    def test_unchanged_cached_feed_still_populates_empty_database(self):
        data = Path(self.directory.name, 'data')
        data.mkdir()
        (data / 'latest_events.geojson').write_bytes(self.feed)
        halicrime.load_data()
        self.assertEqual(len(self.cursor.inserts), 1)
        values = self.cursor.inserts[0]
        self.assertAlmostEqual(values[0], 44.684, places=3)
        self.assertAlmostEqual(values[1], -63.594, places=2)
        self.assertEqual(values[3], datetime.date(2026, 11, 17))
        self.assertEqual(values[4], 'O\'BRIEN "STREET"')

    def test_repeated_import_does_not_duplicate_events(self):
        halicrime.load_data()
        halicrime.load_data()
        self.assertEqual(len(self.cursor.inserts), 1)

    def test_failed_database_insert_retries_unchanged_feed(self):
        self.cursor.fail_insert = True
        with self.assertRaisesRegex(RuntimeError, 'temporarily unavailable'):
            halicrime.load_data()
        self.cursor.fail_insert = False
        halicrime.load_data()
        self.assertEqual(len(self.cursor.inserts), 1)

    def test_arcgis_in_progress_response_is_retried(self):
        pending = json.dumps({'status': 'InProgress'}).encode()
        with patch.object(halicrime.urllib.request, 'urlopen',
                          side_effect=[io.BytesIO(pending), io.BytesIO(self.feed)]), \
                patch.object(halicrime.time, 'sleep') as sleep:
            halicrime.load_data()
        sleep.assert_called_once_with(5)
        self.assertEqual(len(self.cursor.inserts), 1)

    def test_unready_download_preserves_valid_cache(self):
        data = Path(self.directory.name, 'data')
        data.mkdir()
        latest = data / 'latest_events.geojson'
        latest.write_bytes(self.feed)
        self.feed = json.dumps({'status': 'InProgress'}).encode()
        with patch.object(halicrime.time, 'sleep'), self.assertRaisesRegex(RuntimeError, 'still being generated'):
            halicrime.load_data()
        self.assertEqual(json.loads(latest.read_bytes())['type'], 'FeatureCollection')
        self.assertEqual(len(self.cursor.inserts), 0)

    def test_standard_geojson_without_crs_uses_longitude_latitude(self):
        feed = json.loads(self.feed)
        del feed['crs']
        feed['features'][0]['geometry']['coordinates'] = [-63.59, 44.68]
        self.feed = json.dumps(feed).encode()
        halicrime.load_data()
        self.assertEqual(self.cursor.inserts[0][:2], (44.68, -63.59))

    def test_invalid_download_is_rejected(self):
        self.feed = json.dumps({'error': 'Unavailable'}).encode()
        with self.assertRaisesRegex(ValueError, 'FeatureCollection'):
            halicrime.load_data()
        self.assertFalse(Path(self.directory.name, 'data').exists())


if __name__ == '__main__':
    unittest.main()
