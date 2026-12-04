# -*- coding: utf-8 -*-
from Plugins.Plugin import PluginDescriptor
from Screens.Screen import Screen
from Components.MenuList import MenuList
from Components.ActionMap import ActionMap
from Screens.ChoiceBox import ChoiceBox
from Screens.MessageBox import MessageBox
from Screens.VirtualKeyBoard import VirtualKeyBoard
from Components.Label import Label
from Components.Pixmap import Pixmap
from Components.config import config, ConfigSubsection, ConfigSelection, ConfigText, getConfigListEntry
from Components.ConfigList import ConfigListScreen
from Components.Sources.StaticText import StaticText
import urllib.parse
import threading
import glob
import os
import json
import urllib.request
import ssl

import datetime  # DODAJ OVO
import subprocess  # DODAJ OVO (ako već nema)
from .extractor import ShortsExtractor
from .shortsplayer import CiefpShortsPlayer
from .ytdownloader import YouTubeDownloaderScreen

PLUGIN_NAME = "CiefpYouTube"
PLUGIN_VERSION = "2.4"
USER_CHANNELS_FILE = "/usr/lib/enigma2/python/Plugins/Extensions/CiefpYouTube/user_channels.json"
LIVE_CHANNELS_FILE = "/usr/lib/enigma2/python/Plugins/Extensions/CiefpYouTube/live_channels.json"
PLAYLISTS_DIR = "/usr/lib/enigma2/python/Plugins/Extensions/CiefpYouTube/playlists/"
SETTINGS_FILE = "/usr/lib/enigma2/python/Plugins/Extensions/CiefpYouTube/settings.json"

def load_settings():
    default_settings = {
        'quality': '1080',
        'max_results': '50',
        'mini_skin_opacity': '50',
        'player_type': '4097',
        'webcam_timeout': '20',
        'playback_mode': 'ask',
        'cache_path': '/hdd/movie/YouTube_Cache/',
        'auto_delete_cache': 'yes',
    }

    if os.path.exists(SETTINGS_FILE):
        try:
            with open(SETTINGS_FILE, 'r') as f:
                data = json.load(f)
                default_settings.update(data)
        except:
            pass
    return default_settings

def save_settings(settings):
    try:
        with open(SETTINGS_FILE, 'w') as f:
            json.dump(settings, f, indent=2)
        return True
    except:
        return False

def get_player_type():
    """Vraća tip playera iz settings (4097, 5001 ili 5002)"""
    settings = load_settings()
    return settings.get('player_type', '4097')

