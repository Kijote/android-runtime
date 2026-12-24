# P0 laboratory

Prerequisites: Linux with KVM, Android SDK emulator and adb, a bootable AVD, scrcpy supporting --new-display and --start-app, and a test APK.

Start an AVD with `emulator -avd NAME -no-window -no-boot-anim`. Identify its serial with `adb devices`. Wait until Android reports sys.boot_completed=1.

Run `python3 laboratory/p0.py --serial emulator-5554 --apk test.apk --package com.example.test --latitude -32.89 --longitude -68.84`.

The script installs the APK, injects a location and opens its activity. It does not verify that the application received the location; use an instrumented test APK to verify that separately. This is a laboratory, not a sandbox. Use trusted test APKs only. Network and hardware restrictions are not yet implemented.
