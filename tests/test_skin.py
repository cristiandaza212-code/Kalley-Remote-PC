import unittest
from skin import glass,dial

class SkinTests(unittest.TestCase):
    def test_glass(self):
        im=glass(200,80,12)
        self.assertEqual(im.size,(200,80))
        self.assertEqual(im.mode,"RGBA")
        self.assertLess(im.getpixel((0,0))[3],im.getpixel((100,40))[3])
    def test_dial(self):
        im=dial(250)
        self.assertEqual(im.size,(250,250))
        self.assertGreater(im.getpixel((125,125))[3],200)