class SettingsScreen(Screen, ConfigListScreen):
    skin = """
        <screen position="center,center" size="1920,1080"  backgroundColor="#660033">
            <widget name="separator0" position="0,5" size="1920,3" backgroundColor="#d5fa02" zPosition="1" />  
            <widget name="plugin_title" position="0,10" size="1920,60" font="Bold;34" halign="center" backgroundColor="#012e01" foregroundColor="#FFFFFF" text="..:: CiefpYouTube Settings ::.." />
            <widget name="separator1" position="0,75" size="1920,3" backgroundColor="#d5fa02" zPosition="1" /> 
            <widget name="config" position="200,90" size="1400,820"  font="Regular;26" itemHeight="45" scrollbarMode="showOnDemand" />

            <!-- Bottom buttons bar -->
            <eLabel position="200,900" size="1400,70" backgroundColor="#2a2a2a" zPosition="1" />

            <!-- Red button (Exit) -->
            <eLabel position="240,915" size="30,30" backgroundColor="#ff0000" zPosition="2" />
            <eLabel text="Exit" position="280,910" size="100,40" font="Regular;24" foregroundColor="#ffffff" backgroundColor="#00000000" transparent="1" zPosition="2" />

            <!-- Green button (Save) -->
            <eLabel position="420,915" size="30,30" backgroundColor="#00ff00" zPosition="2" />
            <eLabel text="Save" position="460,910" size="100,40" font="Regular;24" foregroundColor="#ffffff" backgroundColor="#00000000" transparent="1" zPosition="2" />

            <!-- Yellow button (Delete All) -->
            <eLabel position="600,915" size="30,30" backgroundColor="#ffff00" zPosition="2" />
            <eLabel text="Delete All" position="640,910" size="120,40" font="Regular;24" foregroundColor="#ffffff" backgroundColor="#00000000" transparent="1" zPosition="2" />

            <!-- Blue button (Delete Select) -->
            <eLabel position="800,915" size="30,30" backgroundColor="#0000ff" zPosition="2" />
            <eLabel text="Delete Sel" position="840,910" size="120,40" font="Regular;24" foregroundColor="#ffffff" backgroundColor="#00000000" transparent="1" zPosition="2" />
            
            <!-- Info dugme (Update yt-dlp) -->
            <eLabel position="1000,915" size="30,30" backgroundColor="#00ffff" zPosition="2" />
            <eLabel text="Update yt-dlp" position="1040,910" size="200,40" font="Regular;24" foregroundColor="#ffffff" backgroundColor="#00000000" transparent="1" zPosition="2" />
        </screen>
    """
    def __init__(self, session, callback):
        Screen.__init__(self, session)
        self.session = session
        self.callback = callback

        self.settings = load_settings()

        self["separator0"] = Label()
        self["separator1"] = Label()
        self["separator2"] = Label()
        self["separator3"] = Label()
        self["plugin_title"] = Label("..:: CiefpYouTube Settings ::..")

        # ===== Quality choices =====
        self.quality_choices = [
            ("best", "Best Available (4K/8K)"),
            ("2160", "4K UHD (2160p)"),
            ("1080", "Full HD (1080p)"),
            ("720", "HD Ready (720p)")
        ]

        # ===== Results choices =====
        self.results_choices = [
            ("10", "10 videos"), ("20", "20 videos"), ("30", "30 videos"),
            ("40", "40 videos"), ("50", "50 videos"), ("100", "100 videos"),
            ("150", "150 videos"), ("200", "200 videos"), ("250", "250 videos"),
            ("300", "300 videos")
        ]

        # ===== Opacity choices =====
        self.mini_opacity_choices = [
            ("100", "100%"), ("90", "90%"), ("80", "80%"), ("70", "70%"),
            ("60", "60%"), ("50", "50% (Default)"), ("40", "40%"),
            ("30", "30%"), ("20", "20%"), ("10", "10%"), ("0", "0%")
        ]

        self.mini_opacity_entry = ConfigSelection(
            choices=self.mini_opacity_choices,
            default=self.settings.get('mini_skin_opacity', '50'))

        self.quality_entry = ConfigSelection(
            choices=self.quality_choices,
            default=self.settings.get('quality', '1080'))

        self.results_entry = ConfigSelection(
            choices=self.results_choices,
            default=self.settings.get('max_results', '30'))

        # ===== Player choices =====
        self.player_choices = [
            ("4097", "GStreamer Media Player (Recommended)"),
            ("5002", "DVB Player (Original)"),
            ("5001", "Exteplayer3 (if installed ServiceApp)"),
            ("movieplayer", "MoviePlayer (Single play only)"),
        ]

        self.player_entry = ConfigSelection(
            choices=self.player_choices,
            default=self.settings.get('player_type', '4097'))

        # ===== Webcam timeout choices =====
        self.webcam_timeout_choices = [
            ("15", "15 seconds"),
            ("20", "20 seconds"),
            ("25", "25 seconds"),
            ("30", "30 seconds"),
            ("45", "45 seconds"),
            ("60", "60 seconds"),
        ]

        self.webcam_timeout_entry = ConfigSelection(
            choices=self.webcam_timeout_choices,
            default=self.settings.get('webcam_timeout', '20')
        )

        # ===== Playback Mode =====
        self.playback_mode_choices = [
            ("ask", "Ask every time (show menu)"),
            ("stream_360", "Stream 360p (first time ~30s, then instant)"),
            ("play_1080", "Download & Play FHD 1080p (~20s)"),
            ("play_720", "Download & Play HD 720p (~10s)"),
            ("download_mp4", "Download MP4 to folder"),
            ("download_mp3", "Download MP3 to folder"),
        ]
        self.playback_mode_entry = ConfigSelection(
            choices=self.playback_mode_choices,
            default=self.settings.get('playback_mode', 'ask')
        )

        # ===== Cache Path =====
        self.cache_path_entry = ConfigSelection(
            choices=[
                ("/hdd/movie/YouTube_Cache/", "HDD - /hdd/movie/YouTube_Cache/"),
                ("/usb/movie/YouTube_Cache/", "USB - /usb/movie/YouTube_Cache/"),
                ("/media/hdd/YouTube_Cache/", "Media HDD - /media/hdd/YouTube_Cache/"),
            ],
            default=self.settings.get('cache_path', '/hdd/movie/YouTube_Cache/')
        )

        # ===== Auto-delete cache =====
        self.auto_delete_entry = ConfigSelection(
            choices=[
                ("yes", "Yes - delete after playback"),
                ("no", "No - keep files"),
                ("ask", "Ask every time"),
            ],
            default=self.settings.get('auto_delete_cache', 'yes')
        )

        # ===== Prikaz verzije yt-dlp =====
        current_ver = self.get_ytdlp_version()
        self.version_entry = ConfigSelection(
            choices=[(current_ver, current_ver)],
            default=current_ver
        )

        # ===== Lista stavki u Settings =====
        self.list = []
        self.list.append(getConfigListEntry("Video Quality:", self.quality_entry))
        self.list.append(getConfigListEntry("Max Results per Search:", self.results_entry))
        self.list.append(getConfigListEntry("Mini Skin Opacity:", self.mini_opacity_entry))
        self.list.append(getConfigListEntry("Media Player Type:", self.player_entry))
        self.list.append(getConfigListEntry("Webcam Auto-Switch Timeout:", self.webcam_timeout_entry))
        self.list.append(getConfigListEntry("Default Playback Mode:", self.playback_mode_entry))
        self.list.append(getConfigListEntry("Cache Path (FHD playback):", self.cache_path_entry))
        self.list.append(getConfigListEntry("Auto-delete cache:", self.auto_delete_entry))
        self.list.append(getConfigListEntry("yt-dlp version (Info=Update):", self.version_entry))
        self.update_ytdlp_entry = ConfigSelection(
            choices=[("no", "No"), ("yes", "Yes - update now")],
            default="no"
        )
        self.list.append(getConfigListEntry("Manual Update yt-dlp:", self.update_ytdlp_entry))

        ConfigListScreen.__init__(self, self.list, session=self.session)

        self["key_red"] = StaticText("Exit")
        self["key_green"] = StaticText("Save")
        self["key_yellow"] = StaticText("Delete All")
        self["key_blue"] = StaticText("Delete Select")

        self["actions"] = ActionMap(["SetupActions", "ColorActions"], {
            "red": self.cancel,
            "green": self.save,
            "yellow": self.delete_all_playlists,
            "blue": self.delete_select_playlist,
            "info": self.update_ytdlp,
            "cancel": self.cancel,
            "ok": self.save,
        }, -2)

    def get_ytdlp_version(self):
        """Vraća trenutnu verziju yt-dlp."""
        try:
            result = subprocess.run(['/usr/bin/yt-dlp', '--version'],
                                    capture_output=True, text=True, timeout=15)
            if result.returncode == 0:
                return result.stdout.strip()
        except:
            pass
        return "unknown"

    def update_ytdlp(self):
        """Preuzima najnoviju nightly verziju yt-dlp."""
        msg = "This will download the latest yt-dlp nightly build from GitHub.\n\nProceed?"
        self.session.openWithCallback(self.confirm_update_ytdlp, MessageBox, msg, MessageBox.TYPE_YESNO)

    def confirm_update_ytdlp(self, answer):
        if not answer:
            return

        old_version = self.get_ytdlp_version()
        self.session.open(MessageBox,
                          f"Current version: {old_version}\n\nDownloading latest nightly...\nPlease wait.",
                          MessageBox.TYPE_INFO, timeout=5)

        def worker():  # <-- unutar metode, ima pristup self
            try:
                # Backup
                if os.path.exists('/usr/bin/yt-dlp'):
                    subprocess.run(['/bin/cp', '/usr/bin/yt-dlp', '/usr/bin/yt-dlp.backup'])

                url = "https://github.com/yt-dlp/yt-dlp-nightly-builds/releases/latest/download/yt-dlp"
                ctx = ssl.create_default_context()
                ctx.check_hostname = False
                ctx.verify_mode = ssl.CERT_NONE

                req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
                with urllib.request.urlopen(req, context=ctx, timeout=60) as response:
                    data = response.read()

                if len(data) < 1000000:
                    from twisted.internet import reactor
                    reactor.callFromThread(self.update_ytdlp_result, False,
                                           f"Downloaded file too small: {len(data)} bytes")
                    return

                with open('/usr/bin/yt-dlp.new', 'wb') as f:
                    f.write(data)

                os.chmod('/usr/bin/yt-dlp.new', 0o755)
                os.rename('/usr/bin/yt-dlp.new', '/usr/bin/yt-dlp')

                ver = subprocess.run(['/usr/bin/yt-dlp', '--version'],
                                     capture_output=True, text=True, timeout=15)
                version = ver.stdout.strip() if ver.returncode == 0 else "unknown"

                from twisted.internet import reactor
                reactor.callFromThread(self.update_ytdlp_result, True,
                                       f"Updated successfully!\nOld: {old_version}\nNew: {version}")

            except Exception as e:
                from twisted.internet import reactor
                reactor.callFromThread(self.update_ytdlp_result, False, str(e)[:200])

        threading.Thread(target=worker, daemon=True).start()

    def update_ytdlp_result(self, success, message):
        """Callback nakon update-a."""
        if success:
            # Osveži verziju u listi (ako je moguće bez restarta)
            try:
                new_ver = self.get_ytdlp_version()
                self.version_entry.setValue(new_ver)
                self.version_entry.value = new_ver
                self["config"].invalidate(self.version_entry)
            except:
                pass

            self.session.open(MessageBox,
                              f"{message}\n\nRestart Settings to see updated version.",
                              MessageBox.TYPE_INFO)
        else:
            self.session.open(MessageBox, f"Update failed:\n{message}", MessageBox.TYPE_ERROR)

    def delete_all_playlists(self):
        """Briše sve plejliste iz PLAYLISTS_DIR"""
        if not os.path.exists(PLAYLISTS_DIR):
            self.session.open(MessageBox, "No playlists directory found!", MessageBox.TYPE_INFO)
            return

        # Count files
        playlist_files = glob.glob(os.path.join(PLAYLISTS_DIR, "*.json"))

        if not playlist_files:
            self.session.open(MessageBox, "No playlist files to delete!", MessageBox.TYPE_INFO)
            return

        msg = f"Are you sure you want to delete ALL {len(playlist_files)} playlist(s)?\n\nThis action cannot be undone!"
        self.session.openWithCallback(self.confirm_delete_all, MessageBox, msg, MessageBox.TYPE_YESNO)

    def confirm_delete_all(self, answer):
        if answer:
            deleted = 0
            for f in glob.glob(os.path.join(PLAYLISTS_DIR, "*.json")):
                try:
                    os.remove(f)
                    deleted += 1
                except:
                    pass
            self.session.open(MessageBox, f"Deleted {deleted} playlist(s)!", MessageBox.TYPE_INFO)

    def delete_select_playlist(self):
        """Briše selektovanu plejlistu"""
        if not os.path.exists(PLAYLISTS_DIR):
            self.session.open(MessageBox, "No playlists directory found!", MessageBox.TYPE_INFO)
            return

        playlist_files = glob.glob(os.path.join(PLAYLISTS_DIR, "*.json"))

        if not playlist_files:
            self.session.open(MessageBox, "No playlist files to delete!", MessageBox.TYPE_INFO)
            return

        # Kreiraj listu za ChoiceBox
        choices = []
        for f in playlist_files:
            try:
                with open(f, 'r') as file:
                    data = json.load(file)
                    name = data.get("playlist_name", os.path.basename(f))
                    choices.append((f"{name}", f))
            except:
                choices.append((os.path.basename(f), f))

        self.session.openWithCallback(self.confirm_delete_select, ChoiceBox, title="Select playlist to delete:",
                                      list=choices)

    def confirm_delete_select(self, choice):
        if choice:
            filepath = choice[1]
            try:
                # Pročitaj ime za poruku
                with open(filepath, 'r') as f:
                    data = json.load(f)
                    name = data.get("playlist_name", os.path.basename(filepath))

                msg = f"Delete playlist '{name}'?"
                self.session.openWithCallback(lambda x: self.do_delete(x, filepath, name), MessageBox, msg,
                                              MessageBox.TYPE_YESNO)
            except:
                pass

    def do_delete(self, answer, filepath, name):
        if answer:
            try:
                os.remove(filepath)
                self.session.open(MessageBox, f"Playlist '{name}' deleted!", MessageBox.TYPE_INFO)
            except Exception as e:
                self.session.open(MessageBox, f"Error deleting: {str(e)}", MessageBox.TYPE_ERROR)

    def save(self):
        # Ako je korisnik izabrao update yt-dlp - pokreni update
        if self.update_ytdlp_entry.value == "yes":
            self.update_ytdlp_entry.value = "no"  # resetuj da ne ostane zaglavljeno
            try:
                self["config"].invalidate(self.update_ytdlp_entry)
            except:
                pass
            self.update_ytdlp()
            return  # NE zatvaraj settings, update ima svoj callback

        print(f"[CiefpYouTube] Saving player_type: {self.player_entry.value}")
        self.settings['player_type'] = self.player_entry.value
        old_player = self.settings.get('player_type', '4097')
        new_player = self.player_entry.value

        self.settings['quality'] = self.quality_entry.value
        self.settings['max_results'] = self.results_entry.value
        self.settings['mini_skin_opacity'] = self.mini_opacity_entry.value
        self.settings['player_type'] = new_player
        self.settings['playback_mode'] = self.playback_mode_entry.value
        self.settings['webcam_timeout'] = self.webcam_timeout_entry.value
        self.settings['playback_mode'] = self.playback_mode_entry.value
        self.settings['cache_path'] = self.cache_path_entry.value
        self.settings['auto_delete_cache'] = self.auto_delete_entry.value
        save_settings(self.settings)

        # Ako je player_type promijenjen i nije movieplayer/4097/5002
        if old_player != new_player and new_player not in ['4097', '5002', 'movieplayer']:
            self.session.openWithCallback(self.restartCallback, MessageBox,
                                          "Player type changed!\n\nFor changes to take effect, Enigma2 needs to restart.\n\nRestart now?",
                                          MessageBox.TYPE_YESNO)
        else:
            if self.callback:
                self.callback(True)
            self.close()

    def restartCallback(self, answer):
        if answer:
            import os
            os.system("killall -9 enigma2")  # Restart Enigme
        else:
            if self.callback:
                self.callback(True)
            self.close()

    def cancel(self):
        if self.callback:
            self.callback(False)
        self.close()


