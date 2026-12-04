import unittest
from backend.security import senha_confere, senha_hash, novo_token, token_hash

class SecurityTest(unittest.TestCase):
    def test_senha(self):
        stored = senha_hash('uma senha longa')
        self.assertTrue(senha_confere('uma senha longa', stored))
        self.assertFalse(senha_confere('outra senha longa', stored))
        self.assertNotEqual(stored, senha_hash('uma senha longa'))
        self.assertFalse(senha_confere('uma senha longa', 'inválido'))

    def test_token(self):
        first, second = novo_token(), novo_token()
        self.assertNotEqual(first, second)
        self.assertNotEqual(first, token_hash(first))
        self.assertEqual(token_hash(first), token_hash(first))

if __name__ == '__main__':
    unittest.main()
