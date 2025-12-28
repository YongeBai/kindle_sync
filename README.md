# Kindle to Simplenote Sync

Automatically sync your Kindle highlights and notes to Simplenote whenever you plug in your Kindle device. Each book's clippings are organized into a single Simplenote note with the book title, author, and all highlights/notes with their page numbers, locations, and dates.

## Features

- 📚 **Automatic parsing** of Kindle clippings from `My Clippings.txt`
- 🔄 **Smart syncing** - Updates existing notes or creates new ones
- 📝 **Rich formatting** - Includes page numbers, locations, and dates for each clipping
- 🏷️ **Tagged notes** - All synced notes are tagged with `kindle-highlights` for easy organization
- 🔌 **Auto-sync** - Optional automatic sync when Kindle is plugged in (via udev/systemd)
- 📊 **Logging** - Detailed logs saved to `kindle_sync.log`

## Prerequisites

- Python 3.6 or higher
- [uv](https://github.com/astral-sh/uv) (will be installed automatically if not present)
- A Simplenote account (free at [simplenote.com](https://simplenote.com))
- A Kindle device with highlights/notes
- Linux system (tested on Ubuntu/Debian-based distributions)

## Installation

### Quick Install

1. **Clone or download this repository:**
   ```bash
   cd ~/kindle_sync
   ```

2. **Run the installer:**
   ```bash
   ./install.sh
   ```

   The installer will:
   - Install `uv` if not already present
   - Create a Python virtual environment using `uv`
   - Install required dependencies
   - Create a `.env` file from the template

3. **Configure Simplenote credentials:**
   ```bash
   nano .env
   ```
   
   Edit the file and add your Simplenote email and password:
   ```env
   SIMPLENOTE_USER=your-email@example.com
   SIMPLENOTE_PASSWORD=your-password
   ```

### Manual Installation

If you prefer to install manually:

1. **Install uv** (if not already installed):
   ```bash
   curl -LsSf https://astral.sh/uv/install.sh | sh
   export PATH="$HOME/.cargo/bin:$PATH"
   ```

2. **Create virtual environment and install dependencies:**
   ```bash
   uv venv .venv
   source .venv/bin/activate
   uv pip install -r requirements.txt
   ```
   
   Or use `uv run` directly (no activation needed):
   ```bash
   uv venv .venv
   uv pip install -r requirements.txt
   ```

3. **Create `.env` file:**
   ```bash
   cp env.example .env
   nano .env  # Add your Simplenote credentials
   ```

4. **Make script executable:**
   ```bash
   chmod +x kindle_sync.py
   ```

## Usage

### Manual Sync

1. **Plug in your Kindle** to your computer (it should mount automatically)

2. **Run the sync script:**
   ```bash
   uv run kindle_sync.py
   ```
   
   Or if you prefer to use the virtual environment directly:
   ```bash
   .venv/bin/python kindle_sync.py
   ```
   
   Or activate the environment first:
   ```bash
   source .venv/bin/activate
   python kindle_sync.py
   ```

3. **Check Simplenote** - Your notes should appear with the tag `kindle-highlights`

### Automatic Sync on Plug-in

To automatically sync whenever you plug in your Kindle:

1. **Copy the udev rule:**
   ```bash
   sudo cp 99-kindle.rules /etc/udev/rules.d/
   ```

2. **Copy the systemd service:**
   ```bash
   sudo cp kindle-sync.service /etc/systemd/system/
   ```

3. **Update the service file** to match your username and installation path:
   ```bash
   sudo nano /etc/systemd/system/kindle-sync.service
   ```
   
   Replace `%i` with your actual username in two places:
   - `Environment="USER=%i"` → `Environment="USER=yourusername"`
   - `/home/%i/kindle_sync/` → `/home/yourusername/kindle_sync/`
   
   Or use it as a template service by enabling it as:
   ```bash
   sudo systemctl enable kindle-sync@$(whoami).service
   ```

5. **Reload udev rules and systemd:**
   ```bash
   sudo udevadm control --reload-rules
   sudo systemctl daemon-reload
   ```

6. **Enable the service:**
   ```bash
   sudo systemctl enable kindle-sync.service
   ```

Now, whenever you plug in your Kindle, it will automatically sync your highlights and notes to Simplenote!

## How It Works

1. **Detection**: The script searches common mount points for your Kindle device:
   - `/media/$USER/Kindle` (or `/media/$KINDLE_USER/Kindle` if set)
   - `/run/media/$USER/Kindle` (or `/run/media/$KINDLE_USER/Kindle` if set)
   - `/mnt/kindle`
   
   The username is automatically detected from the `USER` environment variable, or you can set `KINDLE_USER` in your `.env` file to override it.

2. **Parsing**: It reads `My Clippings.txt` from your Kindle and extracts:
   - Book title and author
   - Highlight/Note type
   - Page number
   - Location range
   - Date added
   - Content

3. **Organization**: Clippings are grouped by book and sorted by page/location

4. **Syncing**: Each book becomes a Simplenote note with:
   - Book title as the note title
   - Author information
   - All highlights and notes formatted with metadata
   - Tagged with `kindle-highlights`

5. **Updates**: If a note for a book already exists, it's updated; otherwise, a new note is created

## Note Format

Each book's note in Simplenote looks like this:

```markdown
# Book Title
*by Author Name*

---
*Synced from Kindle on December 28, 2025 at 03:45 PM*
*Total clippings: 9*

---

### 1. Highlight
**Highlight** | Page 149 | Location 2282-2287 | Added: Saturday, December 27, 2025 12:10:37 PM

Your highlight text here...

---

### 2. Note
**Note** | Page 150 | Location 2287 | Added: Saturday, December 27, 2025 12:11:02 PM

Your note text here...

---
```

## Troubleshooting

### Kindle Not Found

If you see "Kindle not found", check:

1. **Is your Kindle mounted?**
   ```bash
   ls /media/$USER/Kindle/documents/
   ```

2. **Check mount point**: The script searches common locations. If your Kindle mounts elsewhere, edit `kindle_sync.py` and add your mount path to `KINDLE_MOUNT_PATHS`.

3. **Check permissions**: Make sure you have read access to the Kindle device.

### Simplenote Authentication Failed

- Verify your credentials in `.env`
- Check that your Simplenote account is active
- Ensure you're using the correct email/password (not 2FA token)

### No Clippings Found

- Make sure you have highlights or notes on your Kindle
- Verify `My Clippings.txt` exists: `ls /media/$USER/Kindle/documents/My\ Clippings.txt`
- Check the file isn't empty

### Automatic Sync Not Working

1. **Check udev rule:**
   ```bash
   sudo udevadm test /sys/class/usb_device/...
   ```

2. **Check systemd service status:**
   ```bash
   sudo systemctl status kindle-sync.service
   ```

3. **Check logs:**
   ```bash
   journalctl -u kindle-sync.service -f
   ```

4. **Verify Kindle vendor ID**: Your Kindle might have a different USB vendor ID. Check with:
   ```bash
   lsusb
   ```
   
   Then update `99-kindle.rules` with the correct vendor ID.

### Logs

Check the log file for detailed information:
```bash
cat kindle_sync.log
```

## Customization

### Change Mount Paths

Edit `kindle_sync.py` and modify the `KINDLE_MOUNT_PATHS` list:

```python
KINDLE_MOUNT_PATHS = [
    f'/media/{KINDLE_USER}/Kindle',
    '/your/custom/path',
]
```

Or set `KINDLE_USER` in your `.env` file to override the default username detection.

### Change Simplenote Tag

Edit `kindle_sync.py` and change the `KINDLE_TAG` variable:

```python
KINDLE_TAG = 'my-custom-tag'
```

### Adjust Sync Delay

The script includes a small delay between notes to avoid rate limiting. Adjust in `kindle_sync.py`:

```python
time.sleep(0.5)  # Change to your preferred delay
```

## Requirements

- `simplenote>=2.1.0` - Simplenote API client
- `python-dotenv>=1.0.0` - Environment variable management

**Note:** This project uses [uv](https://github.com/astral-sh/uv) for fast Python package management. If you prefer traditional `pip`/`venv`, you can still use the manual installation steps, but `uv` provides significantly faster dependency resolution and installation.

## License

This project is provided as-is for personal use.

## Contributing

Feel free to submit issues or pull requests if you find bugs or have suggestions for improvements!

## Acknowledgments

- Uses the [simplenote-python](https://github.com/mrtazz/simplenote.py) library for Simplenote integration

