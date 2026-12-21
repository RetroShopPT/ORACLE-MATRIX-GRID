import unittest
from unittest.mock import patch
import morpheus_div_web as web


class PolicyTests(unittest.TestCase):
    def test_inputs(self):
        user = dict(role='user', content='q')
        cases = [None, [None], [dict(role='user')], [dict(role='user', content=[])],
                 [dict(role='system', content=[]), user],
                 [dict(role='system', content=None), user],
                 [dict(role='system', content='\ud800'), user],
                 [dict(role='user', content=' ')], [user], [user, user]]
        for i, messages in enumerate(cases):
            with self.subTest(case=i):
                self.assertIs(web.approved_messages(messages), i == 8)

    def test_invalid_policy(self):
        with patch.object(web, 'POLICY') as policy:
            policy.read_text.side_effect = UnicodeError()
            self.assertFalse(web.approved_messages([
                dict(role='system', content='PT'), dict(role='user', content='q')]))


if __name__ == '__main__':
    unittest.main()
