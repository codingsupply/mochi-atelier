# Mochi Atelier · Aero Control

A community-built Linux control center for the **Gigabyte AERO 15 XD**. Watch both fans spin with live RPM, tune a cooling curve, compare NVIDIA power limits and paint a per-key lighting scene in one GTK window.

[Download the Ubuntu alpha](https://github.com/codingsupply/mochi-atelier/releases/tag/v0.2.0-alpha.1) · [Hardware checklist](#hardware-checklist) · [Report a laptop model](https://github.com/codingsupply/mochi-atelier/issues/new?template=model.md)

![Cockpit with two animated fans, temperatures, custom and stock profiles, and a two-minute graph](docs/cockpit.png)

**Early hardware preview.** Developed on Ubuntu 26.04 with one AERO 15 XD. Other models open in read-only preview. Even on this model, the available controls depend on the driver and device permissions. This independent project is unaffiliated with Gigabyte.

## Try it on Ubuntu

Download the `.deb` and `SHA256SUMS` from the [same release](https://github.com/codingsupply/mochi-atelier/releases/tag/v0.2.0-alpha.1). In the download directory, run

```sh
sha256sum -c SHA256SUMS
sudo apt install ./mochi-atelier_0.2.0-alpha1_all.deb
systemctl --user daemon-reload
mochi-atelier
```

Search Ubuntu Applications for **Mochi Atelier**, **Aero Control** or **RGB**. Right-click the launcher for **Mochi Lights** or run `mochi-atelier --mochi`. Open **Device Check** before applying any setting. The package installs the app and two user services. It does not install a kernel driver, change device permissions, enable a service at boot or install privileged helpers.

### Run from source

Choose this route instead of the package for a per-user installation. Use a graphical session with Python 3.10 or later.

```sh
sudo apt install git python3-gi python3-gi-cairo python3-cairo gir1.2-gtk-3.0 libusb-1.0-0
git clone https://github.com/codingsupply/mochi-atelier.git
cd mochi-atelier
./install.sh
~/.local/bin/mochi-atelier
```

The installer replaces the previous per-user Aero Control launcher, command and user service. Stop any running custom profile and close the previous app before upgrading. Existing curves and light presets use the same local configuration folders. Never run the GUI with sudo.

## Find your way around

| Page | What to try |
| --- | --- |
| Cockpit | Select a **custom** curve or a **stock** firmware mode. Switch history between temperature, watts and load. Pause motion or open Mini monitor. |
| [Profiles](docs/profiles.png) | Choose a profile, drag a point or focus the graph and use the arrow keys. Apply saves the curve and starts control on AC power. |
| [Boost Lab](docs/boost.png) | Compare Off and levels 1–3 during the same scene. Look at enforced watts, clock and thermal throttling. Export CSV to your home folder. This is not an FPS benchmark. |
| [Controls](docs/controls.png) | Adjust the battery charge ceiling, inspect session peaks or restore normal fan mode. Manual fan changes end the custom profile. |
| [Mochi Lights](docs/lights.png) | Preview six animations, choose a firmware preset or paint keys. Use Undo, drag to color, right-click to erase and save named presets. |
| [Device Check](docs/device.png) | Check availability, retry detection and review a short local report before copying it. Nothing is uploaded automatically. |

Screenshots show the real GTK interface with illustrative telemetry. The numbers are examples, not measured performance gains.

### Cooling profiles

| Custom | Ubuntu power profile | Optional Intel ceiling | Intended use |
| --- | --- | ---: | --- |
| Silent | Power saver | 55% | Reading |
| Balanced | Balanced | 70% | Work and multitasking |
| Gaming | Performance | 76% | GPU-heavy games |
| Extreme | Performance | 100% | CPU-heavy work |

The ceiling is the Intel P-state maximum performance percentage, not CPU utilization. A lower existing limit takes priority. **Stock Gaming** selects firmware cooling and Ubuntu Performance. **Custom Gaming** runs a temperature-based curve and can request the CPU ceiling.

The controller samples every two seconds and uses the higher of GPU temperature and CPU temperature minus 10 °C. It requests its highest fan level at 80 °C control temperature. Fan speed falls gradually as the laptop cools. Fixed low fan speeds can leave the laptop undercooled. Keep firmware control if unsure.

**Closing the window leaves an active custom profile running.** Use **Controls → Stop profile** or `systemctl --user stop aero-skyrim-cooling.service` to request restoration. The controller also stops on battery or sensor failure. Gaming follows Skyrim’s lifetime if Skyrim was detected at activation. The optional CPU helper runs for up to six hours. Check the actual readings after changes.

## Mochi Lights

![Mochi Lights showing the full QWERTZ keyboard and number pad in Raindrops](docs/lights.png)

### Keep your lighting after closing the app

Pick a preset, animation or painted layout and click **Set as default** at the top. Mochi applies it immediately and remembers the colors, brightness and speed for future desktop logins. The green badge shows your saved default. **＋ Save** still creates a named preset in your library without changing the login default.

- **Start live** temporarily takes over the keyboard. **Stop live** or closing the window restores your default. Experimenting in preview leaves the keyboard alone.
- **Lights off** keeps the saved default for your next login. **Remove default** disables login restoration and returns to your last firmware preset.
- Animated defaults run in a small user service while the desktop session is active. Firmware presets, painted layouts and the white Skyrim base are applied once. Skyrim reactions always require a separate **Enable in game** approval.
- Restoration starts at graphical login on Ubuntu with systemd. It does not write a permanent firmware profile or run on the boot screen. Disable any other RGB login scripts to avoid conflicts.

The snapshot is stored in `~/.config/gigabyte-rgb/default.json`. To troubleshoot, run `systemctl --user status mochi-lights.service`. After upgrading, close any old app window and run `systemctl --user daemon-reload` before reopening Mochi.

### Live effects

Try **Raindrops**, **Runner**, **Aquarium**, **Typing Fire**, **Genesis** or **Skyrim**. The preview uses the reference laptop’s German QWERTZ layout, including the number pad. Static color previews approximate firmware programs. The Skyrim white point compensates for the LEDs on the reference unit.

1. Choose an animation and adjust brightness and speed. Preview works without USB access.
2. **Start live** sends the effect to the keyboard. For Skyrim outside the window, click **Enable in game** and approve the Ubuntu prompt. This also starts live output.
3. Try E for a golden flash, WASD for directional waves, Space to jump and the physical Y next to X for a shout. The optional helper also supports buttons on a Razer DeathAdder Essential.
4. Choose **Stop sharing** to end global input access or **Stop live** to end both. Leaving the Lights page keeps live effects running. The Cockpit also offers a stop button.

**Privacy:** While authorized, the game helper sees a fixed set of key and mouse button states system-wide, including in other apps. It opens the input devices, drops privileges and sends a bit mask to Mochi. It does not save keystrokes or check which window is active. Stop sharing before typing sensitive information. Typing Fire uses aggregate USB activity and can react to other transfers.

## Hardware checklist

| Feature | Reference setup on Ubuntu 26.04 | Other models |
| --- | --- | --- |
| Monitoring | Intel coretemp, NVIDIA `nvidia-smi`, aorus_laptop hwmon | Best effort |
| Fans and boost | Writable `fan_mode`, `fan_custom_speed` and `gpu_boost` in `/sys/devices/platform/aorus_laptop` | Disabled |
| Power and charge | `powerprofilesctl`, BAT1, ADP1 and writable `charge_mode` and `charge_limit` | Disabled |
| RGB | USB `1044:7a3b`, RGB interface 3, libusb read/write access | Preview only |
| CPU and game integration | Optional root-owned helpers and a desktop polkit agent | Disabled |

If a control is unavailable, check your distribution's driver and permissions first. Detected USB hardware may still be busy or inaccessible. Close other lighting apps and retry. The RGB backend never claims keyboard interface 0. Do not detach the keyboard driver or grant blanket access to input devices. Similar laptop names do not guarantee compatible firmware.

### Optional helpers

On the reference model, use a checkout matching the installed version. For the alpha package, download and extract the source archive from its release, open that folder, review `install-helpers.sh` and the files under `helpers/`, then run

```sh
sudo apt install build-essential pkexec
./install-helpers.sh
```

Reopen the app. Installation puts two root-owned executables in `/usr/local/libexec/mochi-atelier`. Each session still requires desktop authorization. Without the helpers, sensor monitoring, editing and lighting previews remain available. Custom fan profiles can run without CPU control when the required driver, sensors and power profiles are available.

## Remove

Choose **Remove default** if enabled, stop the custom profile and close the app first. If you already closed the window, you can disable login lighting with `systemctl --user disable --now mochi-lights.service`. For the Debian package use `sudo apt remove mochi-atelier`. For the source install only, remove its per-user files with

```sh
rm -f ~/.local/bin/mochi-atelier ~/.local/bin/aero-steuerung
rm -f ~/.config/systemd/user/mochi-lights.service
rm -f ~/.local/share/applications/aero-steuerung.desktop ~/.config/systemd/user/aero-skyrim-cooling.service
rm -f ~/.local/share/icons/hicolor/256x256/apps/mochi-atelier.png
rm -r ~/.local/share/mochi-atelier
systemctl --user daemon-reload
```

To remove the optional helpers separately, use `sudo rm -f /usr/local/libexec/mochi-atelier/{cpu-limit,game-input}` in Bash. Your presets under `~/.config/gigabyte-rgb` and curves under `~/.config/aero-steuerung` stay on disk.

## Development

Run `python3 tests/core.py` for the controller, storage, RGB packet and helper simulations. Use `python3 tests/test_lighting.py` to check the login player and saved scenes with a simulated keyboard. In a GTK session, run `python3 tests/ui.py` to exercise all pages with synthetic data. Add `--screenshots` to regenerate the gallery. Build the package and checksum with `./packaging/build-deb.sh`. Hardware reports are welcome through the compatibility issue template. Please omit serial numbers and personal paths.

## Credits and license

[MIT](LICENSE) for the application and original artwork. The RGB protocol and key ID references are [fusion-kbd-controller-rs](https://github.com/daniel5151/fusion-kbd-controller-rs) and [aero-keyboard](https://github.com/Benutzername/aero-keyboard). The kernel module, GTK theme, fonts, NVIDIA tools and other system dependencies are supplied separately and retain their own licenses.
