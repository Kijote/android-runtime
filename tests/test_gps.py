import unittest
from unittest.mock import patch
from android_runtime.gps import Position, Request, Observation, EmulatorGPS, compare, distance_m

class GPSTests(unittest.TestCase):
    def test_invalid(self):
        for lat, lon in [(91,0),(0,181),(float("nan"),0)]:
            with self.assertRaises(ValueError):
                Position(lat,lon)

    def test_distance(self):
        self.assertAlmostEqual(distance_m(Position(0,0),Position(0,1)),111195,delta=2)

    def test_comparison(self):
        p=Position(0,0)
        r=Request("emulator-5554",p,1)
        self.assertEqual(compare(r,Observation(r.serial,p,2,True))["state"],"match")
        self.assertEqual(compare(r,Observation(r.serial,Position(1,1),2,True))["state"],"mismatch")
        self.assertEqual(compare(r,Observation(r.serial,p,0,True))["state"],"stale")
        with self.assertRaises(ValueError):
            compare(r,Observation("emulator-5556",p,2,True))

    @patch("android_runtime.gps.subprocess.run")
    def test_adapter(self, run):
        EmulatorGPS().apply("emulator-5554",Position(-32.0,-68.0))
        run.assert_called_once_with(["adb","-s","emulator-5554","emu","geo","fix","-68.0","-32.0"],check=True,timeout=10)

if __name__ == "__main__":
    unittest.main()
