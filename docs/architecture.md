# Architecture

The project exposes Android APKs as Linux desktop applications. Runtime adapters own instance lifecycle, installation and execution. Hardware providers expose capabilities independently of the runtime; unsupported capabilities must fail closed. The first backend is Android Emulator with scrcpy virtual displays. Waydroid and Cuttlefish are candidates, not implemented backends.

Each application receives a dedicated persistent Android instance by default to support independent device state. Shared instances are a future optimization. The host manager must enforce resource policies separately from Android permissions. Never claim a permission is enforced unless verified. Hardware modes: disabled, native, emulated, remote. GPS is the first emulated provider. No physical devices or host folders are exposed by default in the intended production design; the initial laboratory does not yet enforce this policy.

Desktop integration will use XDG desktop entries, icons and explicit launch commands. Future privileged operations should use a narrowly scoped service rather than running the manager as root.

## P0 acceptance
- Install an APK into a dedicated AVD.
- Launch only its activity using scrcpy virtual display.
- Verify location through Android LocationManager using a test APK.
- Verify two simultaneous AVDs report distinct locations.
- Record startup time, memory and CPU; report unsupported capabilities.
