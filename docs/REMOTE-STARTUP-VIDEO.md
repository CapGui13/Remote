# Remote — installation, startup and video candidate

## Startup and setup
The existing MSI native CreateServiceW path uses SERVICE_AUTO_START. The legacy EXE service creation command also uses start= auto. These are implementation facts, not proof of a real successful boot. Do not silently force a disabled service on or change Windows protections. New French/English guides explain installation, administrator consent, password setup, service availability and quality choices. The read-only Windows diagnostic now distinguishes absent, manual/disabled, automatic but not running, and automatic/running; six synthetic classification tests and a clean-runner check are executed by functional CI. The diagnostic does not change Windows settings.

## Video
The existing adaptive QoS engine remains the basis. Three regression tests cover immediate application of viewer FPS caps, extreme two-sample latency averages, and saturating outstanding-probe duration. Fixes avoid integer overflow/wrap and apply a cap immediately rather than waiting for the next update. No change to codec, bitrate targets, authentication or network policy. No real speedup is claimed without benchmarks.

## Remaining acceptance checks
- Dedicated authorized Windows 10 and 11 test machines, MSI/EXE install and uninstall, automatic service startup and actual reboot/login-screen access, manual stop respected.
- Two devices with a working authorized private server; successful password-authenticated session, explicit denial, revocation, disconnect and reconnect.
- Record input responsiveness, actual FPS, bitrate, CPU and video quality on LAN and constrained links. Repeat each case before changing tuning thresholds. No real measurements yet.
- Oracle server is not provisioned, the public profile is not active and the build remains unsigned. No production deployment until the endpoint, authentication and relay paths are audited and tested.