class LogViewerScreen(Screen):
    """Screen za pregled log fajla sa skrolovanjem - FHD"""
    skin = """
        <screen position="center,center" size="1920,1080" title="Broken Links Log Viewer" backgroundColor="#660033" flags="wfNoBorder">
            <!-- Pozadina -->
            <eLabel position="0,0" size="1920,1080" backgroundColor="#0a0a0a" zPosition="-1" />

            <!-- Naslovna traka -->
            <eLabel position="0,0" size="1920,80" backgroundColor="#1a1a1a" zPosition="1" />
            <eLabel text="📋 BROKEN LINKS LOG" position="40,20" size="600,50" font="Regular;34" foregroundColor="#ffcc00" backgroundColor="#00000000" transparent="1" zPosition="2" />

            <!-- Linija ispod headera -->
            <eLabel position="0,80" size="1920,2" backgroundColor="#ffcc00" zPosition="1" />

            <!-- Glavni prozor za log -->
            <widget name="log_text" position="40,100" size="1800,840" font="Regular;26" foregroundColor="#ffffff" backgroundColor="#0a0a0a" halign="left" valign="top" transparent="0" />

            <!-- Donja status traka -->
            <eLabel position="0,960" size="1920,120" backgroundColor="#1a1a1a" zPosition="1" />

            <!-- Linija iznad footera -->
            <eLabel position="0,960" size="1920,2" backgroundColor="#ffcc00" zPosition="1" />

            <!-- Informacija o poziciji -->
            <widget name="info" position="40,970" size="1400,50" font="Regular;24" foregroundColor="#00ffcc" backgroundColor="#00000000" transparent="1" halign="left" zPosition="2" />

            <!-- Red dugme (EXIT) -->
            <eLabel position="1500,975" size="50,50" backgroundColor="#ff0000" zPosition="2" />
            <eLabel text="EXIT" position="1570,970" size="100,50" font="Regular;28" foregroundColor="#ffffff" backgroundColor="#00000000" transparent="1" zPosition="2" />

            <!-- Green dugme (CLEAR) -->
            <eLabel position="1720,975" size="50,50" backgroundColor="#00ff00" zPosition="2" />
            <eLabel text="CLEAR" position="1790,970" size="120,50" font="Regular;28" foregroundColor="#ffffff" backgroundColor="#00000000" transparent="1" zPosition="2" />

            <!-- Scroll indikatori -->
            <eLabel text="▲" position="1850,120" size="40,40" font="Regular;32" foregroundColor="#ffcc00" backgroundColor="#00000000" transparent="1" halign="center" zPosition="2" />
            <eLabel text="▼" position="1850,900" size="40,40" font="Regular;32" foregroundColor="#ffcc00" backgroundColor="#00000000" transparent="1" halign="center" zPosition="2" />

            <!-- Donja linija -->
            <eLabel position="0,1078" size="1920,2" backgroundColor="#ffcc00" zPosition="1" />
        </screen>
    """

    def __init__(self, session, log_file):
        Screen.__init__(self, session)
        self.session = session
        self.log_file = log_file

        self["log_text"] = Label("")
        self["info"] = Label("")

        self["actions"] = ActionMap(["SetupActions", "DirectionActions", "ColorActions"], {
            "cancel": self.close,
            "red": self.close,
            "green": self.clear_log,
            "yellow": self.clear_log,
            "blue": self.clear_log,
            "up": self.scroll_up,
            "down": self.scroll_down,
            "left": self.scroll_page_up,
            "right": self.scroll_page_down,
        }, -1)

        self.scroll_position = 0
        self.lines = []
        # Povećan broj linija za FHD
        self.max_lines_on_screen = 32

        self.load_log_content()

    def load_log_content(self):
        """Učitava log fajl i prikazuje ga"""
        try:
            if os.path.exists(self.log_file):
                with open(self.log_file, 'r') as f:
                    content = f.read()
                self.lines = content.split('\n')
                self.update_display()
            else:
                self["log_text"].setText("Log file does not exist.\n\nNo broken links recorded yet.")
                self["info"].setText("No log file found")
        except Exception as e:
            self["log_text"].setText("Error reading log file:\n{}".format(str(e)))
            self["info"].setText("Error loading log")

    def update_display(self):
        """Ažurira prikaz trenutne pozicije"""
        if not self.lines:
            self["log_text"].setText("Log file is empty.")
            self["info"].setText("Log is empty | Red: Exit | Green: Clear")
            return

        start = self.scroll_position
        end = min(start + self.max_lines_on_screen, len(self.lines))
        visible_lines = self.lines[start:end]
        display_text = "\n".join(visible_lines)

        total_lines = len(self.lines)
        if total_lines > 0:
            percent = int((self.scroll_position / total_lines) * 100)
            self["info"].setText(
                "Lines: {}-{} of {} ({}%) | Up/Down scroll | Left/Right page | Green: Clear | Red: Exit".format(
                    start + 1, end, total_lines, percent))

        if len(display_text) > 10000:
            display_text = display_text[-10000:] + "\n\n... (truncated)"
        self["log_text"].setText(display_text)

    def scroll_up(self):
        if self.scroll_position > 0:
            self.scroll_position -= 1
            self.update_display()

    def scroll_down(self):
        if self.scroll_position + self.max_lines_on_screen < len(self.lines):
            self.scroll_position += 1
            self.update_display()

    def scroll_page_up(self):
        if self.scroll_position > 0:
            self.scroll_position = max(0, self.scroll_position - self.max_lines_on_screen)
            self.update_display()

    def scroll_page_down(self):
        if self.scroll_position + self.max_lines_on_screen < len(self.lines):
            self.scroll_position = min(len(self.lines) - self.max_lines_on_screen,
                                       self.scroll_position + self.max_lines_on_screen)
            self.update_display()

    def clear_log(self):
        def confirm_clear(answer):
            if answer:
                try:
                    with open(self.log_file, 'w') as f:
                        f.write("")
                    self.lines = []
                    self.scroll_position = 0
                    self.update_display()
                    self.session.open(MessageBox, "Log file cleared!", MessageBox.TYPE_INFO)
                except Exception as e:
                    self.session.open(MessageBox, "Error clearing log: {}".format(str(e)), MessageBox.TYPE_ERROR)

        self.session.openWithCallback(confirm_clear, MessageBox,
                                      "Are you sure you want to clear the log file?\n\nThis action cannot be undone!",
                                      MessageBox.TYPE_YESNO)


