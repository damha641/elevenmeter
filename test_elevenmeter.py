"""Tests without a network: the API and the notifications are replaced by fakes."""
import contextlib
import io
import os
import tempfile
import unittest
from unittest import mock

import elevenmeter as em


def match(status, elapsed=0, home=0, away=0, match_id=1):
    return {
        'fixture': {'id': match_id, 'timestamp': 100, 'status': {'short': status, 'elapsed': elapsed}},
        'teams': {'home': {'id': 26, 'name': 'Argentina'}, 'away': {'id': 2, 'name': 'France'}},
        'league': {'id': 1, 'name': 'World Cup', 'country': 'World', 'season': 2022, 'round': 'Final'},
        'goals': {'home': home, 'away': away},
        'score': {'penalty': {'home': 4, 'away': 2} if status == 'PEN' else {'home': None, 'away': None}},
    }


class ElevenMeterTest(unittest.TestCase):
    def setUp(self):
        for box in (*em.app_data.values(), em.problems):
            box.clear()
        em.database = em.open_database(':memory:')  # A fresh, empty database for every test

    def poll(self, *live):
        with mock.patch.object(em, 'call_api', return_value=list(live)):
            em.poll_matches()

    def test_one_notification_per_shootout(self):
        with mock.patch.object(em, 'trigger_push_notification', return_value=True) as push:
            self.poll(match('ET', 120))
            push.assert_not_called()
            self.poll(match('P', 120))
            self.poll(match('P', 120))
            self.poll(match('PEN', 120))
        push.assert_called_once_with('Argentina - France')
        self.assertEqual(len(em.app_data['finished_penalties']), 1)
        self.assertEqual(em.app_data['ongoing'], [])

    def test_any_match_is_notified_even_if_not_in_the_calendar(self):
        with mock.patch.object(em, 'trigger_push_notification', return_value=True) as push:
            self.poll(match('P', 120, match_id=7))
        push.assert_called_once()

    def test_shootout_that_ended_between_two_polls(self):
        with mock.patch.object(em, 'trigger_push_notification', return_value=True) as push:
            self.poll(match('PEN', 120, match_id=8))  # was over before we followed it
            push.assert_not_called()
            self.poll(match('ET', 120))
            self.poll(match('PEN', 120))
        push.assert_called_once()

    def test_failed_notification_is_sent_again(self):
        answers = [mock.Mock(raise_for_status=mock.Mock(side_effect=em.requests.HTTPError('500'))), mock.Mock()]
        with mock.patch.object(em.requests, 'post', side_effect=answers) as post:
            for _ in range(3):
                self.poll(match('P', 120))
        self.assertEqual(post.call_count, 2)

    def test_failed_request_keeps_the_matches_and_is_reported(self):
        em.app_data['ongoing'].append(match('ET', 119))
        for answer in ({'side_effect': em.requests.ConnectionError('offline')},
                       {'return_value': mock.Mock(json=lambda: {'errors': {'requests': 'limit'}, 'response': []})}):
            with mock.patch.object(em.requests, 'get', **answer):
                em.poll_matches()
        self.assertEqual(len(em.app_data['ongoing']), 1)
        self.assertEqual(len(em.problems), 2)

    def test_new_day_replaces_upcoming_but_keeps_ongoing(self):
        em.app_data['ongoing'].append(match('ET', 119))
        em.app_data['upcoming'].append(match('NS', match_id=2))
        with mock.patch.object(em, 'call_api', return_value=[match('ET', 119), match('NS', match_id=3)]), \
             mock.patch.object(em, 'is_first_leg', return_value=False):
            self.assertTrue(em.fetch_cup_matches('2022-12-19'))
        self.assertEqual([m['fixture']['id'] for m in em.app_data['upcoming']], [3])
        self.assertEqual(len(em.app_data['ongoing']), 1)

    def test_no_second_notification_after_a_restart(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, 'elevenmeter.db')
            with mock.patch.object(em, 'trigger_push_notification', return_value=True) as push:
                em.database = em.open_database(path)
                self.poll(match('P', 120))
                em.database.close()

                em.database = em.open_database(path)  # As if the program had been restarted
                self.poll(match('P', 120))
                em.database.close()
        push.assert_called_once()

    def test_result_is_saved_and_counted(self):
        with mock.patch.object(em, 'trigger_push_notification', return_value=True):
            self.poll(match('P', 120))
            self.poll(match('PEN', 120))
            self.poll(match('PEN', 120, match_id=9))  # Never notified, so not saved
        rows = em.database.execute('SELECT home_team, home_penalties, away_penalties FROM shootouts').fetchall()
        self.assertEqual(rows, [('Argentina', 4, 2)])

        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            em.print_statistics()
        self.assertIn('1 penalty shootouts saved', output.getvalue())
        self.assertIn('home team won 1 of 1', output.getvalue())
        self.assertIn('1 | World Cup (World)', output.getvalue())

    def test_first_leg_is_left_out(self):
        first, second = match('NS'), match('NS', match_id=2)
        second['fixture']['timestamp'] = 200
        with mock.patch.object(em, 'call_api', return_value=[second, first]):
            self.assertTrue(em.is_first_leg(first))
            self.assertFalse(em.is_first_leg(second))

    def test_polls_faster_when_a_shootout_is_close(self):
        for live, seconds in ((match('1H', 30), 60), (match('2H', 89, 1, 1), 20),
                              (match('2H', 89, 2, 1), 60), (match('P', 120), 15)):
            em.app_data['ongoing'][:] = [live]
            self.assertEqual(em.get_current_gear(), seconds)


if __name__ == '__main__':
    unittest.main()
