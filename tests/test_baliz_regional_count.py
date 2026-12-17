import sqlite3
import unittest
from datetime import datetime
from unittest.mock import patch

from modules.assistant.network_plan import regional_repeater_count
from modules.repeater_geography import create_department_cache, regional_reply, repeater_geography


class RegionalCountTest(unittest.TestCase):
    def test_questions(self):
        for suffix, code, hours in [
            ('dans le Finistère ?', '29', 24), ('dans les Côtes-d’Armor', '22', 24),
            ('en Ille-et-Vilaine', '35', 24), ('actifs dans le Morbihan', '56', 24),
            ('dans le 29 sur 7 jours', '29', 168), ('en France', 'FR', 24),
            ('en Bretagne ces 24 dernières heures', 'BZH', 24), ('fr-44', '44', 24),
            ('dans le département du Finistère', '29', 24),
            ('dans le 29', '29', 24), ('en Bretagne', 'BZH', 24),
        ]:
            with self.subTest(suffix=suffix):
                self.assertEqual(regional_repeater_count('Baliz combien de répéteur ' + suffix),
                                 {'area': code, 'hours': hours})
        for q in ['combien de répéteurs sur 29 h', 'répéteurs par département',
                  'combien de répéteurs en Allemagne', 'liste des relais du 22']:
            self.assertIsNone(regional_repeater_count(q))
        self.assertIn('error', regional_repeater_count('combien de relais en France depuis 500 jours'))

    def test_local_counts(self):
        db = sqlite3.connect(':memory:')
        self.addCleanup(db.close)
        db.execute('CREATE TABLE complete_contact_tracking(id INTEGER PRIMARY KEY, public_key, '
                   'role, latitude, longitude, country, last_heard)')
        create_department_cache(db.cursor())
        now = 1760000000
        for key, dept, country, age in [('abc', '22', 'France', 3), ('ABC', '29', 'FR', 1),
                                        ('def', '35', None, 48), ('ghi', None, 'France', 1),
                                        ('jkl', None, 'UK', 1), ('mno', None, None, 1),
                                        ('pqr', '44', 'FR', 2)]:
            db.execute("INSERT INTO complete_contact_tracking VALUES(NULL, ?, 'repeater', ?, 0, ?, ?)",
                       (key, dept, country, datetime.fromtimestamp(now - age * 3600)))
        db.execute("INSERT INTO complete_contact_tracking VALUES(NULL, 'mobile', 'companion', '29', 0, 'France', ?)",
                   (datetime.fromtimestamp(now - 60),))
        with patch('modules.repeater_geography.department_at', side_effect=lambda lat, lon: lat):
            known = repeater_geography(db, now=now, hours=0)
            recent = repeater_geography(db, now=now)
        self.assertEqual(recent.departments['29'], 1)
        self.assertEqual(known.total, 6)
        self.assertIn('0 répéteur', regional_reply(known, '22', 0))
        self.assertEqual(regional_reply(known, '29', 0), 'Finistère • 1 répéteur connu de Baliz.')
        self.assertIn('2 répéteurs', regional_reply(known, 'BZH', 0))
        self.assertIn('4 répéteurs', regional_reply(known, 'FR', 0))
        self.assertIn('3 répéteurs entendus par Baliz sur 24 h', regional_reply(recent, 'FR', 24))