class CiefpYouTubeMainMenu(Screen):
    skin = """
        <screen position="center,center" size="1920,1080" backgroundColor="#660033" flags="wfNoBorder">
            <eLabel position="0,0" size="1920,100" backgroundColor="#1a1a1a" zPosition="-1" />
            <eLabel text="..:: CiefpYouTube ::.." position="60,25" size="600,50" font="Regular;40" foregroundColor="#ffffff" backgroundColor="#00000000" transparent="1" />

            <widget name="menu" position="150,150" size="500,650" scrollbarMode="showOnDemand" itemHeight="55" font="Regular;28" foregroundColor="#ffffff" backgroundColor="#1a1a1a" zPosition="2" />

            <widget name="youtube_icon" position="800,150" size="1000,650" zPosition="1" alphatest="on" />

            <eLabel position="0,900" size="1920,50" backgroundColor="#1a1a1a" zPosition="1" />
            <widget name="status" position="0,900" size="1920,50" font="Regular;24" halign="center" foregroundColor="#ffcc00" backgroundColor="#1a1a1a" transparent="1" zPosition="2" />

            <!-- Colored buttons -->
            <eLabel position="0,980" size="1920,100" backgroundColor="#1a1a1a" zPosition="1" />
            <eLabel position="60,1015" size="30,30" backgroundColor="red" zPosition="2" />
            <eLabel text="EXIT"  position="105,1010" size="150,40" font="Regular;30" foregroundColor="#ffffff" backgroundColor="#1a1a1a" transparent="1" zPosition="2" />

            <eLabel position="300,1015" size="30,30" backgroundColor="green" zPosition="2" />
            <eLabel text="SEARCH"  position="345,1010" size="150,40" font="Regular;30" foregroundColor="#ffffff" backgroundColor="#1a1a1a" transparent="1" zPosition="2" />

            <eLabel position="510,1015" size="30,30" backgroundColor="yellow" zPosition="2" />
            <eLabel text="SETTINGS" position="555,1010" size="200,40" font="Regular;30" foregroundColor="#ffffff" backgroundColor="#1a1a1a" transparent="1" zPosition="2" />

            <eLabel position="755,1015" size="30,30" backgroundColor="blue" zPosition="2" />
            <eLabel text="ABOUT" position="795,1010" size="150,40" font="Regular;30" foregroundColor="#ffffff" backgroundColor="#1a1a1a" transparent="1" zPosition="2" />
        </screen>
    """

    def __init__(self, session):
        Screen.__init__(self, session)
        self.session = session
        
        # Load settings
        self.settings = load_settings()
        
        # Initialize extractor with settings
        self.extractor = ShortsExtractor(
            quality=self.settings.get('quality', '1080'),
            max_results=int(self.settings.get('max_results', '30'))
        )

        self["youtube_icon"] = Pixmap()
        self.onLayoutFinish.append(self.loadIcon)

        # Load user & live channels
        self.user_channels = self.loadUserChannels()
        self.live_channels = self.loadLiveChannels()
        # Menu options
        self.list = [
            ("🔍 Search YouTube", "search"),

            # User Channels i Live Channels (odmah ispod Search)
        ]

        # Add User Channels category
        if self.user_channels:
            self.list.append(("📺 User Channels", "user_channels"))
        if self.live_channels:
            self.list.append(("🔴 Live Channels", "live_channels"))
        self.list.append(("📂 Latest playlist (Quick open)", "saved_playlist"))

        self.list.append(("─" * 40, "separator"))
        self.list.append(("⚙️ Edit User Channels", "edit_channels"))
        self.list.append(("🗑️ Delete Playlists", "delete_playlists"))

        # Separator pa WebCam i Broken Log
        self.list.append(("─" * 40, "separator"))
        self.list.append(("🎥 WebCam Prenj (from bouquet)", "webcam_prenj"))

        # Dodaj verziju buketa kao posebnu liniju
        bouquet_version = self.get_bouquet_version()
        if bouquet_version:
            version_display = f"📋 {bouquet_version}"
            self.list.append((version_display, "webcam_version"))

        self.list.append(("⚠️ Broken Links Log", "broken_log"))

        # Zatim separator i ostale kategorije
        self.list.append(("─" * 40, "separator"))
        self.list.append(("📥 Download Manager (from playlists)", "download_manager"))
        self.list.append(("─" * 40, "separator"))
        self.list.append(("🎬 YouTube Shorts", "yt_shorts"))
        self.list.append(("🎵 YouTube Music", "yt_music"))
        self.list.append(("🎥 YouTube Trailers", "yt_trailers"))
        self.list.append(("📰 YouTube News", "yt_news"))
        self.list.append(("🎮 YouTube Gaming", "yt_gaming"))
        self.list.append(("🔥 YouTube Trending", "yt_trending"))
        self.list.append(("🔴 Live Now", "yt_live"))
        self.list.append(("🎙️ Podcasts", "yt_podcast"))
        self.list.append(("✨ New For You", "yt_new"))

        self.list.append(("─" * 40, "separator"))

        # Zabava i humor
        self.list.append(("🤣 Comedy & Fails", "yt_comedy"))
        self.list.append(("🎬 Movie Reviews", "yt_moviereviews"))

        self.list.append(("─" * 40, "separator"))

        # Edukacija i nauka
        self.list.append(("📚 Educational", "yt_educational"))
        self.list.append(("🔬 Science & Tech", "yt_science"))
        self.list.append(("📖 Documentaries", "yt_docs"))
        self.list.append(("💻 Programming & Tech", "yt_programming"))
        self.list.append(("📐 Mathematics & Physics", "yt_math"))

        self.list.append(("─" * 40, "separator"))

        # Sport
        self.list.append(("⚽ Sports Highlights", "yt_sports"))
        self.list.append(("🏀 NBA/Basketball", "yt_basketball"))
        self.list.append(("⚽ Football/Soccer", "yt_football"))

        self.list.append(("─" * 40, "separator"))

        # Životni stil
        self.list.append(("💪 Fitness & Gym", "yt_fitness"))
        self.list.append(("🎨 Art & Creativity", "yt_art"))
        self.list.append(("🏠 Home & DIY", "yt_diy"))
        self.list.append(("🍳 Cooking & Recipes", "yt_cooking"))

        self.list.append(("─" * 40, "separator"))

        # Recenzije i putovanja
        self.list.append(("📱 Tech Reviews", "yt_tech"))
        self.list.append(("🚗 Car Reviews", "yt_cars"))
        self.list.append(("✈️ Travel Vlogs", "yt_travel"))
        self.list.append(("🐶 Animals & Pets", "yt_animals"))

        self["menu"] = MenuList(self.list)
        self["status"] = Label("")
        self["status"].setText("Select category or search YouTube")
        
        self["actions"] = ActionMap(["WizardActions", "DirectionActions", "ColorActions"], {
            "ok": self.selectOption,
            "back": self.close,
            "up": self.keyUp,
            "down": self.keyDown,
            "red": self.close,
            "green": self.openSearch,
            "yellow": self.openSettings,
            "blue": self.showAbout,
        }, -1)

    def loadIcon(self):
        icon_path = "/usr/lib/enigma2/python/Plugins/Extensions/CiefpYouTube/icons/youtube.png"
        if os.path.exists(icon_path):
            self["youtube_icon"].instance.setPixmapFromFile(icon_path)

    def loadUserChannels(self):
        if os.path.exists(USER_CHANNELS_FILE):
            try:
                with open(USER_CHANNELS_FILE, 'r') as f:
                    data = json.load(f)
                    return data.get('channels', [])
            except:
                return []
        return []

    def loadLiveChannels(self):
        if os.path.exists(LIVE_CHANNELS_FILE):
            try:
                with open(LIVE_CHANNELS_FILE, 'r') as f:
                    data = json.load(f)
                    return data.get('live_channels', [])
            except Exception as e:
                print(f"[CiefpYouTube] Live channels error: {e}")
                return []

        return []

    def get_bouquet_version(self):
        """Čita verziju buketa iz #NAME linije za prikaz u meniju"""
        bouquet_path = "/etc/enigma2/userbouquet.web_cam____prenj___.tv"

        if not os.path.exists(bouquet_path):
            return "No Userbouquet"

        try:
            with open(bouquet_path, 'r', encoding='utf-8', errors='ignore') as f:
                for line in f:
                    if line.strip().startswith('#NAME'):
                        version_text = line.replace('#NAME ', '').strip()
                        # Skrati ako je predugo za prikaz u meniju (max 60 karaktera)
                        if len(version_text) > 100:
                            version_text = version_text[:98] + "..."
                        return version_text
        except Exception as e:
            print(f"[CiefpYouTube] Error reading bouquet version: {e}")

        return "Unknown version"

    def load_webcam_bouquet(self):
        """Parsira userbouquet i vadi YouTube linkove, vraća (urls, version)"""
        bouquet_path = "/etc/enigma2/userbouquet.web_cam____prenj___.tv"
        youtube_urls = []
        bouquet_version = "WebCam Prenj"  # Default ako nema verzije

        if not os.path.exists(bouquet_path):
            msg = _("Userbouquet does not exist!") + "\n\n" + \
                  _("Use the WebCamE2PrenjSF plugin to download or refresh the userbouquet.") + "\n\n" + \
                  _("Path: /etc/enigma2/userbouquet.web_cam____prenj___.tv")
            self.session.open(MessageBox, msg, MessageBox.TYPE_INFO)
            return [], ""

        try:
            with open(bouquet_path, 'r', encoding='utf-8', errors='ignore') as f:
                lines = f.readlines()

            # Prvo pročitaj #NAME liniju za verziju
            # U load_webcam_bouquet
            for line in lines:
                if line.strip().startswith('#NAME'):
                    name_line = line.strip()
                    # Ukloni '#NAME ' i zadrži sve ostalo
                    version_text = name_line.replace('#NAME ', '').strip()
                    bouquet_version = version_text
                    print(f"[CiefpYouTube] Bouquet version FULL: '{bouquet_version}'")
                    break

            # ... ostatak koda za parsiranje linkova (isti kao prije) ...
            for i, line in enumerate(lines):
                line = line.strip()

                if line.startswith('#SERVICE') and ('YT-DLP' in line or 'yt-dlp' in line.lower()):
                    parts = line.split(':')
                    if len(parts) >= 10:
                        url_part = parts[-1]

                        if 'YT-DLP%3a//' in url_part:
                            url = url_part.replace('YT-DLP%3a//', '')
                        elif 'YT-DLP://' in url_part:
                            url = url_part.replace('YT-DLP://', '')
                        elif 'yt-dlp%3a//' in url_part.lower():
                            url = url_part.lower().replace('yt-dlp%3a//', '')
                        else:
                            url = url_part

                        url = urllib.parse.unquote(url)

                        if 'youtube.com/watch' in url or 'youtu.be/' in url:
                            title = "YouTube Stream"
                            if i + 1 < len(lines):
                                next_line = lines[i + 1].strip()
                                if next_line.startswith('#DESCRIPTION'):
                                    title = next_line.replace('#DESCRIPTION', '').strip()
                                    title = title.split('\\c00')[0].strip()
                                    if title.endswith('@'):
                                        title = title[:-1].strip()

                            youtube_urls.append({
                                'title': f"🎥 {title}",
                                'url': url,
                                'author': 'WebCam'
                            })
                            print(f"[CiefpYouTube] Found: {title} -> {url}")

            # Ako nismo našli ništa, probaj drugi metod
            if not youtube_urls:
                for line in lines:
                    line = line.strip()
                    if 'youtube.com' in line or 'youtu.be' in line:
                        import re
                        urls = re.findall(r'(https?://[^\s]+)', line)
                        for url in urls:
                            url = urllib.parse.unquote(url)
                            if 'youtube.com/watch' in url or 'youtu.be/' in url:
                                youtube_urls.append({
                                    'title': 'YouTube Stream',
                                    'url': url,
                                    'author': 'WebCam'
                                })

        except Exception as e:
            print(f"[CiefpYouTube] Error parsing bouquet: {e}")
            import traceback
            traceback.print_exc()
            self.session.open(MessageBox, f"Error parsing bouquet:\n{str(e)}", MessageBox.TYPE_ERROR)
            return [], ""

        print(f"[CiefpYouTube] Total YouTube URLs found: {len(youtube_urls)}")
        return youtube_urls, bouquet_version

    def load_webcam_playlist(self, source_type):
        """Učitava webcam buket i kreira playlistu"""
        print("[CiefpYouTube] ========================================")
        print("[CiefpYouTube] load_webcam_playlist CALLED")
        print(f"[CiefpYouTube] source_type={source_type}")
        print("[CiefpYouTube] ========================================")

        self["status"].setText("Loading WebCam Prenj bouquet...")

        # Učitaj YouTube linkove i verziju iz buketa
        youtube_urls, bouquet_version = self.load_webcam_bouquet()

        if not youtube_urls:
            self.session.open(MessageBox, "No YouTube streams found in WebCam Prenj bouquet!", MessageBox.TYPE_ERROR)
            return

        print(
            f"[CiefpYouTube] load_webcam_playlist: calling CiefpShortsPlayer with webcam_mode=True, {len(youtube_urls)} videos, version={bouquet_version}")

        # Ako ima linkova, direktno otvori plejer sa webcam_mode=True i verzijom
        self.session.open(CiefpShortsPlayer, youtube_urls, webcam_mode=True, bouquet_version=bouquet_version)

        # Takođe sačuvaj kao JSON za kasnije korišćenje (sa verzijom)
        try:
            playlist_dir = "/usr/lib/enigma2/python/Plugins/Extensions/CiefpYouTube/playlists/"
            if not os.path.exists(playlist_dir):
                os.makedirs(playlist_dir)

            playlist_file = os.path.join(playlist_dir, "webcam_prenj.json")
            with open(playlist_file, 'w') as f:
                json.dump({
                    "playlist_name": "WebCam Prenj",
                    "bouquet_version": bouquet_version,
                    "videos": youtube_urls
                }, f, indent=2)
            print(f"[CiefpYouTube] Saved webcam playlist to {playlist_file}")
        except Exception as e:
            print(f"[CiefpYouTube] Error saving playlist: {e}")

    def show_broken_links_log(self):
        """Prikazuje log neaktivnih linkova sa skrolovanjem"""
        log_file = "/tmp/ciefp_youtube_broken_links.log"

        if not os.path.exists(log_file):
            self.session.open(MessageBox, "No broken links log found!\n\nLog file will be created when a stream fails.",
                              MessageBox.TYPE_INFO)
            return

        try:
            with open(log_file, 'r') as f:
                content = f.read()

            if not content.strip():
                self.session.open(MessageBox, "Log file is empty - no broken links recorded yet.", MessageBox.TYPE_INFO)
                return

            # Otvori novi screen za pregled loga
            self.session.open(LogViewerScreen, log_file)

        except Exception as e:
            self.session.open(MessageBox, f"Error reading log: {str(e)}", MessageBox.TYPE_ERROR)

    def broken_log_callback(self, choice):
        if not choice:
            return

        action = choice[1]
        log_file = "/tmp/ciefp_youtube_broken_links.log"

        if action == "view":
            try:
                with open(log_file, 'r') as f:
                    content = f.read()
                # Prikaži u MessageBox-u (ograniči dužinu)
                if len(content) > 3000:
                    content = content[-3000:] + "\n\n... (truncated)"
                self.session.open(MessageBox, content, MessageBox.TYPE_INFO)
            except:
                pass

        elif action == "clear":
            try:
                with open(log_file, 'w') as f:
                    f.write("")
                self.session.open(MessageBox, "Log file cleared!", MessageBox.TYPE_INFO)
            except:
                pass

        elif action == "path":
            self.session.open(MessageBox, f"Log file location:\n{log_file}", MessageBox.TYPE_INFO)

    def delete_playlists_menu(self):
        """Otvara meni za brisanje plejlisti"""
        if not os.path.exists(PLAYLISTS_DIR):
            self.session.open(MessageBox, "No playlists directory found!", MessageBox.TYPE_INFO)
            return

        playlist_files = glob.glob(os.path.join(PLAYLISTS_DIR, "*.json"))

        if not playlist_files:
            self.session.open(MessageBox, "No playlist files to delete!", MessageBox.TYPE_INFO)
            return

        # Kreiraj listu za ChoiceBox
        choices = [("Delete ALL playlists", "all")]
        choices.append(("─" * 40, "separator"))

        for f in playlist_files:
            try:
                with open(f, 'r') as file:
                    data = json.load(file)
                    name = data.get("playlist_name", os.path.basename(f))
                    choices.append((f"🗑️ {name}", f))
            except:
                choices.append((f"🗑️ {os.path.basename(f)}", f))

        self.session.openWithCallback(self.delete_playlists_callback, ChoiceBox, title="Delete Playlists:",
                                      list=choices)

    def delete_playlists_callback(self, choice):
        if not choice:
            return

        if choice[1] == "all":
            # Obriši sve
            msg = f"Delete ALL playlists?"
            self.session.openWithCallback(self.confirm_delete_all_playlists, MessageBox, msg, MessageBox.TYPE_YESNO)
        elif choice[1] != "separator":
            # Obriši jedan fajl
            filepath = choice[1]
            try:
                with open(filepath, 'r') as f:
                    data = json.load(f)
                    name = data.get("playlist_name", os.path.basename(filepath))
                msg = f"Delete playlist '{name}'?"
                self.session.openWithCallback(lambda x: self.delete_single_playlist(x, filepath, name), MessageBox, msg,
                                              MessageBox.TYPE_YESNO)
            except:
                pass

    def confirm_delete_all_playlists(self, answer):
        if answer:
            deleted = 0
            for f in glob.glob(os.path.join(PLAYLISTS_DIR, "*.json")):
                try:
                    os.remove(f)
                    deleted += 1
                except:
                    pass
            self.session.open(MessageBox, f"Deleted {deleted} playlist(s)!", MessageBox.TYPE_INFO)

    def delete_single_playlist(self, answer, filepath, name):
        if answer:
            try:
                os.remove(filepath)
                self.session.open(MessageBox, f"Playlist '{name}' deleted!", MessageBox.TYPE_INFO)
            except Exception as e:
                self.session.open(MessageBox, f"Error deleting: {str(e)}", MessageBox.TYPE_ERROR)

    def saveUserChannels(self, channels):
        try:
            with open(USER_CHANNELS_FILE, 'w') as f:
                json.dump({'channels': channels}, f, indent=2)
            return True
        except:
            return False

    def keyUp(self):
        self["menu"].up()
        
    def keyDown(self):
        self["menu"].down()

    def openSettings(self):
        """Open settings screen"""
        self.session.open(SettingsScreen, self.settingsClosed)
    
    def settingsClosed(self, changed):
        if changed:
            # Reload settings and recreate extractor
            self.settings = load_settings()
            self.extractor = ShortsExtractor(
                quality=self.settings.get('quality', '1080'),
                max_results=int(self.settings.get('max_results', '30'))
            )
            self["status"].setText(f"Settings updated! Quality: {self.settings.get('quality', '1080')}p, Max: {self.settings.get('max_results', '30')}")
            self["info"].setText(f"Settings: {self.settings.get('quality', '1080')}p | {self.settings.get('max_results', '30')} videos")

    def showAbout(self):
        about_text = f"""CiefpYouTube v{PLUGIN_VERSION}

    YouTube Video Browser for Enigma2

    Features:
    • Search YouTube videos
    • Shorts, Music, Trailers, News, Gaming
    • Live streams, Podcasts
    • User channels (save your favorites)
    • Live channels (save your favorites)
    • Creating a playlist
    • Configurable max results

    Player types:
    • GStreamer - default, works with all
    • DVB Player - original Enigma2 player
    • Exteplayer3 - requires ServiceApp
    • MoviePlayer - SINGLE PLAY ONLY (full controls)

    Created by Ciefp
    © 2026"""
        self.session.open(MessageBox, about_text, MessageBox.TYPE_INFO)

    def selectOption(self):
        current = self["menu"].getCurrent()
        if current:
            source_type = current[1]

            # --- NOVO: Otvaranje ChoiceBox-a sa istorijom sačuvanih lista ---
            if source_type == "saved_playlist":
                if os.path.exists(PLAYLISTS_DIR):
                    files = [f for f in os.listdir(PLAYLISTS_DIR) if f.endswith('.json')]
                    if files:
                        # Učitaj mapiranje za kanale
                        url_mapping = self.load_channel_name_mapping()

                        saved_lists = []
                        for filename in files:
                            try:
                                with open(os.path.join(PLAYLISTS_DIR, filename), 'r') as f:
                                    data = json.load(f)
                                    raw_name = data.get("playlist_name", filename.replace('.json', ''))
                                    # Dobij lijepi naziv
                                    pretty_name = self.get_pretty_playlist_name(raw_name, url_mapping)
                                    saved_lists.append((pretty_name, os.path.join(PLAYLISTS_DIR, filename)))
                            except:
                                pass
                        if saved_lists:
                            # Sortiraj po nazivu
                            saved_lists.sort(key=lambda x: x[0].lower())

                            if len(saved_lists) == 1:
                                self.openSavedPlaylistCallback((saved_lists[0][0], saved_lists[0][1]))
                                return
                            self.session.openWithCallback(self.openSavedPlaylistCallback, ChoiceBox,
                                                          title="Select a saved playlist:", list=saved_lists)
                            return
                self.session.open(MessageBox, "No saved playlists!\nOpen a channel to automatically create a playlist.",
                                  MessageBox.TYPE_ERROR)
                return
            # -----------------------------------------------------------------

            if source_type == "separator":
                return
            elif source_type == "webcam_version":
                # Ovo je samo informativna linija, ne radi ništa
                return
            elif source_type == "search":
                self.openSearch()
            elif source_type == "user_channels":
                self.showUserChannels()
            elif source_type == "edit_channels":
                self.editUserChannels()
            elif source_type == "delete_playlists":
                self.delete_playlists_menu()
            elif source_type == "live_channels":
                self.showLiveChannels()
            elif source_type == "webcam_prenj":
                print("[CiefpYouTube] selectOption: calling load_webcam_playlist")  # DODAJ OVO
                self.load_webcam_playlist(source_type)
            elif source_type == "broken_log":
                self.show_broken_links_log()
            elif source_type == "download_manager":
                from .ytdownloader import YouTubeDownloaderScreen
                self.session.open(YouTubeDownloaderScreen)
            else:
                self["status"].setText(f"Loading {current[0]}...")
                threading.Thread(target=self.loadVideos, args=(source_type, current[0]), daemon=True).start()

    def openSearch(self):
        self.session.openWithCallback(self.searchPerformed, VirtualKeyBoard, title="Enter search term:", text="")
    
    def searchPerformed(self, search_term):
        if search_term and search_term.strip():
            self["status"].setText(f"Searching: {search_term}...")
            threading.Thread(target=self.loadVideos, args=("search", search_term), daemon=True).start()

    def showUserChannels(self):
        if not self.user_channels:
            self.session.open(MessageBox, "No user channels saved!\nUse 'Edit User Channels' to add channels.", MessageBox.TYPE_INFO)
            return
        
        choices = [(channel['name'], channel['url']) for channel in self.user_channels]
        self.session.openWithCallback(self.userChannelSelected, ChoiceBox, title="Select Channel:", list=choices)

    def showLiveChannels(self):
        if not self.live_channels:
            self.session.open(
                MessageBox,
                "No live channels saved!",
                MessageBox.TYPE_INFO
            )
            return

        choices = [
            (channel['name'], channel['url'])
            for channel in self.live_channels
        ]

        self.session.openWithCallback(
            self.liveChannelSelected,
            ChoiceBox,
            title="Select Live Channel:",
            list=choices
        )

    def liveChannelSelected(self, choice):
        if choice:
            channel_url = choice[1]
            channel_name = choice[0]

            self["status"].setText(
                f"Loading live stream from {channel_name}..."
            )

            threading.Thread(
                target=self.loadVideos,
                args=("live_channel", channel_url),
                daemon=True
            ).start()
    
    def userChannelSelected(self, choice):
        if choice:
            channel_url = choice[1]
            channel_name = choice[0]
            self["status"].setText(f"Loading {channel_name}...")
            threading.Thread(target=self.loadVideos, args=("channel", channel_url), daemon=True).start()

    def editUserChannels(self):
        menu_items = [
            ("Add New Channel", "add"),
            ("Remove All Channels", "remove_all"),
        ]
        
        if self.user_channels:
            menu_items.insert(1, ("View/Remove Channels", "remove"))
        
        self.session.openWithCallback(self.editMenuSelected, ChoiceBox, title="Edit User Channels:", list=menu_items)
    
    def editMenuSelected(self, choice):
        if not choice:
            return
        
        action = choice[1]
        
        if action == "add":
            self.addUserChannel()
        elif action == "remove":
            self.removeUserChannel()
        elif action == "remove_all":
            self.user_channels = []
            self.saveUserChannels(self.user_channels)
            self.refreshMenu()
            self.session.open(MessageBox, "All user channels removed!", MessageBox.TYPE_INFO)
    
    def addUserChannel(self):
        self.session.openWithCallback(self.addChannelName, VirtualKeyBoard, title="Enter channel name:", text="")
    
    def addChannelName(self, name):
        if name and name.strip():
            self.pending_channel_name = name.strip()
            self.session.openWithCallback(self.addChannelUrl, VirtualKeyBoard, title=f"Enter URL for {name}:", text="https://www.youtube.com/@")
    
    def addChannelUrl(self, url):
        if url and url.strip():
            self.user_channels.append({
                'name': self.pending_channel_name,
                'url': url.strip()
            })
            self.saveUserChannels(self.user_channels)
            self.refreshMenu()
            self.session.open(MessageBox, f"Channel '{self.pending_channel_name}' added!", MessageBox.TYPE_INFO)
    
    def removeUserChannel(self):
        choices = [(channel['name'], idx) for idx, channel in enumerate(self.user_channels)]
        self.session.openWithCallback(self.removeChannelSelected, ChoiceBox, title="Select channel to remove:", list=choices)
    
    def removeChannelSelected(self, choice):
        if choice:
            idx = choice[1]
            removed = self.user_channels.pop(idx)
            self.saveUserChannels(self.user_channels)
            self.refreshMenu()
            self.session.open(MessageBox, f"Channel '{removed['name']}' removed!", MessageBox.TYPE_INFO)

    def refreshMenu(self):
        self.user_channels = self.loadUserChannels()
        self.live_channels = self.loadLiveChannels()

        # Učitaj verziju buketa
        bouquet_version = self.get_bouquet_version()

        new_list = [
            ("🔍 Search YouTube", "search"),
            ("─" * 40, "separator"),
            ("📂 Latest playlist (Quick open)", "saved_playlist"),
            ("─" * 40, "separator"),
            ("📥 Download Manager (from playlists)", "download_manager"),  # DODAJTE OVO
            ("🎬 YouTube Shorts", "yt_shorts"),
            ("🎵 YouTube Music", "yt_music"),
            ("🎥 YouTube Trailers", "yt_trailers"),
            ("📰 YouTube News", "yt_news"),
            ("🎮 YouTube Gaming", "yt_gaming"),
            ("🔥 YouTube Trending", "yt_trending"),
            ("🔴 Live Now", "yt_live"),
            ("🎙️ Podcasts", "yt_podcast"),
            ("✨ New For You", "yt_new"),

            ("─" * 40, "separator"),

            ("🤣 Comedy & Fails", "yt_comedy"),
            ("🎬 Movie Reviews", "yt_moviereviews"),

            ("─" * 40, "separator"),

            ("📚 Educational", "yt_educational"),
            ("🔬 Science & Tech", "yt_science"),
            ("📖 Documentaries", "yt_docs"),
            ("💻 Programming & Tech", "yt_programming"),
            ("📐 Mathematics & Physics", "yt_math"),

            ("─" * 40, "separator"),

            ("⚽ Sports Highlights", "yt_sports"),
            ("🏀 NBA/Basketball", "yt_basketball"),
            ("⚽ Football/Soccer", "yt_football"),

            ("─" * 40, "separator"),

            ("💪 Fitness & Gym", "yt_fitness"),
            ("🎨 Art & Creativity", "yt_art"),
            ("🏠 Home & DIY", "yt_diy"),
            ("🍳 Cooking & Recipes", "yt_cooking"),

            ("─" * 40, "separator"),

            ("📱 Tech Reviews", "yt_tech"),
            ("🚗 Car Reviews", "yt_cars"),
            ("✈️ Travel Vlogs", "yt_travel"),
            ("🐶 Animals & Pets", "yt_animals"),

            ("─" * 40, "separator"),

            ("🎥 WebCam Prenj (from bouquet)", "webcam_prenj"),
        ]

        # Dodaj verziju buketa kao posebnu liniju
        if bouquet_version:
            version_display = f"📋 {bouquet_version}"
            new_list.append((version_display, "webcam_version"))

        new_list.append(("⚠️ Broken Links Log", "broken_log"))

        if self.user_channels:
            new_list.append(("📺 User Channels", "user_channels"))

        if self.live_channels:
            new_list.append(("🔴 Live Channels", "live_channels"))

        new_list.append(("⚙️ Edit User Channels", "edit_channels"))
        new_list.append(("🗑️ Delete Playlists", "delete_playlists"))

        self["menu"].setList(new_list)
        self.list = new_list

    def openSavedPlaylistCallback(self, answer):
        """Callback nakon odabira playliste iz ChoiceBox-a"""
        if answer:
            filepath = answer[1]
            try:
                with open(filepath, 'r') as f:
                    data = json.load(f)
                    playlist = data.get("videos", [])
                    playlist_name = data.get("playlist_name", "")
                    bouquet_version = data.get("bouquet_version", "")

                if playlist:
                    # UKLONI specijalni tretman za WebCam - sve ide u CiefpShortsPlayer
                    # WebCam playlisti proslijedi bouquet_version ako postoji
                    if playlist_name == "WebCam Prenj" and bouquet_version:
                        # Sačuvaj verziju u playlisti da je CiefpShortsPlayer može koristiti
                        for video in playlist:
                            video['bouquet_version'] = bouquet_version

                    # SVI JSON fajlovi (i WebCam i ostali) idu u CiefpShortsPlayer
                    self.session.open(CiefpShortsPlayer, playlist)

            except Exception as e:
                print(f"[CiefpYouTube] Error opening selected list: {e}")
                self.session.open(MessageBox, f"Error opening playlist: {str(e)}", MessageBox.TYPE_ERROR)

    def webcam_playlist_choice(self, choice, playlist, bouquet_version=""):
        """Callback za izbor načina reprodukcije WebCam liste"""
        if not choice:
            return
        mode = choice[1]
        if mode == "single":
            choices = [(video.get('title', 'Unknown'), idx) for idx, video in enumerate(playlist)]
            self.session.openWithCallback(
                lambda c: self.play_single_webcam(c, playlist),
                ChoiceBox,
                title="Select camera to watch:",
                list=choices
            )
        elif mode == "playlist":
            self.session.open(CiefpShortsPlayer, playlist, webcam_mode=True, bouquet_version=bouquet_version)

    def play_single_webcam(self, choice, playlist):
        """Reprodukuje pojedinačnu kameru bez auto-switch"""
        if not choice:
            return

        idx = choice[1]
        single_video = [playlist[idx]]  # Kreiraj listu sa samo jednom kamerom

        # Otvori sa webcam_mode=False da nema auto-switch
        self.session.open(CiefpShortsPlayer, single_video, webcam_mode=False)

    def load_channel_name_mapping(self):
        """Učitava mapiranje URL -> naziv iz user_channels.json"""
        mapping = {}

        # Učitaj user_channels
        if os.path.exists(USER_CHANNELS_FILE):
            try:
                with open(USER_CHANNELS_FILE, 'r') as f:
                    data = json.load(f)
                    for channel in data.get('channels', []):
                        url = channel.get('url', '')
                        name = channel.get('name', '')
                        if url and name:
                            mapping[url] = name
                            # Dodaj i verziju bez /videos na kraju
                            if url.endswith('/videos'):
                                mapping[url[:-8]] = name
                            # Dodaj i verziju sa /videos na kraju ako je URL bez njega
                            if not url.endswith('/videos'):
                                mapping[url + '/videos'] = name
            except:
                pass

        return mapping

    def get_pretty_playlist_name(self, playlist_name, url_mapping):
        """Konvertuje playlist name u lijepi prikaz"""
        # Ako je WebCam Prenj, ostavi ga
        if playlist_name == "WebCam Prenj":
            return "WebCam Prenj"

        # Ako je YouTube Music (specijalna kategorija)
        if playlist_name == "YouTube Music":
            return "YouTube Music"

        # Provjeri da li je URL u mapping-u
        if playlist_name in url_mapping:
            return url_mapping[playlist_name]

        # Provjeri da li je URL bez /videos na kraju
        if playlist_name.endswith('/videos'):
            base_url = playlist_name[:-8]
            if base_url in url_mapping:
                return url_mapping[base_url]

        # Ako je običan search term (nije URL), vrati ga kako jeste
        if not playlist_name.startswith('http'):
            return playlist_name

        # Ako je URL ali nije mapiran, pokušaj izvući ime iz URL-a
        if '@' in playlist_name:
            parts = playlist_name.split('@')
            if len(parts) > 1:
                handle = parts[1].split('/')[0]
                return f"@{handle}"

        return playlist_name

    def get_safe_filename(self, name):
        """Konvertuje naziv u siguran filename"""
        # Zamijeni sve što nije slovo, broj, space, underscore ili crticu
        safe = "".join([c for c in name if c.isalnum() or c in (' ', '_', '-')]).strip()
        safe = safe.replace(' ', '_')
        # Ukloni višestruke underscore
        while '__' in safe:
            safe = safe.replace('__', '_')
        # Ukloni underscore na početku i kraju
        safe = safe.strip('_')
        return safe + ".json"

    def loadVideos(self, source_type, search_term):
        playlist = self.extractor.get_shorts_list(source_type, search_term)

        if playlist and search_term:
            try:
                if not os.path.exists(PLAYLISTS_DIR):
                    os.makedirs(PLAYLISTS_DIR)

                # Učitaj mapiranje za kanale
                url_mapping = self.load_channel_name_mapping()

                # Dobij lijepi naziv za prikaz
                pretty_name = search_term
                if search_term in url_mapping:
                    pretty_name = url_mapping[search_term]
                elif search_term.endswith('/videos'):
                    base_url = search_term[:-8]
                    if base_url in url_mapping:
                        pretty_name = url_mapping[base_url]

                # Napravi siguran filename iz lijepog naziva
                safe_filename = self.get_safe_filename(pretty_name)

                # Ako filename već postoji, dodaj broj
                original_safe = safe_filename
                counter = 1
                while os.path.exists(os.path.join(PLAYLISTS_DIR, safe_filename)):
                    name_part = original_safe.replace('.json', '')
                    safe_filename = f"{name_part}_{counter}.json"
                    counter += 1

                filepath = os.path.join(PLAYLISTS_DIR, safe_filename)

                playlist_data = {
                    "playlist_name": pretty_name,  # Čuvamo lijepi naziv
                    "original_term": search_term,  # Sačuvamo i original za svaki slučaj
                    "videos": playlist
                }

                with open(filepath, 'w') as f:
                    json.dump(playlist_data, f, indent=2)
                print(f"[CiefpYouTube] Playlist '{pretty_name}' saved as {safe_filename}")

            except Exception as e:
                print(f"[CiefpYouTube] Error saving playlist: {e}")

        from twisted.internet import reactor
        reactor.callFromThread(self.videosLoaded, playlist)

    def videosLoaded(self, playlist):
        self["status"].setText("")
        if playlist:
            self.session.open(CiefpShortsPlayer, playlist)
        else:
            self.session.open(MessageBox, "No videos found!\nCheck your internet connection.", MessageBox.TYPE_ERROR)

def main(session, **kwargs):
    session.open(CiefpYouTubeMainMenu)

def Plugins(**kwargs):
    icon_path = "/usr/lib/enigma2/python/Plugins/Extensions/CiefpYouTube/icons/plugin.png"
    return PluginDescriptor(
        name=f"{PLUGIN_NAME} v{PLUGIN_VERSION}",
        description="YouTube Video Browser - Search, Shorts, Music,Categories,Playlist",
        where=PluginDescriptor.WHERE_PLUGINMENU,
        icon=icon_path if os.path.exists(icon_path) else None,
        fnc=main
    )