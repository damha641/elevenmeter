"""Tester utan nätverk: API:et och notiserna är utbytta mot låtsasversioner."""
import unittest
from unittest import mock

import elevenmeter as em


def match(status, elapsed=0, home=0, away=0, match_id=1):
    return {
        'fixture': {'id': match_id, 'timestamp': 100, 'status': {'short': status, 'elapsed': elapsed}},
        'teams': {'home': {'id': 26, 'name': 'Argentina'}, 'away': {'id': 2, 'name': 'France'}},
        'league': {'id': 1, 'season': 2022, 'round': 'Final', 'type': 'Cup'},
        'goals': {'home': home, 'away': away},
        'score': {'penalty': {'home': None, 'away': None}},
    }


class ElevenMeterTest(unittest.TestCase):
    def setUp(self):
        for box in em.app_data.values():
            box.clear()
        em.notified_matches.clear()

    def poll(self, *live):
        with mock.patch.object(em, 'fetch_live_matches_from_api', return_value=list(live)):
            em.poll_matches()

    def test_one_notification_per_shootout(self):
        em.app_data['ongoing'].append(match('ET', 120))
        with mock.patch.object(em, 'trigger_push_notification') as push:
            self.poll(match('ET', 120))
            push.assert_not_called()
            self.poll(match('P', 120))
            self.poll(match('P', 120))
        push.assert_called_once_with('Argentina - France', 'P')

    def test_shootout_already_running_at_start_is_notified(self):
        answer = mock.Mock(json=lambda: {'response': [match('P', 120)]})
        with mock.patch.object(em.requests, 'get', return_value=answer), \
             mock.patch.object(em, 'trigger_push_notification') as push:
            em.fetch_cup_matches('2022-12-18')
            self.poll(match('P', 120))
        push.assert_called_once()

    def test_failed_request_keeps_the_matches(self):
        em.app_data['ongoing'].append(match('ET', 119))
        with mock.patch.object(em.requests, 'get', side_effect=OSError('offline')):
            em.poll_matches()
        self.assertEqual(len(em.app_data['ongoing']), 1)

    def test_first_leg_is_left_out(self):
        first, second = match('NS'), match('NS', match_id=2)
        second['fixture']['timestamp'] = 200
        answer = mock.Mock(json=lambda: {'response': [second, first]})
        with mock.patch.object(em.requests, 'get', return_value=answer):
            self.assertTrue(em.is_first_leg(first))
            self.assertFalse(em.is_first_leg(second))

    def test_polls_faster_when_a_shootout_is_close(self):
        for live, seconds in ((match('1H', 30), 60), (match('2H', 89, 1, 1), 20),
                              (match('2H', 89, 2, 1), 60), (match('P', 120), 15)):
            em.app_data['ongoing'][:] = [live]
            self.assertEqual(em.get_current_gear(), seconds)


if __name__ == '__main__':
    unittest.main()
