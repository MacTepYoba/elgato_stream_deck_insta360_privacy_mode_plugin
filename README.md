# Insta360 Privacy Mode Plugin for Stream Deck

![Version](https://img.shields.io/badge/version-1.1.3-blue)
![License](https://img.shields.io/badge/license-MIT-green)
![Platform](https://img.shields.io/badge/platform-Windows%2010%20%2F%2011-blue)
![Stream Deck](https://img.shields.io/badge/Stream%20Deck-7.1%2B-black)
![Python](https://img.shields.io/badge/Python-3.10%2B-yellow)
![Node.js](https://img.shields.io/badge/Node.js-24%2B-green)

An unofficial Stream Deck plugin for controlling the hardware Privacy Mode of Insta360 webcams directly from your Elgato Stream Deck.

The plugin communicates with the camera through USB Video Class (UVC) Extension Units using the Windows DirectShow API, without requiring the Insta360 Link Controller application.

## Features

- One-touch hardware Privacy Mode toggle.
- Direct USB communication with the camera.
- Real-time hardware state synchronization.
- Automatic button state updates.
- Color-coded button icons.
- Optional microphone muting in Privacy Mode.
- Camera selection by PID or Instance ID.
- Automatic detection of supported cameras.
- Native Stream Deck settings storage.
- Manual CLI executable path configuration.
- Standalone command-line interface.
- Portable CLI configuration.
- Official Stream Deck plugin package installation.
- No dependency on the Insta360 Link Controller application.
- No background web server.
- No administrator privileges normally required.

## Camera Compatibility

| Camera | USB PID | Compatibility |
|--------|---------|---------------|
| Insta360 Link | 4C01 | Not tested |
| Insta360 Link 2 | 4C04 | Fully supported |
| Insta360 Link 2C | 4C03 | Not tested |
| Insta360 Link 2 Pro | 4C02 / 4C06 | Not tested |
| Insta360 Link 2C Pro | 4C05 | Not tested |

All listed camera models can be detected by the CLI.

Hardware Privacy Mode control is currently enabled only for the verified Insta360 Link 2 model.

Support for additional camera models may be added after hardware compatibility testing.

## Button States

| Privacy Mode OFF | Privacy Mode ON |
|:---:|:---:|
| ![Camera ON](com.insta360.webcam.privacy.mode.sdPlugin/imgs/camera-on@2x.png) | ![Camera OFF](com.insta360.webcam.privacy.mode.sdPlugin/imgs/camera-off@2x.png) |
| Green | Red |
| Camera active | Camera in Privacy Mode |

The button state reflects the actual hardware state of the camera rather than the last button press.

The plugin automatically checks the camera state every 3 seconds and updates the button when Privacy Mode is changed externally.

## System Requirements

### Runtime

- Windows 10 or Windows 11.
- Elgato Stream Deck software 7.1 or later.
- Elgato Stream Deck device with keypad support.
- Compatible Insta360 webcam.
- Insta360CLI.exe.

### Build and Installation

- Python 3.10 or later.
- Node.js 24 or later.
- npm.
- Windows PowerShell.
- Internet connection for downloading build dependencies.

The installer automatically installs PyInstaller, Elgato CLI and SDPI Components when required.

## Installation

### 1. Download the project

Download the source code from GitHub and extract the archive to any directory.

### 2. Build and install the plugin

Run:

```bat
install_plugin.bat
```

The installation script automatically:

1. Checks system requirements.
2. Installs the required build dependencies.
3. Downloads SDPI Components.
4. Validates the Stream Deck plugin manifest.
5. Compiles the CLI executables.
6. Creates the official `.streamDeckPlugin` package.
7. Removes previous developer-mode plugin links, if present.
8. Installs the plugin into Stream Deck.
9. Verifies the installed plugin files.

Confirm the installation when prompted by Stream Deck.

### 3. Configure the plugin

1. Open the Stream Deck application.
2. Find the **Insta360 Privacy Mode** category.
3. Drag the **Privacy Mode** action onto a button.
4. Click **Browse** in the action settings.
5. Select `Insta360CLI.exe`.
6. Click **Save**.
7. Enable **Disable microphone** if required.

You can also manually enter the absolute path to the CLI executable or its containing directory.

For example:

```text
C:\Tools\Insta360PrivacyMode\Insta360CLI.exe
```

Or:

```text
C:\Tools\Insta360PrivacyMode\
```

The CLI executable and its configuration file should be stored in a permanent directory.

The installed Stream Deck plugin does not depend on the original source directory and does not use symbolic links or junctions.

## Plugin Settings

| Setting | Description |
|---------|-------------|
| CLI path | Absolute path to Insta360CLI.exe or its containing directory |
| Browse | Opens the file selection dialog |
| Camera | Optional camera PID or Instance ID |
| Save | Saves the action configuration |
| Disable microphone | Mutes the camera microphone while Privacy Mode is enabled |

Leave the **Camera** field empty to automatically select a supported camera.

If multiple supported cameras are connected, specify the exact Instance ID.

## Microphone Privacy

The **Disable microphone** option controls the camera's hardware microphone privacy setting.

When enabled:

- The camera enters Privacy Mode.
- The camera microphone is muted while Privacy Mode is active.

When disabled:

- The camera enters Privacy Mode.
- The camera microphone remains available.

This option does not control the Windows system microphone volume or mute other audio input devices.

## Command-Line Interface

The project includes a standalone command-line interface that can be used independently of Stream Deck.

### Toggle Privacy Mode

```bat
Insta360CLI.exe --toggle
```

### Enable Privacy Mode

```bat
Insta360CLI.exe --on
```

### Disable Privacy Mode

```bat
Insta360CLI.exe --off
```

### Get the current camera state

```bat
Insta360CLI.exe --status
```

### List detected cameras

```bat
Insta360CLI.exe --list
```

### Enable microphone muting in Privacy Mode

```bat
Insta360CLI.exe --mic-on
```

### Disable microphone muting in Privacy Mode

```bat
Insta360CLI.exe --mic-off
```

### Read saved microphone preferences

```bat
Insta360CLI.exe --preferences
```

### Save microphone muting preference

Enable:

```bat
Insta360CLI.exe --mic-config-on
```

Disable:

```bat
Insta360CLI.exe --mic-config-off
```

### Select a specific camera

```bat
Insta360CLI.exe --toggle --camera 4C04
```

### Display CLI version

```bat
Insta360CLI.exe --version
```

### Display available commands

```bat
Insta360CLI.exe --help
```

The CLI returns structured JSON responses, making it suitable for integration with scripts, automation tools and third-party applications.

## CLI Configuration

The CLI stores its configuration in `config.ini`, located next to the executable.

Default configuration:

```ini
[Settings]
RefreshSeconds = 3
DisableMic = false
Camera =
```

| Parameter | Description |
|-----------|-------------|
| RefreshSeconds | Reserved refresh interval setting |
| DisableMic | Microphone muting preference in Privacy Mode |
| Camera | Optional default camera selector |

Detected camera information is automatically stored in additional configuration sections.

The Stream Deck plugin uses its own 3-second polling interval.

## Standalone Executables

The build process creates two executable files.

| Executable | Description |
|------------|-------------|
| Insta360CLI.exe | Console application with command-line arguments and JSON output |
| Insta360Toggle.exe | Windowless application for quick Privacy Mode switching |

`Insta360Toggle.exe` can be used with:

- Windows shortcuts.
- Keyboard hotkeys.
- Task Scheduler.
- External controllers.
- Third-party automation software.

For Stream Deck integration, always use `Insta360CLI.exe`.

## Build from Source

To build only the CLI applications, run:

```bat
cli\build_exe.bat
```

To build and install the complete Stream Deck plugin, run:

```bat
install_plugin.bat
```

The compiled files will be available in the `dist` directory.

```text
dist/
├── Insta360CLI.exe
├── Insta360Toggle.exe
├── config.ini
└── com.insta360.webcam.privacy.mode.streamDeckPlugin
```

The `.streamDeckPlugin` package is generated when running the complete installation script.

## Project Structure

```text
Insta360-Privacy-Mode-Plugin/
├── com.insta360.webcam.privacy.mode.sdPlugin/
│   ├── bin/
│   │   ├── browse.ps1
│   │   ├── core.js
│   │   └── plugin.js
│   ├── imgs/
│   ├── ui/
│   │   ├── settings.html
│   │   └── settings.js
│   └── manifest.json
├── cli/
│   ├── app.ico
│   ├── build_exe.bat
│   ├── config.ini
│   ├── config_store.py
│   ├── insta360_cli.py
│   ├── install_package.ps1
│   └── uvc.py
├── install_plugin.bat
├── LICENSE
└── README.md
```

## Architecture

```mermaid
flowchart TD
    A[Elgato Stream Deck] <--> B[Stream Deck Plugin]
    B <--> C[Insta360CLI.exe]
    C <--> D[Windows DirectShow API]
    D <--> E[UVC Extension Units]
    E <--> F[Insta360 Webcam]
    C <--> G[config.ini]
    H[Property Inspector] <--> B
    H <--> A
```

The plugin reads and controls the camera's hardware Privacy Mode through UVC Extension Units.

It does not disable the USB device, modify Windows device drivers or use a software-generated black video frame.

Hardware state confirmation is used to keep the Stream Deck button synchronized with the camera.

## Troubleshooting

### The plugin does not detect the camera

Check whether the webcam is connected and recognized by Windows.

Run:

```bat
Insta360CLI.exe --list
```

Check the camera compatibility table to determine whether your camera model has been tested.

### The button does not switch Privacy Mode

Verify the configured CLI path and run:

```bat
Insta360CLI.exe --status
```

If multiple supported cameras are connected, specify the exact Instance ID in the plugin settings.

### The microphone checkbox does not work

Make sure you are using the CLI executable built from the current version of the project.

Older CLI versions may not support microphone preference commands.

### The plugin does not install

Check the following:

- Stream Deck software version.
- Python installation.
- Node.js installation.
- Internet connection.
- Installation log.

The installation log is located at:

```text
cli/install_log.txt
```

### Log Files

The CLI generates diagnostic files in its working directory:

```text
privacy_cli.log
cli_result.json
```

The Stream Deck plugin log is located at:

```text
%APPDATA%\Elgato\StreamDeck\Plugins\
com.insta360.webcam.privacy.mode.sdPlugin\plugin.log
```

## Technologies

- Python
- JavaScript
- Node.js
- HTML
- CSS
- PowerShell
- Windows Batch
- Windows DirectShow API
- USB Video Class (UVC)
- Kernel Streaming API (IKsControl)
- Elgato Stream Deck SDK
- SDPI Components
- PyInstaller

## Version

| Component | Version |
|-----------|---------|
| Stream Deck Plugin | 1.1.3 |
| Command-Line Interface | 1.0.5 |
| Stream Deck SDK | 2 |
| Node.js Runtime | 24 |
| SDPI Components | 4 |

## Author

**Evgeny Khramtsov**

## License

This project is licensed under the [MIT License](LICENSE).

Copyright (c) 2026 Evgeny Khramtsov.

Permission is granted to use, copy, modify, merge, publish, distribute, sublicense and sell copies of this software, subject to the terms of the MIT License.

The copyright notice and permission notice must be included in all copies or substantial portions of the software.

The software is provided "AS IS", without warranty of any kind, express or implied.

Third-party libraries, dependencies and resources remain subject to their respective licenses.

See the [LICENSE](LICENSE) file for the full license text.

## Disclaimer

This is an independent, unofficial open-source project and is not affiliated with, endorsed by, or sponsored by Insta360 or Elgato.

Insta360, Elgato and Stream Deck are trademarks of their respective owners.

The project uses device-specific UVC controls. Compatibility may be affected by future camera firmware or Stream Deck software updates.

---

Copyright (c) 2026 Evgeny Khramtsov.

Released under the MIT License.
