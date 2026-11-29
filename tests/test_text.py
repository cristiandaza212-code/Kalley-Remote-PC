import unittest
from unittest.mock import Mock
from app import Remote

class TextTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.remote=Remote.__new__(Remote)
        self.remote.ready=True
        self.remote.tv=Mock()
        self.remote.notify=Mock()
    async def test_mixed_text_single_ime_message(self):
        await self.remote.type_text("Hola123 ñ Á @")
        self.remote.tv.send_text.assert_called_once_with("Hola123 ñ Á @")
        self.remote.tv.send_key_command.assert_not_called()
    async def test_digits_on_direct_keyboard(self):
        await self.remote.type_character("7")
        self.remote.tv.send_key_command.assert_called_once_with("KEYCODE_7")
    async def test_letter_on_direct_keyboard(self):
        await self.remote.type_character("ñ")
        self.remote.tv.send_text.assert_called_once_with("ñ")
    async def test_disconnected(self):
        self.remote.ready=False
        await self.remote.type_text("Hola123")
        self.remote.tv.send_text.assert_not_called()
